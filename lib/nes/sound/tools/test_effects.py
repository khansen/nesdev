#!/usr/bin/env python3
"""Synthetic 6502 + FCEUX unit tests for lib/nes/sound/ effect behavior.

Assembles minimal real NES test ROMs against the actual lib/nes/sound/ sources
and runs them in offscreen NTSC FCEUX to verify:
  - Standalone and mapped part headers, DMC selection, bounds and timing-only tracks.
  - Runtime speed and groove switching, raw order speeds and track indices.
  - Step 3 note-cut invariants across both build configurations:
      (standard vs SOUND_TICK_BIAS groove)
    covering EC0, repeated cuts, portamento -> held EC4, intervening rows
    before EC5, shared-state protection, counters above delay (both before
    cut command and directly in cut_tick), and biased groove rows (tick=255).
  - Instrument vibrato delay (zero, two and three ticks on new notes, held notes
    and instrument changes, including after portamento and arpeggio) and
    arpeggio phase continuity through vibrato, repeated commands and
    new notes in both standard and groove timing.
  - Volume envelope timing, release, looping and mixer output on all four
    tonal tracks, in both standard and groove timing.
  - Volume slide upward saturation to $FE (both on 8-bit carry overflow and
    on odd-master $FF), bit-0 note-volume override preservation, mixed-nibble
    parameter masking, and downward clamping to $00, in both standard and
    groove timing.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import verify_sound
import xorobj2

REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", "..", "..", ".."))
COMMON_DIR = os.path.join(REPO_ROOT, "lib", "nes", "common")
SOUND_DIR = os.path.join(REPO_ROOT, "lib", "nes", "sound")

INES_HEADER = bytes([
    0x4E, 0x45, 0x53, 0x1A,  # "NES\x1A"
    1,                       # 1 x 16 KiB PRG
    1,                       # 1 x 8 KiB CHR
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
])

TEST_DRIVER_ASM = r"""
.include <common/ptr.h>
.include <common/ldc.h>
.include <sound/sound.h>
.include <sound/song-header.h>
.include <sound/mixer.h>
.include <sound/track.h>

.dataseg
frame_done .byte

.codeseg
.public reset
.public nmi
.public irq
.public song_table

.extrn clear_ram:proc

.proc reset
    sei
    cld
    ldx #$FF
    txs
    lda #$00
    sta $2000
    sta $2001
    lda #$40
    sta $4017
  - bit $2002
    bpl -
    jsr clear_ram
  - bit $2002
    bpl -

    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song

    lda #$80
    sta $2000
  loop:
    lda frame_done
    beq loop
    lda #0
    sta frame_done
    jmp loop
.endp

.proc nmi
    pha : txa : pha : tya : pha
    jsr update_sound
    lda #1
    sta frame_done
    pla : tay : pla : tax : pla
    rti
.endp

.proc irq
    rti
.endp

.proc noop
    rts
.endp

song_table:
.dw 0, test_part
test_part:
    emit_song_header test_song, 0, 0, SONG_FLAGS, 0

"""

CUT_HARNESS_ASM = TEST_DRIVER_ASM + r"""
; Instrument 0: constant full volume envelope, 0 vibrato delay, no default effect
test_env:
.db $F0, $00,$F0,$FF, $F0,$00,$00, $FF,$FF

test_instruments:
.dw test_env
.db 0, 0, 0, 0, 0, 0

; Song descriptor:
; Track 0: order 0, speed 6 (or 5 with groove)
; Tracks 1..4: unused ($FF)
test_song:
.ifdef SOUND_TICK_BIAS
.db 0, 5
.else
.db 0, 6
.endif
.db $FF
.db $FF
.db $FF
.db $FF
.dw test_instruments
.dw test_patterns
; Order data for track 0:
.db 0, $FF

test_patterns:
.dw pat0

; Pattern 0 (16 rows, track 0 = pulse 1):
;   Row 0:  set instr 0 ($B0), note $18 (C-3, period=$01AB, hi=$01) -> no effect
;   Row 1:  portamento ($E3,$04) to note $10 (E-2, period=$02AA, hi=$02) -> leaves target.hi=$02 in vibrato.pos!
;   Row 2:  held EC4 ($E8,$04,$F3) -> MUST cut on elapsed tick 4 (not tick 2!) and keep ctrl/target.lo intact!
;   Row 3:  (biased row in SOUND_TICK_BIAS: tick starts at 255!) note $18 ($18) + EC4 ($E8,$04) -> cuts on 5th frame of row (elapsed 4)!
;   Row 4:  note $18 ($18) + EC0 ($E8,$00) -> cuts immediately on tick 0!
;   Row 5:  note $18 ($18), clear effect ($E0) -> plays full row!
;   Row 6:  held EC0 ($E8,$00,$F3) -> cuts immediately on tick 0!
;   Row 7:  note $18 ($18) + EC2 ($E8,$02) -> cuts on tick 2 (leaves vibrato.pos=2)!
;   Row 8:  note $18 ($18) + clear effect ($E0) -> nonzero period
;   Row 9:  held EC2 ($E8,$02,$F3) -> repeated cut after prior EC2: cuts on tick 2!
;   Row 10: note $18 ($18), portamento ($E3,$04) to note $10 ($10) -> leaves vibrato.pos=$02
;   Row 11: clear effect ($E0,$F3) -> intervening row 1
;   Row 12: empty row (bitmask bit = 0) -> intervening row 2
;   Row 13: held EC5 ($E8,$05,$F3) -> cuts on elapsed tick 5!
;   Row 14: note $18 ($18) + clear effect ($E0) (Lua seeds vibrato.pos=128 before row 15!)
;   Row 15: held EC2 ($E8,$02,$F3) -> counter > delay before command: resets to 0 and cuts on tick 2!
pat0:
.db 16
; Rows 0..7 bitmask: all 8 rows active = $FF
.db $FF
; Row 0: instr 0, note $18
.db $B0, $18
; Row 1: portamento 4, note $10
.db $E3, $04, $10
; Row 2: held EC4
.db $E8, $04, $F3
; Row 3: EC4 + new note $18 (tests groove tick=255 row!)
.db $E8, $04, $18
; Row 4: EC0 + new note $18
.db $E8, $00, $18
; Row 5: NO_EFFECT + new note $18
.db $E0, $18
; Row 6: held EC0
.db $E8, $00, $F3
; Row 7: EC2 + new note $18
.db $E8, $02, $18

; Rows 8..15 bitmask (LSB-first via bitmasktable): row 12 is y=4 ($10), so mask = $FF - $10 = $EF
.db $EF
; Row 8: NO_EFFECT + note $18
.db $E0, $18
; Row 9: held EC2 (repeated cut)
.db $E8, $02, $F3
; Row 10: portamento 4 + note $10 (leaves vibrato.pos = target.hi = $02)
.db $E3, $04, $10
; Row 11: NO_EFFECT + end row
.db $E0, $F3
; Row 12: (skipped by bitmask!)
; Row 13: held EC5
.db $E8, $05, $F3
; Row 14: NO_EFFECT + note $18
.db $E0, $18
; Row 15: held EC2 (Lua seeds vibrato.pos=128 at end of row 14!)
.db $E8, $02, $F3
.end
"""

LINK_S = """
ram{start=$000,end=$1C0}
ram{start=$200,end=$800}
output{file=test.nes}
copy{file=header.bin}
bank{size=$4000,origin=$C000}
link{file=bitmasktable.o}
link{file=tablecall.o}
link{file=clearram.o}
link{file=periodtable.o}
link{file=volumetable.o}
link{file=envelope.o}
link{file=effect.o}
link{file=tonal.o}
link{file=mixer.o}
link{file=sequencer.o}
@DMC@link{file=sound.o}
@DRIVER@link{file=test_main.o}
pad{origin=$FFFA}
link{file=vectors.o}
bank{size=$2000}
"""


def build_test_rom(td: str, source: str, flags: list[str], label: str, *, dmc: bool = False) -> dict:
    with open(os.path.join(td, "header.bin"), "wb") as f:
        f.write(INES_HEADER)
    with open(os.path.join(td, "test_main.asm"), "w", encoding="utf-8") as f:
        f.write(source)
    with open(os.path.join(td, "link.s"), "w", encoding="utf-8") as f:
        # Pin the header fixture so both indexed copies cross a page boundary.
        script = LINK_S.replace("@DMC@", "link{file=dmc.o}\n" if dmc else "")
        f.write(script.replace("@DRIVER@", "pad{origin=$E0FC}\n" if dmc else ""))

    inc_nes_lib = os.path.dirname(SOUND_DIR)
    aflags = [
        "xasm", "--debug",
        f"-I{inc_nes_lib}",
        f"-I{td}",
        "-DNO_SFX", "-DNO_SPEED_ADJUSTMENT",
    ] + flags
    if not dmc:
        aflags.append("-DNO_DMC")

    sources = [
        ("bitmasktable.o", os.path.join(COMMON_DIR, "bitmasktable.asm")),
        ("tablecall.o", os.path.join(COMMON_DIR, "tablecall.asm")),
        ("clearram.o", os.path.join(COMMON_DIR, "clearram.asm")),
        ("vectors.o", os.path.join(COMMON_DIR, "vectors.asm")),
        ("periodtable.o", os.path.join(SOUND_DIR, "periodtable.asm")),
        ("volumetable.o", os.path.join(SOUND_DIR, "volumetable.asm")),
        ("envelope.o", os.path.join(SOUND_DIR, "envelope.asm")),
        ("effect.o", os.path.join(SOUND_DIR, "effect.asm")),
        ("tonal.o", os.path.join(SOUND_DIR, "tonal.asm")),
        ("mixer.o", os.path.join(SOUND_DIR, "mixer.asm")),
        ("sequencer.o", os.path.join(SOUND_DIR, "sequencer.asm")),
        ("sound.o", os.path.join(SOUND_DIR, "sound.asm")),
        ("test_main.o", os.path.join(td, "test_main.asm")),
    ]
    if dmc:
        sources.append(("dmc.o", os.path.join(SOUND_DIR, "dmc.asm")))
    for obj, src in sources:
        res = subprocess.run(aflags + [src, "-o", os.path.join(td, obj)], capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"[{label}] xasm failed on {src}:\n{res.stdout}\n{res.stderr}")
    res = subprocess.run(["xlnk", "link.s"], cwd=td, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"[{label}] xlnk failed:\n{res.stdout}\n{res.stderr}")

    return xorobj2.resolve_project(td)


def build_and_run_cut_suite(flags: list[str], label: str, fceux_path: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"cut_test_{label}_") as td:
        info = build_test_rom(td, CUT_HARNESS_ASM, flags, label)
        syms = info["syms"]
        tracks = syms["tracks"]
        mixer = syms["mixer"]
        off = info["track_offsets"]
        row_addr = tracks + off["row"]
        tick_addr = tracks + off["tick"]
        ord_addr = tracks + off["order_pos"]
        # tonal_state[0]: 0=period_index, 1=period.lo, 2=period.hi, 3=effect.kind,
        #                 4=param, 5=ctrl/arp_pos, 6=counter/target.lo, 7=pos/target.hi
        out_json = os.path.join(td, "trace.json")

        lua = f"""
local rows = {{}}
local saw_active = false
local seeded_row14 = false
local tested_direct_gt = false
local direct_gt_period = -1

emu.speedmode("maximum")
for frame = 1, 140 do
  local r_pre = memory.readbyte({row_addr})
  local t_pre = memory.readbyte({tick_addr})
  local spd = memory.readbyte({tracks})
  local ord_pre = memory.readbyte({ord_addr})
  if ord_pre >= 1 and ord_pre < 250 then saw_active = true end
  -- Right before row 15 begins (on last tick of row 14), seed vibrato.pos = 128 (> delay 2)!
  if saw_active and not seeded_row14 and r_pre == 14 and t_pre == (spd - 1) then
    memory.writebyte({mixer + 7}, 128)
    seeded_row14 = true
  end
  -- After row 15 finishes (order_pos == 0xFF), directly test cut_tick with pos=10 > param=2
  if saw_active and not tested_direct_gt and ord_pre == 0xFF then
    memory.writebyte({mixer + 1}, 0xAB)
    memory.writebyte({mixer + 2}, 0x01)
    memory.writebyte({mixer + 3}, 8)   -- CUT_EFFECT
    memory.writebyte({mixer + 4}, 2)   -- param = 2
    memory.writebyte({mixer + 7}, 10)  -- pos = 10 > param!
    emu.frameadvance()
    direct_gt_period = memory.readbyte({mixer + 1}) + memory.readbyte({mixer + 2}) * 256
    tested_direct_gt = true
    break
  end

  emu.frameadvance()
  local ord = memory.readbyte({ord_addr})
  local row = memory.readbyte({row_addr})
  local tick = memory.readbyte({tick_addr})
  local per = memory.readbyte({mixer + 1}) + memory.readbyte({mixer + 2}) * 256
  local kind = memory.readbyte({mixer + 3})
  local param = memory.readbyte({mixer + 4})
  local b5 = memory.readbyte({mixer + 5})
  local b6 = memory.readbyte({mixer + 6})
  local b7 = memory.readbyte({mixer + 7})
  if ord >= 1 and ord < 250 then
    rows[#rows + 1] = string.format(
      '{{"f":%d,"row":%d,"tick":%d,"per":%d,"kind":%d,"param":%d,"b5":%d,"b6":%d,"b7":%d}}',
      frame, row, tick, per, kind, param, b5, b6, b7
    )
  end
end

local jf = assert(io.open({out_json!r}, "w"))
jf:write('{{"seeded_row14":' .. tostring(seeded_row14) .. ',"tested_direct_gt":' .. tostring(tested_direct_gt) .. ',"direct_gt_period":' .. tostring(direct_gt_period) .. ',"ticks":[' .. table.concat(rows, ",") .. ']}}\\n')
jf:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, info["rom_path"], lua, timeout=60)
        with open(out_json, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["seeded_row14"], f"[{label}] failed to seed row 14"
        assert data["tested_direct_gt"], f"[{label}] failed to test direct pos>param"
        assert data["direct_gt_period"] == 0, f"[{label}] cut_tick wedged on pos=10 > param=2: per={data['direct_gt_period']}"

        # Group ticks by row number
        by_row = {}
        for t in data["ticks"]:
            by_row.setdefault(t["row"], []).append(t)

        def check_cut_row(row_idx: int, expected_cut_elapsed: int, desc: str) -> None:
            rt = by_row[row_idx]
            assert len(rt) > expected_cut_elapsed, f"[{label}] {desc}: row {row_idx} only has {len(rt)} ticks"
            for el in range(expected_cut_elapsed):
                assert rt[el]["per"] != 0, (
                    f"[{label}] {desc}: cut EARLY on row {row_idx} elapsed {el} (expected {expected_cut_elapsed}): {rt}"
                )
            for el in range(expected_cut_elapsed, len(rt)):
                assert rt[el]["per"] == 0, (
                    f"[{label}] {desc}: did NOT cut on row {row_idx} elapsed {el} (expected {expected_cut_elapsed}): {rt}"
                )

        # Row 1: portamento active -> capture b5 (ctrl) and b6 (target.lo) at end of row 1
        r1_end = by_row[1][-1]
        assert r1_end["kind"] == 3 and r1_end["b5"] == 0x80 and r1_end["b7"] == 3, (
            f"[{label}] row 1 portamento setup unexpected: {r1_end}"
        )
        # Row 2: held EC4 after portamento -> MUST cut at elapsed 4, AND preserve b5 (ctrl) & b6 (target.lo)!
        check_cut_row(2, 4, "slide -> held EC4")
        assert by_row[2][0]["b5"] == r1_end["b5"] and by_row[2][0]["b6"] == r1_end["b6"], (
            f"[{label}] EC4 clobbered shared memory! r1={r1_end}, r2[0]={by_row[2][0]}"
        )
        # Row 3: EC4 on groove biased row (when SOUND_TICK_BIAS is set, starts at tick=255 and has 6 ticks!)
        if "-DSOUND_TICK_BIAS" in flags:
            assert by_row[3][0]["tick"] == 255 and len(by_row[3]) == 6, (
                f"[{label}] expected biased groove row 3 starting at tick 255: {by_row[3]}"
            )
        check_cut_row(3, 4, "EC4 on row 3 (biased groove row)")
        # Row 4: EC0 on new note -> cuts immediately on elapsed 0
        check_cut_row(4, 0, "EC0 on new note")
        # Row 5: normal note (never cuts)
        assert all(t["per"] != 0 for t in by_row[5]), f"[{label}] row 5 cut unexpectedly"
        # Row 6: held EC0 -> cuts immediately on elapsed 0
        check_cut_row(6, 0, "held EC0")
        # Row 7: EC2 on new note -> cuts on elapsed 2
        check_cut_row(7, 2, "EC2 on new note")
        # Row 9: repeated held EC2 -> cuts on elapsed 2
        check_cut_row(9, 2, "repeated held EC2")
        # Row 13: intervening rows after portamento -> held EC5 cuts on elapsed 5
        # (Note: in groove mode, row 13 has speed 5 -> elapsed 0..4, let's check!)
        if "-DSOUND_TICK_BIAS" in flags:
            # Row 13 in groove (speed 5, unbiased: ticks 0..4 = 5 ticks) -> EC5 must NOT cut early on elapsed 0..4!
            assert all(t["per"] != 0 for t in by_row[13]), (
                f"[{label}] row 13 EC5 cut early during 5-tick row: {by_row[13]}"
            )
        else:
            check_cut_row(13, 5, "intervening rows -> held EC5")
        # Row 15: seeded vibrato.pos=128 (> delay 2) before held EC2 -> resets to 0 and cuts on elapsed 2!
        check_cut_row(15, 2, "counter > delay before held EC2")

        return {"label": label, "rows_checked": len(by_row), "direct_gt_period": data["direct_gt_period"], "passed": True}


VIBRATO_AND_ARP_HARNESS_ASM = TEST_DRIVER_ASM + r"""
test_env:
.db $F0, $00,$F0,$FF, $F0,$00,$00, $FF,$FF

; Instrument 0: authored vibrato delay = 0
; Instrument 1: authored vibrato delay = 3
; Instrument 2: two ticks of delay with vibrato as the default effect
test_instruments:
.dw test_env
.db 0, 0, 0, 0, 0, 0
.dw test_env
.db 3, 0, 0, 0, 0, 0
.dw test_env
.db 2, 4, $73, 0, 0, 0

test_song:
.db 0, 6
.db $FF
.db $FF
.db $FF
.db $FF
.dw test_instruments
.dw test_patterns
.db 0, $FF

test_patterns:
.dw pat0

pat0:
.db 10
; Rows 0..7 all active ($FF)
.db $FF
; Row 0: speed 5 ($C5), instr 0 ($B0), arp $37 ($E5,$37), note $24
.db $C5, $B0, $E5, $37, $24
; Row 1: held vibrato $73 ($E4,$73,$F3)
.db $E4, $73, $F3
; Row 2: held arpeggio $38 ($E5,$38,$F3)
.db $E5, $38, $F3
; Row 3: repeated held arpeggio $49 ($E5,$49,$F3)
.db $E5, $49, $F3
; Row 4: new note $24 with arpeggio $38 ($E5,$38,$24)
.db $E5, $38, $24
; Row 5: portamento $04 to note $18 ($E3,$04,$18)
.db $E3, $04, $18
; Row 6: new note $24 + vibrato $73 (instr 0, delay 0)
.db $E4, $73, $24
; Row 7: instr 1 (delay 3) + vibrato $73 + note $24
.db $B1, $E4, $73, $24
; Rows 8 and 9 active
.db $03
; Row 8: held vibrato $73 (instr 1, delay 3)
.db $E4, $73, $F3
; Row 9: switch instruments on the held note without an explicit effect
.db $B2, $F3
.end
"""


def build_and_run_vibrato_arp_suite(flags: list[str], label: str, fceux_path: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"vibarp_test_{label}_") as td:
        info = build_test_rom(td, VIBRATO_AND_ARP_HARNESS_ASM, flags, label)
        syms = info["syms"]
        tracks = syms["tracks"]
        mixer = syms["mixer"]
        off = info["track_offsets"]
        row_addr = tracks + off["row"]
        tick_addr = tracks + off["tick"]
        ord_addr = tracks + off["order_pos"]
        etick_addr = syms["effect_tick"]
        out_json = os.path.join(td, "trace.json")

        lua = f"""
local rows = {{}}
local pre_b5, pre_b6, pre_b7 = -1, -1, -1
memory.registerexec({etick_addr}, 1, function()
  if memory.getregister("x") == 0 then
    pre_b5 = memory.readbyte({mixer + 5})
    pre_b6 = memory.readbyte({mixer + 6})
    pre_b7 = memory.readbyte({mixer + 7})
  end
end)

emu.speedmode("maximum")
for frame = 1, 70 do
  pre_b5, pre_b6, pre_b7 = -1, -1, -1
  emu.frameadvance()
  local ord = memory.readbyte({ord_addr})
  local row = memory.readbyte({row_addr})
  local tick = memory.readbyte({tick_addr})
  local per = memory.readbyte({mixer + 1}) + memory.readbyte({mixer + 2}) * 256
  local kind = memory.readbyte({mixer + 3})
  local b5 = memory.readbyte({mixer + 5})
  local b6 = memory.readbyte({mixer + 6})
  local b7 = memory.readbyte({mixer + 7})
  if ord >= 1 and ord < 250 then
    rows[#rows + 1] = string.format(
      '{{"f":%d,"row":%d,"tick":%d,"per":%d,"kind":%d,"pre_b5":%d,"pre_b6":%d,"pre_b7":%d,"b5":%d,"b6":%d,"b7":%d}}',
      frame, row, tick, per, kind, pre_b5, pre_b6, pre_b7, b5, b6, b7
    )
  end
end

local jf = assert(io.open({out_json!r}, "w"))
jf:write('{{"ticks":[' .. table.concat(rows, ",") .. ']}}\\n')
jf:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, info["rom_path"], lua, timeout=60)
        with open(out_json, "r", encoding="utf-8") as f:
            data = json.load(f)

        by_row = {}
        for t in data["ticks"]:
            by_row.setdefault(t["row"], []).append(t)

        # Row 0: arpeggio runs 5 ticks (0->1->2->3->4->5), ending with b5 (arp.pos) == 5
        assert by_row[0][-1]["b5"] == 5, f"[{label}] row 0 end b5={by_row[0][-1]}"

        # Start immediately after an arpeggio (held note) or portamento (new note).
        for row in (1, 6):
            assert by_row[row][0]["pre_b6"] == 0 and by_row[row][0]["b7"] == 7, (
                f"[{label}] row {row} zero-delay vibrato did not start immediately: {by_row[row]}"
            )

        # Instrument delay applies to a new note (7), a repeated vibrato
        # command (8) and an instrument's default effect on a held note (9).
        groove = "-DSOUND_TICK_BIAS" in flags
        for row, delay in ((7, 3), (8, 3), (9, 2)):
            ticks = 6 if groove and row == 7 else 5
            counters = [max(0, delay - tick) for tick in range(ticks)]
            assert [t["pre_b6"] for t in by_row[row]] == counters, (
                f"[{label}] row {row} delay counters wrong: {by_row[row]}"
            )
            phase = 0 if row == 7 else by_row[row - 1][-1]["b7"]
            steps = [7 * max(0, tick + 1 - delay) for tick in range(ticks)]
            assert [t["b7"] for t in by_row[row]] == [phase + step for step in steps], (
                f"[{label}] row {row} vibrato phase wrong: {by_row[row]}"
            )

        # Vibrato must leave the arpeggio at position 5 for the entire row.
        assert all(t["pre_b5"] == t["b5"] == 5 for t in by_row[1]), (
            f"[{label}] vibrato changed arpeggio position: {by_row[1]}"
        )
        # Resume after vibrato, repeat on a held note, then play a new note.
        # The groove adds a sixth tick on row 3, advancing one extra position.
        for row, start in ((2, 5), (3, 4), (4, 4 if groove else 3)):
            ticks = 6 if groove and row == 3 else 5
            positions = [(start + tick) % 6 for tick in range(ticks)]
            assert [t["pre_b5"] for t in by_row[row]] == positions, (
                f"[{label}] row {row} arpeggio phase wrong: {by_row[row]}"
            )

        return {
            "label": label,
            "row1_end_b5": by_row[1][-1]["b5"],
            "row2_entry_b5": by_row[2][0]["pre_b5"],
            "row3_entry_b5": by_row[3][0]["pre_b5"],
            "row4_entry_b5": by_row[4][0]["pre_b5"],
            "row7_counters": [t["pre_b6"] for t in by_row[7]],
            "passed": True,
        }


ENVELOPE_HARNESS_ASM = TEST_DRIVER_ASM + r"""
; 0: Wishmaster env6. 1: a zero-hold transition, then a two-tick hold.
decay:
.db $F0, $00,$F0,$01, $18,$00,$00, $FF,$FF
ramp:
.db $10, $60,$A0,$00, $15,$60,$02, $80,$05,$00, $FF,$FF
; 2: Live and Learn env0. 3: Bob-Omb Battlefield env12.
sustain:
.db $F0, $00,$F0,$FF, $80,$00,$00, $FF,$FF
cycle:
.db $F0, $50,$10,$00, $50,$F0,$00, $FF,$01
; 4: Only the first attack crosses $FF. Loop from the second point.
attack:
.db $A0, $80,$F0,$01, $40,$70,$01, $30,$D0,$01, $FF,$04
; 5: Stopping keeps the final volume.
finish:
.db $50, $25,$2B,$00, $FF,$FF

test_instruments:
.dw decay
.db 0,0,0,0,0,0
.dw ramp
.db 0,0,0,0,0,0
.dw sustain
.db 0,0,0,0,0,0
.dw cycle
.db 0,0,0,0,0,0
.dw attack
.db 0,0,0,0,0,0
.dw finish
.db 0,0,0,0,0,0

test_song:
; Play the same pattern on both pulses, triangle and noise.
.db 0,5, 0,5, 0,5, 0,5, $FF
.dw test_instruments
.dw test_patterns
.db 0, $FF

test_patterns:
.dw pat0
pat0:
.db 16, $FF
.db $B0,$18     ; 0: one full-volume tick, then decay
.db $F3
.db $F3
.db $B1,$18     ; 3: hold spans the groove row boundary
.db $F3
.db $B2,$18     ; 5: indefinite sustain
.db $F1,$F3     ; 6: release during sustain
.db $D8,$18     ; 7: retrigger at channel volume 8
.db $FF
.db $18         ; 8: new note restores channel volume 15
.db $B3,$18     ; 9: zero-hold loop
.db $F1,$F3     ; 10: release during ramp leaves loop enabled
.db $B4,$18     ; 11: attack followed by a loop at offset 4
.db $F3
.db $18         ; 13: retrigger the attack
.db $B5,$18     ; 14: stop above zero
.db $B0,$F3     ; 15: selecting an instrument alone does not restart
.end
"""


def expected_envelope_rows(groove: bool) -> list[list[tuple[int, int, int, int]]]:
    # Hand-written post-mix snapshots (volume, phase, next byte offset, hold).
    # These are tick sequences, independent of the player's arithmetic.
    def ramp(vol, pos, hold=0):
        return (vol, 0x40, pos, hold)

    def sustain(vol, pos, hold):
        return (vol, 0x20, pos, hold)

    silent = (0, 0, 7, 0)
    quiet = (0x05, 0, 10, 0)
    stopped = (0x2B, 0, 4, 0)
    held = sustain(0xF0, 4, 0xFF)
    last_hold = sustain(0x60, 7, 1)
    cycle = [ramp(0xA0, 4), ramp(0x50, 4), ramp(0x60, 7), ramp(0xB0, 7), ramp(0xA0, 4)]
    attack = [sustain(0xF0, 4, 1), ramp(0xB0, 7, 1), sustain(0x70, 7, 1),
              ramp(0xA0, 10, 1), sustain(0xD0, 10, 1)]
    # The groove plays the first tick of the loop at the end of row 11.
    loop = [ramp(0x90, 7, 1), *attack[2:]]
    row11 = attack + [loop[0]] if groove else attack
    row12 = loop[1:] + loop[:2] if groove else loop + [loop[0]]
    return [
        [sustain(0xF0, 4, 1)] + [ramp(v, 7) for v in (0xD8, 0xC0, 0xA8, 0x90)],
        [ramp(v, 7) for v in (0x78, 0x60, 0x48, 0x30, 0x18)],
        [silent] * 5,
        [ramp(0x70, 4), ramp(0x8B, 7, 2), ramp(0x76, 7, 2), ramp(0x61, 7, 2),
         sustain(0x60, 7, 2)] + ([last_hold] if groove else []),
        [quiet] * 5 if groove else [last_hold] + [quiet] * 4,
        [held] * 5,
        [ramp(0x70, 7)] + [silent] * 4,
        [held] * (6 if groove else 5),
        [held] * 5,
        cycle,
        [ramp(0x50, 4, 1), sustain(0x10, 4, 1), *cycle[2:]],
        row11,
        row12,
        attack,
        [stopped] * 5,
        [stopped] * (6 if groove else 5),
    ]


def build_and_run_envelope_suite(flags: list[str], label: str, fceux_path: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"envelope_test_{label}_") as td:
        info = build_test_rom(td, ENVELOPE_HARNESS_ASM, flags, label)
        tracks = info["syms"]["tracks"]
        stride = info["stride"]
        env = info["syms"]["mixer"] + 4 * stride
        off = info["track_offsets"]
        trace = os.path.join(td, "envelopes.txt")
        lua = f"""
local out = assert(io.open({trace!r}, "w"))
local apu = {{}}
memory.registerwrite(0x4000, 13, function(addr, size, val)
  apu[addr] = val
end)
emu.speedmode("maximum")
for frame = 1, 100 do
  apu = {{}}
  emu.frameadvance()
  local order = memory.readbyte({tracks + off["order_pos"]})
  if order == 1 then
    local row = memory.readbyte({tracks + off["row"]})
    local tick = memory.readbyte({tracks + off["tick"]})
    for ch = 0, 3 do
      local e = {env} + ch * {stride}
      out:write(string.format("%d %d %d %d %d %d %d %d\\n", row, tick, ch,
        memory.readbyte(e+4), memory.readbyte(e), memory.readbyte(e+3),
        memory.readbyte(e+7), apu[0x4000 + ch*4] or -1))
    end
  end
end
out:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, info["rom_path"], lua, timeout=60)
        with open(trace, encoding="ascii") as f:
            actual = [tuple(map(int, line.split())) for line in f]

        rows = expected_envelope_rows("-DSOUND_TICK_BIAS" in flags)
        expected = []
        for row, states in enumerate(rows):
            # A six-frame groove row starts on tracker tick $FF.
            for tick, state in enumerate(states, start=5 - len(states)):
                level = 8 if row == 7 else state[0] >> 4
                volume = 0x30 | level
                gate = 0xFF if level else 0
                for ch, reg in enumerate((volume, volume, gate, volume)):
                    expected.append((row, tick & 0xFF, ch, *state, reg))
        if len(actual) != len(expected):
            raise AssertionError(f"[{label}] envelope samples: expected {len(expected)}, got {len(actual)}")
        for want, got in zip(expected, actual):
            if want != got:
                raise AssertionError(
                    f"[{label}] envelope (row, tick, channel, vol, phase, pos, hold, APU): "
                    f"expected {want}, got {got}"
                )
        return {"label": label, "ticks": len(actual) // 4, "channels": 4, "passed": True}


VOLUME_SLIDE_HARNESS_ASM = TEST_DRIVER_ASM + r"""
; Constant full-volume envelope so $4000 directly reflects mixer.envelopes[0].master >> 4.
test_env:
.db $F0, $00,$F0,$FF, $F0,$00,$00, $FF,$FF

test_instruments:
.dw test_env
.db 0, 0, 0, 0, 0, 0

test_song:
.db 0, 5
.db $FF
.db $FF
.db $FF
.db $FF
.dw test_instruments
.dw test_patterns
.db 0, $FF

test_patterns:
.dw pat0

pat0:
.db 8, $FF
; Row 0: instr 0, vol 14 ($E0), slide up +$08 ($20), note $18 -> overflows $F8+$08 -> $FE
.db $B0, $DE, $E6, $20, $18
; Row 1: fresh note $18 (no explicit vol) + slide down -$04 ($01) -> proves bit 0 was 0 ($F0-$04=$EC)
.db $E6, $01, $18
; Row 2: fresh note $18 ($F0) + max slide up +$3C ($F0) -> $FE every tick
.db $E6, $F0, $18
; Row 3 (6 ticks in groove): vol 14 ($E0), slide up +$18 ($60, Live & Learn step), note $18 -> $F8, $FE...
.db $DE, $E6, $60, $18
; Row 4: vol 2 ($20), slide down -$0C ($03), note $18 -> $14, $08, $00, $00, $00
.db $D2, $E6, $03, $18
; Row 5: vol 8 ($80), clear effect, note $18 -> steady $80
.db $D8, $E0, $18
; Row 6: held note + slide $00 -> steady $80
.db $E6, $00, $F3
; Row 7 (6 ticks in groove): held note + mixed-nibble slide $1F -> upper nibble +$04 only ($84, $88, ...)
.db $E6, $1F, $F3
.end
"""


def expected_volume_slide_rows(groove: bool) -> list[list[int]]:
    row3_extra = [0xFE] if groove else []
    row7_extra = [0x98] if groove else []
    return [
        [0xE8, 0xF0, 0xF8, 0xFE, 0xFE],
        [0xEC, 0xE8, 0xE4, 0xE0, 0xDC],
        [0xFE, 0xFE, 0xFE, 0xFE, 0xFE],
        [0xF8, 0xFE, 0xFE, 0xFE, 0xFE] + row3_extra,
        [0x14, 0x08, 0x00, 0x00, 0x00],
        [0x80, 0x80, 0x80, 0x80, 0x80],
        [0x80, 0x80, 0x80, 0x80, 0x80],
        [0x84, 0x88, 0x8C, 0x90, 0x94] + row7_extra,
    ]


def build_and_run_volume_slide_suite(flags: list[str], label: str, fceux_path: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"volslide_test_{label}_") as td:
        info = build_test_rom(td, VOLUME_SLIDE_HARNESS_ASM, flags, label)
        syms = info["syms"]
        tracks = syms["tracks"]
        mixer = syms["mixer"]
        stride = info["stride"]
        master_addr = mixer + 4 * stride + 8  # mixer.envelopes[0].master
        off = info["track_offsets"]
        row_addr = tracks + off["row"]
        tick_addr = tracks + off["tick"]
        ord_addr = tracks + off["order_pos"]
        out_json = os.path.join(td, "trace.json")

        direct_cases = [
            # (name, start_master, amount, expected_master)
            ("odd_exact_ff_clamp", 0xFB, 0x10, 0xFE),
            ("odd_carry_overflow", 0xFB, 0x20, 0xFE),
            ("even_exact_fe", 0xFA, 0x10, 0xFE),
            ("odd_below_fe_no_overclamp", 0xF9, 0x10, 0xFD),
            ("max_mixed_param_ff", 0xF0, 0xFF, 0xFE),
            ("saturated_stays_fe", 0xFE, 0x10, 0xFE),
            ("down_preserves_param", 0x10, 0x03, 0x04),
        ]
        lua_cases = ", ".join(
            f'{{name="{name}", start={start}, amount={amt}}}'
            for name, start, amt, _ in direct_cases
        )

        lua = f"""
local rows = {{}}
local direct = {{}}
local saw_active = false
local tested_direct = false
local apu4000 = -1
memory.registerwrite(0x4000, 1, function(addr, size, val)
  apu4000 = val
end)

local cases = {{{lua_cases}}}

emu.speedmode("maximum")
for frame = 1, 90 do
  local ord_pre = memory.readbyte({ord_addr})
  if ord_pre >= 1 and ord_pre < 250 then saw_active = true end
  if saw_active and not tested_direct and ord_pre == 0xFF then
    for _, c in ipairs(cases) do
      memory.writebyte({mixer + 3}, 6) -- VOLUME_SLIDE_EFFECT
      memory.writebyte({mixer + 4}, c.amount)
      memory.writebyte({master_addr}, c.start)
      apu4000 = -1
      emu.frameadvance()
      local got_master = memory.readbyte({master_addr})
      local got_amount = memory.readbyte({mixer + 4})
      direct[#direct + 1] = string.format(
        '{{"name":"%s","master":%d,"amount":%d,"apu":%d}}',
        c.name, got_master, got_amount, apu4000
      )
    end
    tested_direct = true
    break
  end

  apu4000 = -1
  emu.frameadvance()
  local ord = memory.readbyte({ord_addr})
  local row = memory.readbyte({row_addr})
  local tick = memory.readbyte({tick_addr})
  local master = memory.readbyte({master_addr})
  if ord >= 1 and ord < 250 then
    rows[#rows + 1] = string.format(
      '{{"f":%d,"row":%d,"tick":%d,"master":%d,"apu":%d}}',
      frame, row, tick, master, apu4000
    )
  end
end

local jf = assert(io.open({out_json!r}, "w"))
jf:write('{{"tested_direct":' .. tostring(tested_direct) .. ',"ticks":[' .. table.concat(rows, ",") .. '],"direct":[' .. table.concat(direct, ",") .. ']}}\\n')
jf:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, info["rom_path"], lua, timeout=60)
        with open(out_json, "r", encoding="utf-8") as f:
            data = json.load(f)

        assert data["tested_direct"], f"[{label}] failed to run direct volume-slide boundary tests"

        groove = "-DSOUND_TICK_BIAS" in flags
        expected_rows = expected_volume_slide_rows(groove)
        by_row = {}
        for t in data["ticks"]:
            by_row.setdefault(t["row"], []).append(t)

        assert sorted(by_row.keys()) == list(range(len(expected_rows))), (
            f"[{label}] unexpected volume-slide row set: {sorted(by_row.keys())}"
        )
        for row_idx, want_masters in enumerate(expected_rows):
            rt = by_row[row_idx]
            got_masters = [t["master"] for t in rt]
            assert got_masters == want_masters, (
                f"[{label}] row {row_idx} master mismatch: "
                f"expected {[hex(v) for v in want_masters]}, got {[hex(v) for v in got_masters]}"
            )
            want_apus = [0x30 | (v >> 4) for v in want_masters]
            got_apus = [t["apu"] for t in rt]
            assert got_apus == want_apus, (
                f"[{label}] row {row_idx} $4000 mismatch: "
                f"expected {[hex(v) for v in want_apus]}, got {[hex(v) for v in got_apus]}"
            )

        got_direct = {d["name"]: d for d in data["direct"]}
        for name, start, amt, want_master in direct_cases:
            got = got_direct[name]
            assert got["master"] == want_master, (
                f"[{label}] direct {name} (start={hex(start)}, amt={hex(amt)}): "
                f"expected master {hex(want_master)}, got {hex(got['master'])}"
            )
            assert got["amount"] == amt, (
                f"[{label}] direct {name} clobbered slide.amount: "
                f"expected {hex(amt)}, got {hex(got['amount'])}"
            )
            want_apu = 0x30 | (want_master >> 4)
            assert got["apu"] == want_apu, (
                f"[{label}] direct {name} $4000 mismatch: "
                f"expected {hex(want_apu)}, got {hex(got['apu'])}"
            )

        return {
            "label": label,
            "rows_checked": len(expected_rows),
            "ticks": len(data["ticks"]),
            "direct_cases": len(direct_cases),
            "passed": True,
        }


HEADER_HARNESS_ASM = r"""
.include <common/ldc.h>
.include <sound/sound.h>
.include <sound/song-header.h>

.dataseg
.public phase .byte
.codeseg
.public reset
.public nmi
.public irq
.public song_table
.public body_a
.public body_b
.public table_a
.public table_b
.extrn clear_ram:proc
.extrn play_dmc_sample:proc
.extrn process_dmc_pattern_byte:proc
.extrn sequencer_tick:proc
.public first_part
.public body_disabled

first_part:                         ; $E0FC..$E103
    emit_song_header body_a, table_a, 0, SONG_FLAGS, 1
.rept 250
.db 0
.endm
table_a:                            ; $E1FE..$E201
.db $0F,$21,$40,$00

.proc reset
    sei
    cld
    ldx #$FF
    txs
    jsr clear_ram
    jsr sound_init
    lda #1
    jsr start_song
    inc phase
    lda #0
    jsr play_dmc_sample
    inc phase
    lda #1
    jsr play_dmc_sample
    lda #$40
    jsr play_dmc_sample

    ; A catalog caller can install a mapped header without a song_table slot.
    ldcay second_part
    ldx #2
    jsr start_song_header
    inc phase
    lda #0
    jsr play_dmc_sample

    lda #2
    jsr start_song
    inc phase
    lda #0
    jsr process_dmc_pattern_byte
    lda #$86
    jsr process_dmc_pattern_byte
    inc phase

    ; Exercise the pointer check separately, even with a malformed count.
    ldcay null_with_count
    ldx #3
    jsr start_song_header
    inc phase
    lda #0
    jsr play_dmc_sample

    ldcay second_part
    ldx #2
    jsr start_song_header
    inc phase
    lda #63
    jsr play_dmc_sample
    inc phase
    lda #64
    jsr play_dmc_sample
    lda #$FF
    jsr play_dmc_sample
    inc phase

    ; Fetch $F2 and its operand from a real row. Muting blocks the drum only.
    lda #$10
    jsr mixer_set_muted_channels
    lda #1
    jsr start_song
    jsr sequencer_tick
    inc phase
    lda #0
    jsr mixer_set_muted_channels
    ldcay disabled_part
    ldx #4
    jsr start_song_header
    jsr sequencer_tick
    inc phase
  - jmp -
.endp

nmi:
irq:
    rti

song_table:
.dw 0, first_part, silent_part
second_part:
    emit_song_header body_b, table_b, $BEEF, SONG_GROOVE, 64
silent_part:
    emit_song_header body_a, 0, 0, SONG_FLAGS, 0
null_with_count:
    emit_song_header body_a, 0, 0, SONG_FLAGS, 1
disabled_part:
    emit_song_header body_disabled, table_a, 0, SONG_FLAGS, 1
body_disabled:
.db $FF,$FF,$FF,$FF,$FF
.dw 0,patterns
.db 0,$FF
body_a:
.db $FF,$FF,$FF,$FF,0,3
.dw 0,patterns
.db 0,$FF
patterns:
.dw drum_row
drum_row:
.db 1,1,$F2,9,0
body_b:
.db $FF,$FF,$FF,$FF,0,5
.dw 0,0
table_b:
.db $0C,$23,$41,$00
.rept 62
.db 0,0,0,0
.endm
.db $0D,$24,$42,$00
.end
"""


def run_header_suite(fceux_path: str) -> None:
    with tempfile.TemporaryDirectory(prefix="part_header_") as td:
        info = build_test_rom(td, HEADER_HARNESS_ASM, [], "part_header", dmc=True)
        syms = info["syms"]
        if (syms["first_part"], syms["table_a"]) != (0xE0FC, 0xE1FE):
            raise RuntimeError("Header and DMC fixtures must straddle page boundaries")
        fifth = syms["tracks"] + 4 * info["stride"]
        output = os.path.join(td, "part.log")
        # FCEUX 2.6.5 lacks memory.registerread. Hook the actual LDA (zp),Y
        # instructions instead, so even an invalid read with no APU write fails.
        with open(info["rom_path"], "rb") as f:
            rom = f.read()
        pc = syms["play_dmc_sample"]
        reads = []
        while pc < info["obj_spans"]["dmc.o"][1]:
            op = rom[16 + pc - info["prg_origin"]]
            if op == 0x60:  # RTS
                break
            if op == 0xB1:
                reads.append(str(pc))
            pc += xorobj2.OP_LEN[op]
        if len(reads) != 4:
            raise RuntimeError(f"Expected four indirect DMC reads, found {len(reads)}")
        lua = f"""
local f = assert(io.open({output!r}, "w"))
local phase = 0
memory.registerexec({syms['sequencer_load']}, 1, function()
  local ptr = memory.getregister("a") + 256 * memory.getregister("y")
  f:write(string.format("load %d %04X ", memory.readbyte({syms['current_song']}), ptr))
  for i = 0, {xorobj2.SONG_HEADER.size - 1} do
    f:write(string.format("%02x", memory.readbyte({syms['active_song']} + i)))
  end
  f:write("\\n")
end)
memory.registerwrite({syms['phase']}, 1, function(addr, size, v)
  phase = v
  if v == 5 then
    f:write("speed ", memory.readbyte({fifth}), "\\n")
  elseif v == 10 or v == 11 then
    f:write("track5 ", memory.readbyte({fifth}), " ",
            memory.readbyte({fifth + info['track_offsets']['order_pos']}), "\\n")
  end
end)
for _, pc in ipairs({{{",".join(reads)}}}) do
  memory.registerexec(pc, 1, function()
    f:write("read ", phase, " ", memory.getregister("y"), "\\n")
  end)
end
memory.registerwrite(0x4010, 6, function(addr, size, v)
  if phase > 0 then f:write(string.format("%d %04X %02X\\n", phase, addr, v)) end
end)
emu.speedmode("maximum")
for i=1,10 do
  emu.frameadvance()
  if phase == 11 then break end
end
f:write("done ", phase, "\\n")
f:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, info["rom_path"], lua, timeout=30)
        with open(output, encoding="ascii") as f:
            actual = f.read().splitlines()

        def trigger(phase, rate, dac, address, index=0):
            events = []
            for i, value in enumerate((rate, dac, address, 0)):
                events.append(f"read {phase} {4 * index + i}")
                events.append(f"{phase} {0x4010 + i:04X} {value:02X}")
            return events + [f"{phase} 4015 0F", f"{phase} 4015 1F"]

        def load(part, body, table, banks, timing, count):
            raw = xorobj2.SONG_HEADER.pack(body, table, banks, timing, count)
            return [f"load {part} {body:04X} {raw.hex()}"]

        first = load(1, syms["body_a"], syms["table_a"], 0, 0, 1)
        second = load(2, syms["body_b"], syms["table_b"], 0xBEEF, 2, 64)
        expected = (first + trigger(1, 15, 0x21, 0x40)
                    + second + trigger(3, 12, 0x23, 0x41)
                    + load(2, syms["body_a"], 0, 0, 0, 0) + ["speed 6"]
                    + load(3, syms["body_a"], 0, 0, 0, 1)
                    + second + trigger(7, 13, 0x24, 0x42, index=63)
                    + first + ["track5 9 1"]
                    + load(4, syms["body_disabled"], syms["table_a"], 0, 0, 1)
                    + ["track5 9 255", "done 11"])
        if actual != expected:
            raise RuntimeError(f"DMC handoff, timing or guard mismatch: {actual!r}")


# A single player must switch timing in either direction without a rebuild.
# Tracks 0, 2 and 4 stay in sync while speed commands come from different
# channels. Decrease speed on the first channel so later tracks also advance
# on that tick, then increase it on the last. Part 6 uses raw $FA order speeds.
TIMING_HARNESS_ASM = r"""
.include <common/ldc.h>
.include <sound/sound.h>
.include <sound/song-header.h>

.dataseg
ticks_left .byte
.codeseg
.public reset
.public nmi
.public irq
.public song_table
.public loaded
.public tick_done
.extrn clear_ram:proc
.extrn sequencer_tick:proc

reset:
    sei
    cld
    ldx #$FF
    txs
    jsr clear_ram
    jsr sound_init
    lda #$10
    jsr mixer_set_muted_channels
    ldcay groove
    jsr run_part
    ldcay literal
    jsr run_part
    ldcay adjusted
    jsr run_part
    ldcay literal
    jsr run_part
    ldcay groove
    jsr run_part
    ldcay staggered
    jsr run_part
    lda #0
    jsr mixer_set_muted_channels
    ldcay null_kit
    jsr run_part
finished:
    jmp finished
run_part:
    ldx #1
    jsr start_song_header
loaded:
    lda #60
    sta ticks_left
  - jsr sequencer_tick
tick_done:
    dec ticks_left
    bne -
    rts
nmi:
irq:
    rti

song_table:
.dw 0, literal
groove:
    emit_song_header body, kit, 0, SONG_GROOVE, 1
literal:
    emit_song_header body, kit, 0, 0, 1
adjusted:
    emit_song_header body, kit, 0, SONG_EXTRA_TICK, 1
staggered:
    emit_song_header orders, 0, 0, SONG_EXTRA_TICK | SONG_GROOVE, 0
null_kit:
    emit_song_header body, 0, 0, SONG_EXTRA_TICK, 0
kit:
.db $0F,$21,$40,0
body:
.db 0,5,$FF,2,5,$FF,4,5
.dw 0,patterns
.db 0,$FF,1,$FF,2,$FF
patterns:
.dw pulse,empty,drums
pulse:
.db 16,$30,$C4,$F3,$F2,3,$F3,0   ; compact then extended on rows 4 and 5
drums:
.db 16,$C0,$88,0,$F2,9,0,0       ; rows 6 and 7, each followed by sample 0
orders:
.db 0,5,4,5,8,5,12,5,16,5
.dw 0,patterns
.db $FA,2,1,$FF, $FA,3,1,$FF, $FA,4,1,$FF, $FA,5,1,$FF, $FA,6,1,$FF
empty:
.db 64,0,0,0,0,0,0,0,0
.end
"""


def run_timing_suite(fceux_path: str) -> None:
    with tempfile.TemporaryDirectory(prefix="runtime_timing_") as td:
        info = build_test_rom(td, TIMING_HARNESS_ASM, [], "runtime_timing", dmc=True)
        syms = info["syms"]
        if info["stride"] != 13 or info["mixer_size"] != 121:
            raise RuntimeError("Runtime timing must use the common 13-byte layout")
        output = os.path.join(td, "timing.log")
        lua = f"""
local f = assert(io.open({output!r}, "w"))
local part, tick = 0, 0
local tracks, bias = {syms['tracks']}, {syms['tick_bias_pos']}
memory.registerexec({syms['loaded']}, 1, function()
  part, tick = part + 1, 0
  for i = 0, 4 do
    if memory.readbyte(bias + i) ~= 0 then f:write("stale groove position\\n") end
    local t = tracks + 13 * i
    if memory.readbyte(t + 2) ~= 255 then
      f:write("start ", part, " ", i, " ", memory.readbyte(t), "\\n")
    end
  end
end)
memory.registerexec({syms['fetch_pattern_byte']}, 1, function()
  if memory.getregister("x") ~= 13 * memory.readbyte({syms['track_index']}) then
    f:write("incorrect logical track index\\n")
  end
end)
memory.registerexec({syms['tick_done']}, 1, function()
  for i = 0, 4 do
    local t = tracks + 13 * i
    if memory.readbyte(t + 2) ~= 255 then
      f:write(part, " ", tick, " ", i, " ", memory.readbyte(t + 9), " ",
              memory.readbyte(t + 1), " ", memory.readbyte(t), "\\n")
    end
  end
  tick = tick + 1
end)
memory.registerwrite(0x4010, 6, function()
  if part > 0 then f:write("unexpected sample write\\n") end
end)
emu.speedmode("maximum")
for i = 1, 12 do
  emu.frameadvance()
  if part == 7 and tick == 60 then break end
end
f:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, info["rom_path"], lua, timeout=30)
        with open(output, encoding="ascii") as f:
            actual = f.read().splitlines()

        expected = []
        for part, flags in enumerate((2, 0, 1, 0, 2, 3, 1), 1):
            extra = flags & 1
            channels = range(5) if part == 6 else (0, 2, 4)
            frames = {}
            for i in channels:
                expected.append(f"start {part} {i} {5 + extra}")
                frames[i] = []
                # Derive intervals from the score, independently of the player.
                for row in range(64):
                    score = (5, 5, 5, 5, 4, 3, 8, 9)
                    speed = i + 2 if part == 6 else score[min(row, 7)] + extra
                    first = -1 if flags & 2 and row % 4 == 3 else 0
                    for tick in range(first, speed):
                        frames[i].append(f"{row} {tick & 255} {speed}")
                    if len(frames[i]) >= 60:
                        break
            for frame in range(60):
                expected.extend(f"{part} {frame} {i} {frames[i][frame]}" for i in channels)
        for i, (want, got) in enumerate(zip(expected, actual)):
            if got != want:
                raise RuntimeError(f"Runtime timing event {i}: wanted {want!r}, got {got!r}")
        if len(actual) != len(expected):
            raise RuntimeError(f"Runtime timing: {len(actual)} events, expected {len(expected)}")


def main() -> None:
    ap = argparse.ArgumentParser(description="Run synthetic 6502/FCEUX effect unit tests")
    ap.add_argument("--fceux", default=verify_sound.DEFAULT_FCEUX)
    args = ap.parse_args()

    run_header_suite(args.fceux)
    print("PASS part headers and DMC handoffs")

    run_timing_suite(args.fceux)
    print("PASS runtime timing switches, muted fifth track and per-track groove")

    configs = [
        ("std-common", []),
        ("groove-common", ["-DSOUND_TICK_BIAS"]),
    ]
    for label, flags in configs:
        res = build_and_run_cut_suite(flags, label, args.fceux)
        print(f"PASS cut     {label:20s}: {res}")

    for label, flags in configs:
        res = build_and_run_vibrato_arp_suite(flags, label, args.fceux)
        print(f"PASS vib/arp {label:20s}: {res}")

    for label, flags in configs:
        res = build_and_run_envelope_suite(flags, label, args.fceux)
        print(f"PASS env     {label:20s}: {res}")

    for label, flags in configs:
        res = build_and_run_volume_slide_suite(flags, label, args.fceux)
        print(f"PASS volslide {label:19s}: {res}")

    print("ALL SYNTHETIC EFFECT AND ENVELOPE TESTS PASSED!")


if __name__ == "__main__":
    main()
