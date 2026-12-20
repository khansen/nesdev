#!/usr/bin/env python3
"""Exercise the sequencer's optional bank hook in a small FCEUX test cartridge."""

from __future__ import annotations

import argparse
from pathlib import Path
import tempfile

import test_effects
import verify_sound
import xorobj2

PAGE = 0x2000
WINDOW = 0xA000
# Two pages deliberately share an address but encode different commands.
PULSE = (bytes.fromhex("02 03 D1 F3 D2 F3"), bytes.fromhex("02 03 D3 F3 D4 F3"))
EDGE = bytes.fromhex("01 01 D5 F3")
DRUM = bytes.fromhex("02 03 F2 01 00 81 00")
# An extra volume command on row 0 puts row 119's $D5 and $F3 at offsets
# 255 and 256. The next fetch needs the live pointer before row 120 reloads it.
LONG = bytes([152]) + b"".join(
    bytes([0xFF, 0xD0] if group == 0 else [0xFF])
    + b"".join(bytes([0xD0 + (group + i) % 16, 0xF3]) for i in range(8))
    for group in range(19)
)
LONG_START = WINDOW + PAGE - len(LONG)  # Last byte must be at $BFFF.

DRIVER = rf"""
.include <sound/sound.h>
.include <sound/song-header.h>
.include <sound/track.h>

.dataseg
remaining .byte
mapped .byte
.codeseg
.public reset
.public irq
.public nmi
.public map_pattern_bank
.public bank_table
.public plain_stream
.public finished
.extrn clear_ram:proc
.extrn sequencer_tick:proc
.extrn tracks:track_state

; The test driver links at $E0FC. Use a non-null pointer with a zero low byte.
.db 0,0,0,0
bank_table:
.rept 127
.db 5
.endm
.db 0,1,3,4
.rept 108
.db 5
.endm
.db 2
patterns:
.rept 127
.dw $A100
.endm
.dw $A040,$A040,$A080,${LONG_START:04X}
.rept 108
.dw $A100
.endm
.dw $BFFC

.public song_table
song_table:
.dw 0,plain,alternating,long_part,repeat_part
plain:
    emit_song_header plain_body, 0, 0, 0, 0
alternating:
    emit_song_header mix_body, 0, bank_table, 0, 0
long_part:
    emit_song_header long_body, 0, bank_table, 0, 0
repeat_part:
    emit_song_header repeat_body, 0, bank_table, 0, 0

plain_body:
.db 0,1,$FF,$FF,$FF,$FF
.dw 0,plain_patterns
.db 0,$FF
plain_patterns:
.dw plain_stream
plain_stream:
.db 2,3,$D6,$F3,$D7,$F3

; Active tracks 0, 2 and 4. Re-enter the 127/128 pair twice, then play
; pattern $EF through $BFFF and jump back to the order loop.
mix_body:
.db 0,1,$FF,8,1,$FF,11,1
.dw 0,patterns
.db $FB,2,127,128,$FC,$EF,$FE,0
.db 128,$FE,8
.db 129,$FE,11

long_body:
.db $FF,$FF,$FF,0,1,$FF
.dw 0,patterns
.db 130,$FE,0
repeat_body:
.db 0,1,$FF,$FF,$FF,$FF
.dw 0,patterns
.db 127,$FE,0

; Test cartridge only. R6 holds the engine at $C000, R7 maps the test
; streams at $A000. The mapper owner also serves a second client.
reset:
    sei
    cld
    ldx #$FF
    txs
    lda #$46
    sta $8000
    lda #6
    sta $8001
    jsr clear_ram
    lda #$FF
    sta mapped
    lda #5
    jsr map_pattern_bank
    jsr sound_init

    lda #1
    jsr start_song
    lda #2
    jsr run_rows
    lda #2
    jsr start_song
    lda #11
    jsr run_rows
    lda #3
    jsr start_song
    lda #120
    jsr run_rows
    lda #5
    jsr map_pattern_bank
    lda #34
    jsr run_rows

    ; The order decoder never sets a repeat count above one. Exercise
    ; that separate restart path explicitly on a short stream.
    lda #4
    jsr start_song
    jsr sequencer_tick
    lda #2
    sta tracks.pattern.loop_count
    jsr sequencer_tick
    lda #5
    jsr map_pattern_bank
    lda #2
    jsr run_rows

    lda #1
    jsr start_song
    lda #2
    jsr run_rows
finished:
    jmp finished

.proc run_rows
    sta remaining
  - jsr sequencer_tick
    dec remaining
    bne -
    rts
.endp

.proc map_pattern_bank
    cmp mapped
    beq +
    sta mapped
    ldy #$47
    sty $8000
    sta $8001
  + ldy #$FF
    lda #$FF
    sec
    rts
.endp
nmi:
irq:
    rti
.end
"""


def cartridge(td: str):
    if LONG[255:257] != bytes.fromhex("D5 F3"):
        raise RuntimeError("Expected row 119 to cross the pattern position wrap")
    info = test_effects.build_test_rom(td, DRIVER, ["-DSOUND_BANKED_PATTERNS"], "banks", dmc=True)
    symbols = info["syms"]
    if symbols["bank_table"] != 0xE100 or info["sym_sizes"]["track_bank"] != 5:
        raise RuntimeError("Expected a page-aligned bank array and five cached banks")
    # Prepend six interchangeable pages to the driver's 16 KiB. Its entry
    # point and vectors stay in the final fixed page on MMC3.
    rom = bytearray(Path(info["rom_path"]).read_bytes())
    rom[4], rom[6] = 4, 0x40
    pages = bytearray([0xF3]) * (6 * PAGE)
    for bank, start, stream in (
        (0, 0xA040, PULSE[0]), (1, 0xA040, PULSE[1]), (2, 0xBFFC, EDGE),
        (3, 0xA080, DRUM), (4, LONG_START, LONG),
    ):
        offset = bank * PAGE + start - WINDOW
        pages[offset:offset + len(stream)] = stream
    rom[16:16] = pages
    return rom, info


def trace(td: str, image: bytearray, info: dict, fceux: str):
    path = Path(td) / "banks.nes"
    path.write_bytes(image)
    log = Path(td) / "fetches.txt"
    syms = info["syms"]
    # Observe the CPU accumulator immediately after LDA (pattern),Y.
    # This works on FCEUX 2.6.5, which lacks memory.registerread.
    pc = syms["fetch_pattern_byte"]
    off = 16 + 6 * PAGE + pc - info["prg_origin"]
    skip = xorobj2.OP_LEN[image[off]]
    if image[off + skip] != 0xB1:
        raise RuntimeError("Cannot locate the sequencer's indirect pattern read")
    zp = image[off + skip + 1]
    lua = f"""
local f = assert(io.open({str(log)!r}, "w"))
local done = false
local r = memory.readbyte
local cache = {syms['track_bank']}
local loading = false
memory.registerexec({syms['sequencer_load']}, 1, function()
  for i=0,4 do memory.writebyte(cache + i, 0xA5) end
  loading = true
end)
memory.registerexec({syms['sequencer_tick']}, 1, function()
  if not loading then return end
  for i=0,4 do
    if r(cache + i) ~= 0 then f:write("stale cache ", i, "\\n") end
  end
  loading = false
end)
memory.registerexec({syms['map_pattern_bank']}, 1, function()
  f:write("request ", memory.getregister("a"), "\\n")
end)
memory.registerwrite(0x8001, 1, function(addr, size, v)
  f:write("write ", v, "\\n")
end)
memory.registerexec({pc + skip + 2}, 1, function()
  local i = r({syms['track_index']})
  local addr = r({zp}) + r({zp+1})*256 + memory.getregister("y")
  f:write("read ", i, " ", memory.getregister("x"), " ",
          r(cache + i), " ", addr, " ", memory.getregister("a"), "\\n")
end)
memory.registerexec({syms['finished']}, 1, function() done = true end)
emu.speedmode("maximum")
for i=1,60 do
  emu.frameadvance()
  if done then break end
end
if done then f:write("done\\n") end
f:close()
emu.exit()
"""
    verify_sound.run_fceux(fceux, str(path), lua, timeout=40)
    return log.read_text().splitlines()


def expected_trace(plain_address: int):
    events = ["write 6"]
    mapped = None

    def select(bank):
        nonlocal mapped
        events.append(f"request {bank}")
        if mapped != bank:
            events.append(f"write {bank}")
            mapped = bank

    def read(track, bank, start, data):
        for offset, value in enumerate(data):
            events.append(f"read {track} {13 * track} {bank} {start + offset} {value}")

    plain = bytes.fromhex("02 03 D6 F3 D7 F3")
    select(5)
    read(0, 0, plain_address, plain)
    for row, bank in enumerate((0, 0, 1, 1, 0, 0, 1, 1, 2, 0, 0)):
        select(bank)
        if bank == 2:
            read(0, 2, 0xBFFC, EDGE)
        else:
            pos = 4 if row in (1, 3, 5, 7, 10) else 0
            read(0, bank, 0xA040 + pos, PULSE[bank][pos:pos + 4])
        select(1)
        pos = 4 if row % 2 else 0
        read(2, 1, 0xA040 + pos, PULSE[1][pos:pos + 4])
        select(3)
        pos = 5 if row % 2 else 0
        read(4, 3, 0xA080 + pos, DRUM[pos:pos + 5])
    for row in range(154):
        if row == 120:
            select(5)
        select(4)
        i = row % 152
        # Count and extra command on row 0, one status per eight rows,
        # and two regular commands per row.
        start = 0 if i == 0 else 2 + 2 * i + (i + 7) // 8
        end = 5 + 2 * i + i // 8
        read(3, 4, LONG_START + start, LONG[start:end])
    # The synthetic repeat starts at the first status, skipping the count.
    for start, end in ((0, 4), (4, 6), (1, 4), (4, 6)):
        if start == 1:
            select(5)
        select(0)
        read(0, 0, 0xA040 + start, PULSE[0][start:end])
    read(0, 0, plain_address, plain)
    return events + ["done"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fceux", default=verify_sound.DEFAULT_FCEUX)
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="banked_patterns_") as td:
        image, info = cartridge(td)
        expected = expected_trace(info["syms"]["plain_stream"])
        actual = trace(td, image, info, args.fceux)
        if actual != expected:
            at = next((i for i, pair in enumerate(zip(actual, expected)) if pair[0] != pair[1]),
                      min(len(actual), len(expected)))
            raise RuntimeError(f"Bank trace differs at event {at}: {actual[at:at+3]} != {expected[at:at+3]}")
        # Select bank 1 for ID 127. The address and length still match, but
        # the pattern bytes must differ even if mapper events are ignored.
        image[16 + 6 * PAGE + info["syms"]["bank_table"] - info["prg_origin"] + 127] = 1
        wrong = trace(td, image, info, args.fceux)

        def fetched(events):
            return [int(e.split()[-1]) for e in events if e.startswith("read ")]

        good_data, bad_data = fetched(actual), fetched(wrong)
        if wrong[-1:] != ["done"] or len(good_data) != len(bad_data):
            raise RuntimeError("Wrong-bank fixture failed to finish the same rows")
        changes = [(a, b) for a, b in zip(good_data, bad_data) if a != b]
        if changes != [(0xD1, 0xD3), (0xD2, 0xD4)] * 5:
            raise RuntimeError(f"Unexpected wrong-bank command changes: {changes[:12]}")
        # The first write sets up R6. Every subsequent write is for R7.
        bank_writes = sum(e.startswith("write ") for e in actual[1:])
        print(f"PASS {len(good_data)} pattern bytes, {bank_writes} R7 writes, "
              f"{len(changes)} wrong-bank changes detected")


if __name__ == "__main__":
    main()
