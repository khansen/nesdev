#!/usr/bin/env python3
"""Compare the same XM phrase on the NES and Game Boy pulse players."""

import argparse
import re
import struct
import subprocess
import tempfile
from pathlib import Path
from typing import NamedTuple

import test_effects
import verify_sound


# XM cells contain note, instrument, volume column, effect and parameter.
ROWS = [
    (36, 1, 0, 0, 0x37),  # arpeggio
    (0, 0, 0, 4, 0x73),   # held vibrato
    (0, 0, 0, 0, 0x38),   # back to arpeggio
    (0, 0, 0, 0, 0x49),   # repeated command
    (36, 0, 0, 0, 0x38),  # new note without a new instrument
    (24, 0, 0, 3, 4),     # portamento
    (0, 0, 0, 14, 0xC4),  # held cut
    (36, 2, 0, 4, 0x73),  # three-tick delay
    (0, 0, 0, 4, 0x74),   # held vibrato, new depth
    (36, 1, 0, 4, 0x73),  # zero delay
    (0, 0, 0, 15, 15),    # last compact speed
    (0, 0, 0, 15, 16),    # first extended speed
    (0, 0, 0, 15, 5),
]

# The second pulse holds a note across a cut, followed by vibrato,
# arpeggio or a volume command. A fresh note starts each case.
NOTE = (36, 1, 0, 0, 0)
CUT = (0, 0, 0, 14, 0xC2)
EMPTY = (0,) * 5
CUT_ROWS = [
    NOTE, CUT, (0, 0, 0, 4, 0x73),
    NOTE, CUT, (0, 0, 0, 0, 0x37),
    NOTE, CUT, (0, 0, 0x30, 0, 0),
]


def channels(i, lead):
    pulse = CUT_ROWS[i] if i < len(CUT_ROWS) else EMPTY
    # Keep all GB tracks scheduled. SetSpeed would re-enable a disabled
    # track with no order data. The wave track plays only a zero volume.
    wave = (0, 0, 0x10, 0, 0) if i == 0 else EMPTY
    noise = (NOTE, CUT)[i] if i < 2 else EMPTY
    return bytes(lead + pulse + wave + noise + EMPTY)


def phrase():
    header = struct.pack("<17s20sB20sHI8H256s", b"Extended Module: ", b"compat",
                         0x1A, b"test", 0x0104, 276, 1, 0, 5, 1, 2, 1, 5, 125, b"")
    cells = b"".join(channels(i, row) for i, row in enumerate(ROWS))
    pattern = struct.pack("<IBHH", 9, 0, len(ROWS), len(cells)) + cells
    # The players supply the instruments. The XM needs only named slots.
    instruments = b"".join(struct.pack("<I22sBH", 29, name, 0, 0)
                           for name in (b"Pulse", b"Delayed pulse"))
    return header + pattern + instruments


class Tick(NamedTuple):
    row: int
    tick: int
    speed: int
    effect: int
    phase: int
    master: int
    period: int
    pulse2: int
    wave: int
    noise: int


NES = """
test_instrument_table:
.dw sustain
.db 0, 0, 0, 0, 0, 0
.dw sustain
.db 3, 0, 0, 0, 0, 0
sustain:
.db $F0, $00,$F0,$FF, $F0,$00,$00, $FF,$FF
"""


def nes_trace(root, asm, extra, fceux):
    driver = test_effects.TEST_DRIVER_ASM.replace("SONG_FLAGS", "SONG_EXTRA_TICK" if extra else "0")
    info = test_effects.build_test_rom(str(root), driver + NES + asm + "\n.end\n", [], "compat")
    syms = info["syms"]
    track, mixer = syms["tracks"], syms["mixer"]
    off = info["track_offsets"]
    trace = root / "nes.txt"
    lua = f"""
local out = assert(io.open({str(trace)!r}, "w"))
local read = memory.readbyte
local playing = false
local apu = {{}}
memory.registerwrite(0x4004, 12, function(addr, _, value)
  apu[addr] = value or memory.getregister("a")
end)
memory.registerexec({syms["update_sound"]}, 1, function() playing = true end)
emu.speedmode("maximum")
for i = 1, 120 do
  playing = false
  emu.frameadvance()
  if playing then
    local kind = read({mixer + 3})
    local phase = read({mixer} + (kind == 5 and 5 or 7))
    local timer = apu[0x4006] + 256 * (apu[0x4007] % 8)
    local pulse2 = timer < 8 and 0 or apu[0x4004] % 16
    out:write(string.format("%d %d %d %d %d %d %d %d %d %d\\n",
      read({track + off["row"]}), read({track + off["tick"]}), read({track}),
      kind, phase, read({mixer + 4 * info["stride"] + 8}), read({mixer + 1}) + 256 * read({mixer + 2}),
      pulse2, apu[0x4008] % 128, apu[0x400c] % 16))
  end
end
out:close()
emu.exit()
"""
    verify_sound.run_fceux(fceux, info["rom_path"], lua, timeout=60)
    return [Tick(*map(int, line.split())) for line in trace.read_text().splitlines()]


GB = r"""
INCLUDE "sound-engine.s"

SECTION "Dispatch", ROM0[$28]
    add a
    pop hl
    ld e, a
    ld d, 0
    add hl, de
    ld e, [hl]
    inc hl
    ld d, [hl]
    push de
    ret

SECTION "Entry", ROM0[$100]
    nop
    jp Test
SECTION "Test", ROM0[$150]
MACRO capture
    ld a, [wTracks + \1]
    ld [de], a
    inc de
ENDM
Test:
    di
    ld sp, $fffe
    ld a, $80
    ldh [rNR52], a
    ld hl, test_song
    call StartSong
    ld de, $c200
    ld b, 110
.tick:
    push bc
    push de
    call UpdateSound
    pop de
    capture Track_Pattern_Row
    capture Track_Tick
    capture Track_Speed
    capture Track_Effect_Kind
    capture Track_Effect_Pos
    capture Track_MasterVol
    capture Track_PeriodLo
    capture Track_PeriodHi
    ldh a, [hShadowNR22]
    ld [de], a
    inc de
    ldh a, [hShadowNR32]
    ld [de], a
    inc de
    ldh a, [hShadowNR42]
    ld [de], a
    inc de
    pop bc
    dec b
    jr nz, .tick
    ld a, $aa
    ld [$c100], a
    jr @
test_instrument_table:
    dw Sustain
    db 0,0,0,$80,0,0
    dw Sustain
    db 3,0,0,$80,0,0
Sustain:
    db $f0, 0,$f0,$ff, $18,0,0, $ff,$ff
"""


def gb_trace(root, asm, extra, lib, pyboy):
    (root / "test.s").write_text(GB + asm)
    flags = ["-DNO_SONG_SPEED_ADJUSTMENT"] if extra else []
    subprocess.run(["rgbasm", *flags, "-I", lib, "-o", "test.o", "test.s"], cwd=root, check=True)
    subprocess.run(["rgblink", "-o", "test.gb", "test.o"], cwd=root, check=True)
    subprocess.run(["rgbfix", "-v", "test.gb"], cwd=root, check=True)
    gb = pyboy(str(root / "test.gb"), window="null", sound_emulated=True, log_level="ERROR")
    try:
        gb.set_emulation_speed(0)
        gb.tick(150, False, False)
        if gb.memory[0xc100] != 0xaa:
            raise RuntimeError("GB fixture did not finish")
        record = struct.Struct("<6BH3B")
        data = bytes(gb.memory[0xc200:0xc200 + 110 * record.size])
        return [Tick(*row) for row in record.iter_unpack(data)]
    finally:
        gb.stop(save=False)


def check(label, actual, expected):
    if actual != expected:
        raise AssertionError(f"{label}: expected {expected}, got {actual}")


def convert(root, gb):
    tool = "xm2gb" if gb else "xm2nes"
    result = subprocess.run([tool, "test.xm"], cwd=root, text=True, capture_output=True, check=True)
    check(tool + " warnings", result.stderr, "")
    pattern, descriptor = result.stdout.split("test_song:")
    initial = 6 if gb else 5
    for track, line in enumerate(descriptor.splitlines()[1:5]):
        check(f"{tool} track {track} offset/speed", line.split()[1], f"{3 * track},{initial}")
    pattern = pattern.split("test_chn1_ptn0:")[0]
    data = bytes.fromhex(" ".join(re.findall(r"\$([0-9A-Fa-f]{2})", pattern)))
    speeds = bytes.fromhex("CF F3 F2 11 F3 C5 F3" if gb else "CF F3 F2 10 F3 C5 F3")
    check(tool + " speed commands", data[-7:], speeds)
    return result.stdout


# Period table entries for note 36 and its arpeggio intervals. The two
# machines use different timer encodings, so compare semitones.
NES_NOTES = {254: 0, 213: 3, 201: 4, 169: 7, 160: 8, 151: 9}
GB_NOTES = {1798: 0, 1838: 3, 1850: 4, 1881: 7, 1891: 8, 1900: 9}


def verify(system, extra, trace):
    gb = system == "GB"
    label = f"{system} initial {5 + extra}"
    initial = 5 + extra
    changes = [16, 17, 6] if gb or extra else [15, 16, 5]
    speeds = [initial] * 10 + changes
    rows = []
    offset = 0
    for row, speed in enumerate(speeds):
        ticks = trace[offset:offset + speed]
        check(f"{label} row {row}", [(t.row, t.tick, t.speed) for t in ticks],
              [(row, tick, speed) for tick in range(speed)])
        rows.append(ticks)
        offset += speed
    if len(trace) <= offset:
        raise AssertionError(f"{label} missing loop restart")
    check(label + " loop", trace[offset][:3], (0, 0, changes[-1]))
    check(label + " silent wave/triangle", set(t.wave for t in trace), {0})
    check(label + " effects", [r[0].effect for r in rows[:10]], [5, 4, 5, 5, 5, 3, 8, 4, 4, 4])

    # GB reuses the vibrato position on row 2, then restarts on the new
    # note on row 4. NES resumes its own saved arpeggio position on both.
    notes = GB_NOTES if gb else NES_NOTES
    # Each interval lasts two ticks. Only the first tick of the top note
    # remains when the inherited position is already at or past five.
    if gb:
        phases = (0, 5, 5 if extra else 4, 0)
    else:
        phases = (0, 0, 0, 0) if extra else (0, 5, 4, 3)
    first = []
    for row, phase in zip((0, 2, 3, 4), phases):
        chord = ROWS[row][4]
        intervals = (0, chord >> 4, chord & 15)
        expected = [intervals[((phase + i) % 6) // 2] for i in range(initial)]
        actual = [notes.get(t.period) for t in rows[row]]
        check(f"{label} row {row} semitones", actual, expected)
        first.append(actual[0])

    base = rows[0][0].period
    hz = 131072 / (2048 - base) if gb else 1789772.7 / (16 * (base + 1))
    check(label + " pulse pitch (Hz)", round(hz, 1), 524.3 if gb else 438.7)
    step = -4 if gb else 4
    check(label + " portamento", [t.period for t in rows[5]],
          [rows[4][-1].period + step * i for i in range(1, initial + 1)])

    # EC4 clears the pulse timer on NES and track volume on GB.
    check(label + " held cut after slide",
          [t.master == 0 if gb else t.period == 0 for t in rows[6]],
          [tick >= 4 for tick in range(initial)])

    # EC2 on the other pulse. A pitch effect restores a cut NES timer,
    # whereas a volume command restores the GB level.
    for row, level in zip((1, 4, 7), (0, 0, 8) if gb else (15, 15, 0)):
        check(f"{label} pulse cut row {row}", [t.pulse2 for t in rows[row]],
              [15, 15] + [0] * (initial - 2))
        check(f"{label} after cut row {row+1}", [t.pulse2 for t in rows[row + 1]],
              [level] * initial)
    check(label + " noise cut", [t.noise for t in rows[1]],
          [15, 15] + [0 if gb else 15] * (initial - 2))

    # Phase is sampled after each effect tick. Speed 7 advances by seven.
    delay = 0 if gb else 3
    for row, start, wait in [(1, initial % 6 if gb else 0, 0), (7, 0, delay),
                             (8, 7 * (initial - delay), delay), (9, 0, 0)]:
        check(f"{label} row {row} vibrato", [t.phase for t in rows[row]],
              [start + 7 * max(0, i + 1 - wait) for i in range(initial)])
    # Timer values rise together for this command, but NES pitch falls.
    check(label + " vibrato pitch", [t.period - base for t in rows[9]],
          [0, 3, 5, 5, 2, -1][:initial])
    print(f"{label}  {hz:.1f} Hz  speed changes {changes}  first intervals {first}  "
          f"vibrato delay {delay}  cut tick 4")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gbdev", required=True, type=Path, help="path to the gbdev checkout")
    args = parser.parse_args()
    try:
        from pyboy import PyBoy
    except ImportError as exc:
        parser.error(f"PyBoy is required ({exc})")
    lib = args.gbdev.resolve() / "lib/gb"
    fceux = verify_sound.resolve_default_fceux()
    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        (root / "test.xm").write_bytes(phrase())
        nes = convert(root, False)
        gb = convert(root, True)
        for extra in (False, True):
            verify("NES", extra, nes_trace(root, nes, extra, fceux))
            verify("GB", extra, gb_trace(root, gb, extra, lib, PyBoy))


if __name__ == "__main__":
    main()
