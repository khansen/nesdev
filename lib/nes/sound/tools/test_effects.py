#!/usr/bin/env python3
"""Synthetic 6502 + FCEUX unit tests for lib/nes/sound/ effect behavior.

Assembles minimal real NES test ROMs against the actual lib/nes/sound/ sources
and runs them in offscreen NTSC FCEUX to verify:
  - Step 3 note-cut invariants across all 4 build configurations:
      (standard vs SOUND_TICK_BIAS) x (6a29e72 vs SOUND_LEGACY_EFFECT_HANDLER)
    covering EC0, repeated cuts, portamento -> held EC4, intervening rows
    before EC5, shared-state protection, counters above delay (both before
    cut command and directly in cut_tick), and biased groove rows (tick=255).
  - Step 7 vibrato delay isolation (authored delay 0 and nonzero authored
    delay 3 on held notes and new notes after portamento/arpeggio) and
    arpeggio phase policies (default side effect, isolated set_period,
    fresh-trigger reset preserving repeated held commands, and reset on
    every arpeggio command).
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


VIBRATO_AND_ARP_HARNESS_ASM = r"""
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

dmc_sample_table:
.db 0,0,0,0

song_table:
.dw 0
.dw test_song

test_env:
.db $F0, $00, $01, $FF

; Instrument 0: authored vibrato delay = 0
; Instrument 1: authored vibrato delay = 3 (nonzero!)
test_instruments:
.dw test_env
.db 0, 0, 0, 0, 0, 0
.dw test_env
.db 3, 0, 0, 0, 0, 0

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
.db 9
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
; Row 8 bitmask: row 8 active ($01)
.db $01
; Row 8: held vibrato $73 (instr 1, delay 3)
.db $E4, $73, $F3
.end
"""


def build_and_run_vibrato_arp_suite(flags: list[str], label: str, fceux_path: str) -> dict:
    with tempfile.TemporaryDirectory(prefix=f"vibarp_test_{label}_") as td:
        with open(os.path.join(td, "header.bin"), "wb") as f:
            f.write(INES_HEADER)
        with open(os.path.join(td, "test_main.asm"), "w", encoding="utf-8") as f:
            f.write(VIBRATO_AND_ARP_HARNESS_ASM)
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

        if "-DSOUND_ISOLATED_VIBRATO_DELAY" in flags:
            # Row 1: held vibrato (instr 0, delay 0) runs immediately on tick 0 (pre_b6==0, b7 advances 0->7!)
            assert by_row[1][0]["pre_b6"] == 0 and by_row[1][0]["b7"] == 7, (
                f"[{label}] row 1 held vib delay=0 did not run immediately: {by_row[1]}"
            )
            # Row 6: new note + vibrato (instr 0, delay 0) after portamento (b5=$80): MUST run immediately!
            assert by_row[6][0]["pre_b6"] == 0 and by_row[6][0]["b7"] == 7, (
                f"[{label}] row 6 new note vib delay=0 waited after portamento: {by_row[6]}"
            )
            # Row 7: instr 1 (authored delay=3!) + new note + vibrato -> waits ticks 0,1,2; runs on tick 3!
            assert [t["pre_b6"] for t in by_row[7]] == [3, 2, 1, 0, 0], (
                f"[{label}] row 7 new note delay=3 counters wrong: {by_row[7]}"
            )
            assert [t["b7"] for t in by_row[7]] == [0, 0, 0, 7, 14], (
                f"[{label}] row 7 new note delay=3 pos wrong: {by_row[7]}"
            )
            # Row 8: instr 1 (authored delay=3!) + held vibrato -> waits ticks 0,1,2; runs on tick 3!
            assert [t["pre_b6"] for t in by_row[8]] == [3, 2, 1, 0, 0], (
                f"[{label}] row 8 held vib delay=3 counters wrong: {by_row[8]}"
            )
            if "-DSOUND_LEGACY_EFFECT_HANDLER" in flags:
                # Legacy handler resets vibrato.pos to 0 on $E4, never to delay (3)!
                assert [t["b7"] for t in by_row[8]] == [0, 0, 0, 7, 14], (
                    f"[{label}] row 8 legacy held vib delay=3 pos wrong: {by_row[8]}"
                )
            else:
                assert by_row[8][2]["b7"] == by_row[7][-1]["b7"] and by_row[8][3]["b7"] == by_row[7][-1]["b7"] + 7, (
                    f"[{label}] row 8 held vib delay=3 pos wrong: {by_row[8]}"
                )

        if "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD" not in flags:
            # Default: vibrato calls set_period -> mutates b5 (arp.pos) across row 1!
            assert by_row[1][-1]["b5"] == 4, f"[{label}] expected default set_period side effect b5=4: {by_row[1]}"
        else:
            # Isolated set_period: vibrato NEVER touches b5 (arp.pos stays 5 across row 1)!
            assert all(t["b5"] == 5 for t in by_row[1]), (
                f"[{label}] isolated set_period still mutated b5: {by_row[1]}"
            )
            # Precedence: SOUND_ARPEGGIO_RESET_CMD takes precedence over SOUND_ARPEGGIO_RESET_FRESH!
            if "-DSOUND_ARPEGGIO_RESET_CMD" in flags:
                # Row 2, Row 3 (repeated held!), Row 4 (new note): ALL reset to pre_b5 == 0!
                assert by_row[2][0]["pre_b5"] == 0, f"[{label}] row 2 did not reset: {by_row[2][0]}"
                assert by_row[3][0]["pre_b5"] == 0, f"[{label}] row 3 repeated held did not reset: {by_row[3][0]}"
                assert by_row[4][0]["pre_b5"] == 0, f"[{label}] row 4 new note did not reset: {by_row[4][0]}"
            elif "-DSOUND_ARPEGGIO_RESET_FRESH" in flags:
                # Row 2 (fresh transition from vibrato): starts at pre_b5 == 0
                assert by_row[2][0]["pre_b5"] == 0, f"[{label}] fresh arp did not reset: {by_row[2][0]}"
                # Row 3 (repeated held $E5): preserves phase (5) from end of row 2!
                assert by_row[3][0]["pre_b5"] == 5, f"[{label}] repeated held arp did not preserve phase: {by_row[3][0]}"
                # Row 4 (new note with arp): resets to 0!
                assert by_row[4][0]["pre_b5"] == 0, f"[{label}] new note arp did not reset: {by_row[4][0]}"
            else:
                # Isolated set_period only (no reset policy): Row 2 enters with preserved b5 == 5!
                assert by_row[2][0]["pre_b5"] == 5, f"[{label}] isolated-only row 2 entry wrong: {by_row[2][0]}"

        return {
            "label": label,
            "row1_end_b5": by_row[1][-1]["b5"],
            "row2_entry_b5": by_row[2][0]["pre_b5"],
            "row3_entry_b5": by_row[3][0]["pre_b5"],
            "row4_entry_b5": by_row[4][0]["pre_b5"],
            "row7_counters": [t["pre_b6"] for t in by_row[7]],
            "passed": True,
        }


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
        print(f"PASS cut     {label:20s}: {res}")

    vib_arp_configs = [
        # Common handler matrix (including FRESH+CMD combined!)
        ("common-default", []),
        ("common-vib-delay", ["-DSOUND_ISOLATED_VIBRATO_DELAY"]),
        ("common-vib+iso-sp", ["-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD"]),
        ("common-arp-fresh", ["-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD", "-DSOUND_ARPEGGIO_RESET_FRESH"]),
        ("common-arp-cmd", ["-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD", "-DSOUND_ARPEGGIO_RESET_CMD"]),
        ("common-arp-fresh+cmd", ["-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD", "-DSOUND_ARPEGGIO_RESET_FRESH", "-DSOUND_ARPEGGIO_RESET_CMD"]),
        # Legacy handler matrix (including nonzero delay and FRESH+CMD combined!)
        ("legacy-vib-delay", ["-DSOUND_LEGACY_EFFECT_HANDLER", "-DSOUND_ISOLATED_VIBRATO_DELAY"]),
        ("legacy-vib+iso-sp", ["-DSOUND_LEGACY_EFFECT_HANDLER", "-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD"]),
        ("legacy-arp-fresh", ["-DSOUND_LEGACY_EFFECT_HANDLER", "-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD", "-DSOUND_ARPEGGIO_RESET_FRESH"]),
        ("legacy-arp-cmd", ["-DSOUND_LEGACY_EFFECT_HANDLER", "-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD", "-DSOUND_ARPEGGIO_RESET_CMD"]),
        ("legacy-arp-fresh+cmd", ["-DSOUND_LEGACY_EFFECT_HANDLER", "-DSOUND_ISOLATED_VIBRATO_DELAY", "-DSOUND_ISOLATE_VIBRATO_SET_PERIOD", "-DSOUND_ARPEGGIO_RESET_FRESH", "-DSOUND_ARPEGGIO_RESET_CMD"]),
    ]
    for label, flags in vib_arp_configs:
        res = build_and_run_vibrato_arp_suite(flags, label, args.fceux)
        print(f"PASS vib/arp {label:20s}: {res}")

    print("ALL SYNTHETIC CUT, VIBRATO-DELAY, AND ARPEGGIO-PHASE UNIT TESTS PASSED!")


if __name__ == "__main__":
    main()
