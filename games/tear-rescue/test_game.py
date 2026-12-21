#!/usr/bin/env python3
"""Check the linked level music and gameplay cue transitions in NTSC FCEUX."""

import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SOUND = HERE.parents[1] / "lib/nes/sound"
sys.path.insert(0, str(SOUND / "tools"))
import test_nsf
import verify_sound
import xorobj2


def run(rom, symbols, program):
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "result"
        lua = f"""local s = {{}}
local out = assert(io.open({str(path)!r}, "w"))
local read = memory.readbyte
local write = memory.writebyte
emu.speedmode("maximum")
"""
        lua += "".join(f"s.{k} = {v}\n" for k, v in symbols.items() if k.isidentifier())
        lua += program + "\nout:close()\nemu.exit()\n"
        verify_sound.run_fceux(verify_sound.DEFAULT_FCEUX, str(rom), lua)
        return path.read_text().splitlines()


def check_level(rom, symbols):
    # Substitute the level cue at boot to hear the complete loop without SFX.
    # Capture the writes made by the real game NMI, starting after sound_init.
    ref = json.loads((SOUND / "tests/nsf-playback.json").read_text())["save-your-tears"]
    count = ref["play_calls"]
    lines = run(rom, symbols, f"local count = {count}\n" + r"""
local active, writes = false, {}
memory.registerexec(s.start_song, 1, function() memory.setregister("a", 2) end)
memory.registerexec(s.update_sound, 1, function()
    if read(s.current_song) == 2 then active = true end
end)
memory.registerwrite(0x4000, 0x16, function(a, size, value)
    if active and a ~= 0x4014 then
        writes[#writes+1] = string.format("%04X=%02X", a, value)
    end
end)
local ticks = 0
for i = 1, count + 100 do
    emu.frameadvance()
    if active then
        out:write(table.concat(writes, " "), "\n")
        ticks = ticks + 1
        writes = {}
        if ticks == count then break end
    end
end
""")
    digest = test_nsf.compute_play_writes_sha256([line.split() for line in lines])
    if len(lines) != ref["play_calls"] or digest != ref["play_writes_sha256"]:
        raise RuntimeError(f"Level music differs from SaveYourTears.nsf at {len(lines)} ticks: {digest}")
    print(f"PASS game matches NSF over {len(lines)} ticks")


def check_controls(rom, symbols):
    # Play normally, then inject the win and last-life timeout conditions.
    events = run(rom, symbols, r"""
memory.registerexec(s.start_song, 1, function()
    out:write("cue ", memory.getregister("a"), "\n")
end)
memory.registerexec(s.start_sfx, 1, function()
    out:write("sfx ", memory.getregister("a"), "\n")
end)
for f = 1, 2100 do
    if f == 360 or f == 1040 or f == 1100 then joypad.set(1, {start=true}) end
    if f == 920 then joypad.set(1, {A=true}) end
    if f == 1200 then
        write(s.life_count, 1)
        write(s.time_remaining, 0)
        write(s.time_remaining + 1, 0)
    end
    emu.frameadvance()
    if f >= 1050 and f < 1120 then
        out:write("position ", read(s.tracks + 1), " ", read(s.tracks + 9), "\n")
    end
end
""")
    cues = [e for e in events if e.startswith("cue ")]
    pos = [e for e in events if e.startswith("position ")]
    if cues != ["cue 1", "cue 2", "cue 5", "cue 4", "cue 1"] or "sfx 0" not in events:
        raise RuntimeError(f"Unexpected game events: {events[:6]} / {cues}")
    if len(pos) != 70 or len(set(pos[:50])) != 1 or len(set(pos[50:])) < 2:
        raise RuntimeError("Start did not freeze and resume the level music")
    win = run(rom, symbols, r"""
for f = 1, 950 do
    if f == 360 then joypad.set(1, {start=true}) end
    if f == 900 then write(s.saved_tears_count, 90) end
    emu.frameadvance()
end
out:write(read(s.current_song), "\n")
""")
    if win != ["3"]:
        raise RuntimeError(f"Missing victory fanfare: {win}")
    print("PASS title, start, jump, pause/resume, timeout, game over, return and victory")


if __name__ == "__main__":
    syms = xorobj2.resolve_project(str(HERE))["syms"]
    game = HERE / "TearRescue.nes"
    check_controls(game, syms)
    check_level(game, syms)
