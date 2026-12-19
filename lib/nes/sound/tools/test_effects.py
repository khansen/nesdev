#!/usr/bin/env python3
"""Synthetic 6502 + FCEUX unit tests for lib/nes/sound/ effect behavior.

Assembles minimal real NES test ROMs against the actual lib/nes/sound/ sources
and runs them in offscreen NTSC FCEUX to verify:
  - Step 3 note-cut invariants across all 4 build configurations:
      (standard vs SOUND_TICK_BIAS) x (6a29e72 vs SOUND_LEGACY_EFFECT_HANDLER)
    covering EC0, repeated cuts, portamento -> held EC4, intervening rows
    before EC5, shared-state protection, counters above delay (both before
    cut command and directly in cut_tick), and biased groove rows (tick=255).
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
COMMON_DIR = os.path.join(REPO_ROOT, "music", "bob-omb-battlefield", "src", "common")
SOUND_DIR = os.path.join(REPO_ROOT, "lib", "nes", "sound")

INES_HEADER = bytes([
    0x4E, 0x45, 0x53, 0x1A,  # "NES\x1A"
    1,                       # 1 x 16 KiB PRG
    1,                       # 1 x 8 KiB CHR
    0, 0, 0, 0, 0, 0, 0, 0, 0, 0,
])

TEST_HARNESS_ASM = r"""
.include <common/ptr.h>
.include <common/ldc.h>
.include <sound/sound.h>
.include <sound/mixer.h>
.include <sound/track.h>

.dataseg
frame_done .byte

.codeseg
.public reset
.public nmi
.public irq
.public song_table
.public dmc_sample_table

.extrn clear_ram:proc
.extrn set_play_note_callback:proc
.extrn mixer_reset:proc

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
    jsr mixer_reset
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

dmc_sample_table:
.db 0,0,0,0

song_table:
.dw 0
.dw test_song

; Instrument 0: constant full volume envelope, 0 vibrato delay, no default effect
test_env:
.db $F0, $00, $01, $FF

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
link{file=sound.o}
link{file=test_main.o}
pad{origin=$FFFA}
link{file=vectors.o}
bank{size=$2000}
"""


def build_and_run_cut_suite(flags: list[str], label: str, fceux_path: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"cut_test_{label}_") as td:
        with open(os.path.join(td, "header.bin"), "wb") as f:
            f.write(INES_HEADER)
        with open(os.path.join(td, "test_main.asm"), "w", encoding="utf-8") as f:
            f.write(TEST_HARNESS_ASM)
        with open(os.path.join(td, "link.s"), "w", encoding="utf-8") as f:
            f.write(LINK_S)

        inc_common_parent = os.path.dirname(COMMON_DIR)
        inc_sound_parent = os.path.dirname(SOUND_DIR)
        aflags = [
            "xasm", "--debug",
            f"-I{inc_sound_parent}",
            f"-I{td}",
            f"-I{inc_common_parent}",
            "-DNO_SFX", "-DNO_DMC", "-DNO_SPEED_ADJUSTMENT",
        ] + flags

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
        for obj, src in sources:
            res = subprocess.run(aflags + [src, "-o", os.path.join(td, obj)], capture_output=True, text=True)
            if res.returncode != 0:
                raise RuntimeError(f"[{label}] xasm failed on {src}:\n{res.stdout}\n{res.stderr}")
        res = subprocess.run(["xlnk", "link.s"], cwd=td, capture_output=True, text=True)
        if res.returncode != 0:
            raise RuntimeError(f"[{label}] xlnk failed:\n{res.stdout}\n{res.stderr}")

        info = xorobj2.resolve_project(td)
        syms = info["syms"]
        tracks = syms["tracks"]
        mixer = syms["mixer"]
        off = info["track_offsets"]
        row_addr = tracks + off["row"]
        tick_addr = tracks + off["tick"]
        ord_addr = tracks + off["order_pos"]
        # tonal_state[0]: 0=period_index, 1=period.lo, 2=period.hi, 3=effect.kind,
        #                 4=param, 5=delay/ctrl/arp_pos, 6=counter/target.lo, 7=pos/target.hi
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


def main() -> None:
    ap = argparse.ArgumentParser(description="Run synthetic 6502/FCEUX effect unit tests")
    ap.add_argument("--fceux", default=verify_sound.DEFAULT_FCEUX)
    args = ap.parse_args()

    configs = [
        ("std-common", []),
        ("std-legacy", ["-DSOUND_LEGACY_EFFECT_HANDLER"]),
        ("groove-common", ["-DSOUND_TICK_BIAS"]),
        ("groove-legacy", ["-DSOUND_TICK_BIAS", "-DSOUND_LEGACY_EFFECT_HANDLER"]),
    ]
    for label, flags in configs:
        res = build_and_run_cut_suite(flags, label, args.fceux)
        print(f"PASS {label:16s}: {res}")
    print("ALL SYNTHETIC CUT UNIT TESTS PASSED ACROSS ALL 4 CONFIGURATIONS!")


if __name__ == "__main__":
    main()
