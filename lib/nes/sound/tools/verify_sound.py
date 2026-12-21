#!/usr/bin/env python3
"""Repeatable build, capture, layout, control, mixer-reset, and audio/APU
verification harness for the nine tracked NES music projects."""

from __future__ import annotations

import argparse
import concurrent.futures
import copy
import csv
import gzip
import hashlib
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import wave
from typing import Any, Dict, List, Optional, Tuple

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import projects as proj_reg
import xorobj2

PROJECTS = proj_reg.ROM_PROJECTS
ORIGINAL_NINE = proj_reg.ORIGINAL_NINE
TWO_SONG_PROJECTS = proj_reg.TWO_SONG_PROJECTS
DMC_PROJECTS = proj_reg.DMC_PROJECTS
DMC_MUTE_BUTTON_PROJECTS = proj_reg.DMC_MUTE_BUTTON_PROJECTS


def _resolve_rom_projects(projects_arg: Optional[str]) -> List[str]:
    if not projects_arg:
        return list(PROJECTS)
    chosen = projects_arg.split(",")
    for p in chosen:
        if p not in proj_reg.PROJECT_SPECS:
            raise RuntimeError(f"Unknown project {p!r}")
        if proj_reg.is_nsf_only(p):
            raise RuntimeError(
                f"Project {p!r} is NSF-only (no NES ROM); use test_nsf.py for NSF-only verification"
            )
    return chosen

_FALLBACK_FCEUX = os.path.expanduser(
    "~/dev/gb-nes-local/fceux/build/src/fceux.app/Contents/MacOS/fceux"
)


def resolve_default_fceux() -> str:
    env_p = os.environ.get("FCEUX")
    if env_p:
        return os.path.expanduser(env_p)
    if os.path.isfile(_FALLBACK_FCEUX):
        return _FALLBACK_FCEUX
    which_p = shutil.which("fceux")
    if which_p:
        return which_p
    return _FALLBACK_FCEUX


DEFAULT_FCEUX = resolve_default_fceux()
NTSC_FPS = 60.0988
SAMPLE_RATE = 44100


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def collect_tool_hashes(fceux_path: str) -> Dict[str, dict]:
    tools = {}
    for name in ("xm2nes", "xasm", "xlnk", "packnam", "packchr"):
        p = shutil.which(name)
        if not p or not os.path.isfile(p):
            raise RuntimeError(f"Required tool not found on PATH: {name}")
        tools[name] = {"path": p, "sha256": sha256_file(p)}
    if not os.path.isfile(fceux_path):
        raise RuntimeError(f"Required FCEUX binary not found: {fceux_path}")
    tools["fceux"] = {"path": fceux_path, "sha256": sha256_file(fceux_path)}
    return tools


def fceux_env() -> Dict[str, str]:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["SDL_AUDIODRIVER"] = "dummy"
    return env


def run_fceux(
    fceux_path: str,
    rom_path: str,
    lua_code: str,
    timeout: int = 180,
) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory(prefix="nes_fceux_") as td:
        cfgdir = os.path.join(td, "cfg")
        os.makedirs(cfgdir)
        lua_path = os.path.join(td, "probe.lua")
        with open(lua_path, "w", encoding="utf-8") as f:
            f.write(lua_code)
        cmd = [
            fceux_path,
            "--config-dir", cfgdir,
            "--no-config", "1",
            "--pal", "0",
            "--newppu", "0",
            "--gamegenie", "0",
            "--sound", "1",
            "--soundrate", str(SAMPLE_RATE),
            "--soundq", "2",
            "--loadlua", lua_path,
            rom_path,
        ]
        res = subprocess.run(
            cmd,
            env=fceux_env(),
            capture_output=True,
            text=True,
            timeout=timeout,
        )
        if res.returncode != 0:
            raise RuntimeError(
                f"FCEUX failed (rc={res.returncode}) on {rom_path}:\n"
                f"STDOUT: {res.stdout[-500:]}\nSTDERR: {res.stderr[-500:]}"
            )
        return res


def _known_clean_targets(pdir: str) -> set:
    """Return the exact set of generated build products and per-target flag
    stamps for a project based on its link.s script (never wildcarding hidden
    files or touching tracked song*.inc)."""
    cmds = xorobj2.parse_link_script(os.path.join(pdir, "link.s"))
    targets = set()
    has_packchr = False
    for kind, kv in cmds:
        if kind in ("link", "output") and "file" in kv:
            targets.add(kv["file"])
            if kind == "output" and kv["file"].endswith(".nes"):
                targets.add(kv["file"][:-4] + ".nsf")
        elif kind == "copy" and kv.get("file") == "packchr.chr":
            has_packchr = True
    targets.add("nsf.o")
    removals = set(targets) | {".sound_flags", ".sound_flags.tmp"}
    for t in targets:
        removals.add(f".{t}.flags")
        removals.add(f".{t}.flags.tmp")
    if has_packchr:
        removals.update({"packchr.chr", "packchr.nam", "packnam.dat"})
    return removals


def build_project(
    root: str,
    project: str,
    keep_includes: bool = True,
    clean: bool = False,
    jobs: int = 1,
    extra_make_args: Optional[List[str]] = None,
) -> dict:
    pdir = os.path.join(root, "music", project)
    if not os.path.isdir(pdir):
        raise RuntimeError(f"Missing project directory: {pdir}")
    if clean:
        # Remove only known generated build targets and their exact flag stamps;
        # never touch tracked song*.inc or unrelated hidden files.
        for fn in _known_clean_targets(pdir):
            fp = os.path.join(pdir, fn)
            if os.path.isfile(fp):
                os.remove(fp)

    if not keep_includes:
        # Force regeneration via atomic Makefile recipes without deleting existing includes first.
        incs = ["song.inc"]
        if os.path.exists(os.path.join(pdir, "song2.xm")):
            incs.append("song2.inc")
        regen_cmd = ["make", "-B"] + incs
        if extra_make_args:
            regen_cmd.extend(extra_make_args)
        r_res = subprocess.run(regen_cmd, cwd=pdir, capture_output=True, text=True)
        if r_res.returncode != 0:
            raise RuntimeError(
                f"Include regeneration failed for {project} ({' '.join(regen_cmd)}):\n"
                f"STDOUT:\n{r_res.stdout}\nSTDERR:\n{r_res.stderr}"
            )

    cmd = ["make"]
    if jobs > 1:
        cmd.append(f"-j{jobs}")
    cmd.extend(["-o", "song.inc", "-o", "song2.inc"])
    if extra_make_args:
        cmd.extend(extra_make_args)

    res = subprocess.run(cmd, cwd=pdir, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(
            f"Build failed for {project} ({' '.join(cmd)}):\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )

    info = xorobj2.resolve_project(pdir)
    info["project"] = project
    return info


def export_and_build_reference(
    repo_dir: str,
    ref: str,
    out_dir: str,
    projects: List[str],
    linked_images_csv: Optional[str] = None,
    tools: Optional[dict] = None,
) -> Dict[str, dict]:
    # 1) Validate git revision before touching the filesystem.
    rev_res = subprocess.run(
        ["git", "-C", repo_dir, "rev-parse", "--verify", f"{ref}^{{commit}}"],
        capture_output=True,
        text=True,
    )
    if rev_res.returncode != 0:
        raise RuntimeError(
            f"Invalid git ref {ref!r} in {repo_dir}: {rev_res.stderr.strip()}"
        )
    resolved_ref = rev_res.stdout.strip()

    # 2) Never delete an existing non-empty destination directory.
    out_abs = os.path.abspath(out_dir)
    if os.path.exists(out_abs):
        if not os.path.isdir(out_abs):
            raise RuntimeError(f"Destination exists and is not a directory: {out_abs}")
        if os.listdir(out_abs):
            raise RuntimeError(
                f"Refusing to overwrite non-empty destination directory: {out_abs}"
            )

    parent_dir = os.path.dirname(out_abs)
    os.makedirs(parent_dir, exist_ok=True)
    stage_dir = tempfile.mkdtemp(prefix=".ref_stage_", dir=parent_dir)
    try:
        archive = subprocess.Popen(
            ["git", "-C", repo_dir, "archive", resolved_ref],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        tar = subprocess.Popen(
            ["tar", "-x", "-C", stage_dir],
            stdin=archive.stdout,
            stderr=subprocess.PIPE,
        )
        assert archive.stdout is not None
        archive.stdout.close()
        _, tar_err = tar.communicate()
        _, arc_err = archive.communicate()
        if archive.returncode != 0 or tar.returncode != 0:
            raise RuntimeError(
                f"git archive/tar failed for {ref}: arc={archive.returncode} "
                f"({arc_err.decode(errors='replace').strip()}), "
                f"tar={tar.returncode} ({tar_err.decode(errors='replace').strip()})"
            )

        expected = {}
        if linked_images_csv:
            with open(linked_images_csv, "r", encoding="utf-8") as f:
                expected = {r["project"]: r for r in csv.DictReader(f)}

        results: Dict[str, dict] = {}
        for proj in projects:
            info = build_project(stage_dir, proj, keep_includes=True, clean=False)
            if proj in expected:
                exp_h = expected[proj]["baseline_sha256"]
                exp_sz = int(expected[proj]["rom_bytes"])
                exp_rom = expected[proj]["linked_rom"]
                if (
                    info["rom_name"] != exp_rom
                    or info["rom_size"] != exp_sz
                    or info["rom_sha256"] != exp_h
                ):
                    raise RuntimeError(
                        f"Reference mismatch for {proj}: got {info['rom_name']} "
                        f"{info['rom_size']}B {info['rom_sha256']}, expected "
                        f"{exp_rom} {exp_sz}B {exp_h}"
                    )
            results[proj] = info

        if tools is not None:
            public_projects = {}
            for proj, info in results.items():
                public_projects[proj] = {
                    "project": proj,
                    "rom_name": info["rom_name"],
                    "rom_rel": f"music/{proj}/{info['rom_name']}",
                    "rom_size": info["rom_size"],
                    "rom_sha256": info["rom_sha256"],
                    "prg_origin": info["prg_origin"],
                    "prg_size": info["prg_size"],
                    "stride": info["stride"],
                    "mixer_size": info["mixer_size"],
                    "pads": info["pads"],
                    "vectors": info["vectors"],
                    "dmc": info["dmc"],
                    "ram": info["ram"],
                    "syms": info["syms"],
                }
            with open(os.path.join(stage_dir, "reference-manifest.json"), "w", encoding="utf-8") as f:
                json.dump(
                    {
                        "format": "nesdev-sound-reference-v1",
                        "ref": ref,
                        "resolved_ref": resolved_ref,
                        "tools": tools,
                        "projects": public_projects,
                    },
                    f,
                    indent=2,
                )

        # 3) Publish atomically only after export and all builds succeed.
        #    Direct os.rename replaces only an absent path or empty directory and
        #    atomically fails (ENOTEMPTY/EEXIST/ENOTDIR) if files appeared meanwhile.
        try:
            os.rename(stage_dir, out_abs)
        except OSError as exc:
            raise RuntimeError(
                f"Refusing to overwrite destination that became occupied during export: {out_abs} ({exc})"
            ) from None
        # Update rom_path strings in returned info to final location
        for proj, info in results.items():
            info["rom_rel"] = f"music/{proj}/{info['rom_name']}"
            if "rom_path" in info and info["rom_path"].startswith(stage_dir):
                info["rom_path"] = out_abs + info["rom_path"][len(stage_dir):]
        return results
    except Exception:
        if os.path.exists(stage_dir):
            shutil.rmtree(stage_dir, ignore_errors=True)
        raise


def _channel_for_apu_reg(addr: int) -> str:
    if 0x4000 <= addr <= 0x4003:
        return "pulse1"
    if 0x4004 <= addr <= 0x4007:
        return "pulse2"
    if 0x4008 <= addr <= 0x400B:
        return "triangle"
    if 0x400C <= addr <= 0x400F:
        return "noise"
    if 0x4010 <= addr <= 0x4013:
        return "dmc"
    if addr == 0x4015:
        return "status"
    if addr == 0x4017:
        return "frame_counter"
    return f"${addr:04X}"


def capture_project(
    root: str,
    project: str,
    out_dir: str,
    fceux_path: str,
    with_wav: bool = True,
    max_frames: Optional[int] = None,
) -> dict:
    spec = proj_reg.PROJECT_SPECS.get(project, {})
    if max_frames is None:
        max_frames = int(spec.get("max_frames", 25000))
    pdir = os.path.join(root, "music", project)
    info = xorobj2.resolve_project(pdir)
    syms = info["syms"]

    rom_path = info["rom_path"]
    if not os.path.isfile(rom_path):
        raise RuntimeError(f"Missing ROM artifact: {rom_path}")

    with open(rom_path, "rb") as f:
        rom_bytes = f.read()
    prg_origin = info["prg_origin"]
    prg_size = info["prg_size"]
    prg_bytes = rom_bytes[16 : 16 + prg_size]

    # Historical exports predate the outer header.
    headers = xorobj2.check_song_headers(info, pdir) if "active_song" in syms else None
    cur_addr = syms["current_song"]
    tracks_addr = syms["tracks"]
    off = info["track_offsets"]
    speed_addr = tracks_addr + off["speed"]
    tick_addr = tracks_addr + off["tick"]
    order_addr = tracks_addr + off["order_pos"]
    row_addr = tracks_addr + off["row"]

    nmi_addr = syms["nmi"]
    nmi_rti = info["nmi_rti"]
    set_cb_addr = syms.get("set_play_note_callback")

    is_two_song = project in TWO_SONG_PROJECTS

    traces_dir = os.path.join(out_dir, "traces")
    wav_dir = os.path.join(out_dir, "wav")
    os.makedirs(traces_dir, exist_ok=True)
    if with_wav:
        os.makedirs(wav_dir, exist_ok=True)

    wav_path = os.path.join(wav_dir, f"{project}.wav") if with_wav else None

    with tempfile.TemporaryDirectory(prefix=f"cap_{project}_") as td:
        raw_csv = os.path.join(td, f"{project}.csv")
        meta_json = os.path.join(td, "meta.json")

        lua = f"""
local out = assert(io.open({raw_csv!r}, "w"))
out:write("frame,song,order_pos,row,tick,speed,ordered_writes\\n")

local active = true
local writes = {{}}
local frame_start_cyc = 0

local nmi_depth = 0
local nmi_enter_cyc = nil
local startup_nmi = false
local startup_skips = 0
local max_startup_cycles = 0
local max_nmi_cycles = 0
local max_nmi_frame = 0
local nmi_count = 0
local missed_nmi_count = 0
local cur_frame = 0

-- The linker reserves $01C0..$01FF for the hardware stack. Ignore
-- the startup RAM clear and observe actual stack writes during playback.
local stack_low = 0x200
memory.registerwrite(0x1C0, 0x40, function(addr)
  if nmi_count > 0 and addr < stack_low then stack_low = addr end
end)

local star_cb_calls = 0
local star_spawn_calls = 0

local function on_apu_write(addr, size, val)
  if not active then return end
  if addr == 0x4014 or addr == 0x4016 then return end
  local cyc = (debugger.getcyclescount() - frame_start_cyc) % 65536
  writes[#writes + 1] = string.format("%04X=%02X@%d", addr, val, cyc)
end
memory.registerwrite(0x4000, 0x18, on_apu_write)

memory.registerexec({nmi_addr}, 1, function()
  if not active then return end
  nmi_count = nmi_count + 1
  -- The private in_nmi byte is absent from release objects. Pair entries
  -- with their RTIs instead, including nested interrupts during screen setup.
  nmi_depth = nmi_depth + 1
  if nmi_depth > 1 then
    if memory.readbyte({cur_addr}) == 0 then
      startup_skips = startup_skips + 1
    else
      missed_nmi_count = missed_nmi_count + 1
    end
    return
  end
  startup_nmi = memory.readbyte({cur_addr}) == 0
  nmi_enter_cyc = debugger.getcyclescount()
end)

memory.registerexec({nmi_rti}, 1, function()
  if not active or not nmi_enter_cyc then return end
  nmi_depth = nmi_depth - 1
  if nmi_depth > 0 then return end
  local dt = debugger.getcyclescount() - nmi_enter_cyc
  if startup_nmi then
    max_startup_cycles = math.max(max_startup_cycles, dt)
  elseif dt > max_nmi_cycles then
    max_nmi_cycles = dt
    max_nmi_frame = cur_frame
  end
  nmi_enter_cyc = nil
end)
"""
        if project == "live-and-learn" and set_cb_addr is not None:
            lua += f"""
local cb_hooked = false
memory.registerexec({set_cb_addr}, 1, function()
  if cb_hooked then return end
  local cb = memory.getregister("a") + memory.getregister("y") * 256
  if cb >= 0x8000 then
    cb_hooked = true
    memory.registerexec(cb, 1, function()
      if active then
        star_cb_calls = star_cb_calls + 1
        if memory.getregister("x") == 0 then
          star_spawn_calls = star_spawn_calls + 1
        end
      end
    end)
  end
end)
"""
        if with_wav:
            lua += f"sound.recordwav({wav_path!r})\n"

        lua += f"""
emu.speedmode("maximum")

local is_two_song = {'true' if is_two_song else 'false'}
local started_song1 = false
-- order_pos points just past the selected order. Some demos skip
-- the intro on subsequent passes.
local loop_pos = {int(spec.get("loop_order", 0)) + 1}
local saw_high_order = false
local saw_song2 = false
local switch_1_to_2 = 0
local wrap_or_return = 0
local stop_frame = nil
local last_frame = 0

for frame = 1, {max_frames} do
  cur_frame = frame
  writes = {{}}
  frame_start_cyc = debugger.getcyclescount()
  emu.frameadvance()
  local song = memory.readbyte({cur_addr})
  local order_pos = memory.readbyte({order_addr})
  local row = memory.readbyte({row_addr})
  local tick = memory.readbyte({tick_addr})
  local speed = memory.readbyte({speed_addr})

  out:write(string.format("%d,%d,%d,%d,%d,%d,%s\\n",
    frame, song, order_pos, row, tick, speed, table.concat(writes, " ")))
  last_frame = frame

  if not started_song1 then
    if song == 1 and order_pos >= 1 and order_pos < 250 then
      started_song1 = true
    end
  else
    if is_two_song then
      if not saw_song2 then
        if song == 2 then
          saw_song2 = true
          switch_1_to_2 = frame
        end
      elseif stop_frame == nil then
        if song == 1 then
          wrap_or_return = frame
          stop_frame = frame + 120
        end
      end
    else
      if not saw_high_order then
        if order_pos > loop_pos and order_pos < 250 then
          saw_high_order = true
        end
      elseif stop_frame == nil then
        if order_pos == loop_pos then
          wrap_or_return = frame
          stop_frame = frame + 120
        end
      end
    end
  end

  if stop_frame ~= nil and frame >= stop_frame then
    break
  end
end

active = false
{'sound.stopwav()' if with_wav else ''}
out:close()

local mf = assert(io.open({meta_json!r}, "w"))
mf:write(string.format(
  '{{"frames":%d,"started_song1":%s,"saw_song2":%s,"switch_1_to_2":%d,"wrap_or_return":%d,"completed":%s,"max_nmi_cycles":%d,"max_nmi_frame":%d,"nmi_count":%d,"missed_nmi_count":%d,"stack_peak_bytes":%d,"startup_skips":%d,"max_startup_cycles":%d,"star_cb_calls":%d,"star_spawn_calls":%d}}\\n',
  last_frame,
  started_song1 and "true" or "false",
  saw_song2 and "true" or "false",
  switch_1_to_2,
  wrap_or_return,
  (stop_frame ~= nil and last_frame >= stop_frame) and "true" or "false",
  max_nmi_cycles,
  max_nmi_frame,
  nmi_count,
  missed_nmi_count,
  0x200 - stack_low,
  startup_skips,
  max_startup_cycles,
  star_cb_calls,
  star_spawn_calls
))
mf:close()
emu.exit()
"""
        run_fceux(fceux_path, rom_path, lua, timeout=180)

        with open(meta_json, "r", encoding="utf-8") as f:
            meta = json.load(f)

        if not meta["completed"]:
            raise RuntimeError(
                f"Capture did not complete full pass/loop/switches for {project} "
                f"within {max_frames} frames: {meta}"
            )
        if not 0 < meta["stack_peak_bytes"] < 64:
            raise RuntimeError(f"Stack probe outside the reserved range in {project}: {meta['stack_peak_bytes']}")
        if meta["missed_nmi_count"] != 0:
            raise RuntimeError(
                f"Missed {meta['missed_nmi_count']} NMI(s) in {project}!"
            )

        # Parse trace, compute digests, song passes, and DMC trigger events + sample bytes.
        h_ordered_apu = hashlib.sha256()
        h_timed_writes = hashlib.sha256()
        h_state = hashlib.sha256()

        dmc_regs = {0x4010: 0, 0x4011: 0, 0x4012: 0, 0x4013: 0}
        dmc_events: List[dict] = []
        first_music_frame = None
        total_apu_writes = 0
        frame_count = 0

        gz_path = os.path.join(traces_dir, f"{project}.csv.gz")
        with open(raw_csv, "rb") as src, gzip.open(gz_path, "wb", compresslevel=6) as dst:
            shutil.copyfileobj(src, dst)

        with open(raw_csv, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                frame_count += 1
                fr = int(row["frame"])
                song = int(row["song"])
                ord_pos = int(row["order_pos"])
                rnum = int(row["row"])
                tick = int(row["tick"])
                spd = int(row["speed"])
                ws_str = row["ordered_writes"]
                ws = ws_str.split() if ws_str else []

                if first_music_frame is None and song == 1 and 1 <= ord_pos < 250:
                    first_music_frame = fr

                h_state.update(f"{fr},{song},{ord_pos},{rnum},{tick},{spd}\n".encode())
                h_timed_writes.update(f"{fr}:{ws_str}\n".encode())
                h_ordered_apu.update(bytes([len(ws)]))
                total_apu_writes += len(ws)

                for w in ws:
                    addr_s, rest = w.split("=")
                    val_s, cyc_s = rest.split("@")
                    addr = int(addr_s, 16)
                    val = int(val_s, 16)
                    h_ordered_apu.update(bytes([addr - 0x4000, val]))
                    if addr in dmc_regs:
                        dmc_regs[addr] = val
                    elif addr == 0x4015 and val == 0x1F:
                        sample_cpu = 0xC000 + dmc_regs[0x4012] * 64
                        sample_len = dmc_regs[0x4013] * 16 + 1
                        # Read actual PRG bytes addressed by APU DMC DMA (wraps $FFFF->$8000).
                        ref_bytes = bytearray()
                        cur = sample_cpu
                        for _ in range(sample_len):
                            if prg_size == 0x4000:
                                b = prg_bytes[(cur - 0xC000) & 0x3FFF]
                            else:
                                b = prg_bytes[(cur - 0x8000) & 0x7FFF]
                            ref_bytes.append(b)
                            cur = 0x8000 if cur == 0xFFFF else cur + 1
                        dmc_events.append({
                            "frame": fr,
                            "song_after": song,
                            "rate": dmc_regs[0x4010],
                            "dac": dmc_regs[0x4011],
                            "addr_reg": dmc_regs[0x4012],
                            "len_reg": dmc_regs[0x4013],
                            "cpu_addr": sample_cpu,
                            "byte_len": sample_len,
                            "bytes_sha256": hashlib.sha256(ref_bytes).hexdigest(),
                        })

        if frame_count == 0 or first_music_frame is None:
            raise RuntimeError(f"Empty or unstarted trace for {project}")

        # Build song pass ranges (matching Evidence-guide.md: outgoing update on switch frame belongs to outgoing song).
        passes: List[dict] = []
        if is_two_song:
            sw1 = meta["switch_1_to_2"]
            sw2 = meta["wrap_or_return"]
            if sw1 <= first_music_frame or sw2 <= sw1:
                raise RuntimeError(f"Invalid song switches in {project}: {sw1}, {sw2}")
            passes.append({
                "song_id": 1,
                "first_frame": first_music_frame,
                "last_frame": sw1,
                "frames": sw1 - first_music_frame + 1,
                "dmc_starts": sum(1 for e in dmc_events if first_music_frame <= e["frame"] <= sw1),
            })
            passes.append({
                "song_id": 2,
                "first_frame": sw1 + 1,
                "last_frame": sw2,
                "frames": sw2 - sw1,
                "dmc_starts": sum(1 for e in dmc_events if (sw1 + 1) <= e["frame"] <= sw2),
            })
        else:
            wrap = meta["wrap_or_return"]
            if wrap <= first_music_frame:
                raise RuntimeError(f"Invalid wrap frame in {project}: {wrap}")
            passes.append({
                "song_id": 1,
                "first_frame": first_music_frame,
                "last_frame": wrap - 1,
                "frames": (wrap - 1) - first_music_frame + 1,
                "dmc_starts": sum(1 for e in dmc_events if first_music_frame <= e["frame"] <= (wrap - 1)),
            })

        pcm_sha256 = None
        pcm_samples = 0
        pcm_rms_dbfs = None
        if with_wav:
            if not wav_path or not os.path.isfile(wav_path):
                raise RuntimeError(f"Missing WAV output for {project}")
            with wave.open(wav_path, "rb") as wf:
                if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != SAMPLE_RATE:
                    raise RuntimeError(
                        f"Unexpected WAV format for {project}: "
                        f"ch={wf.getnchannels()} sw={wf.getsampwidth()} sr={wf.getframerate()}"
                    )
                pcm_samples = wf.getnframes()
                pcm = wf.readframes(pcm_samples)
            if pcm_samples == 0:
                raise RuntimeError(f"Empty WAV file for {project}")
            pcm_sha256 = hashlib.sha256(pcm).hexdigest()
            # Compute RMS to guard against silent captures.
            s_vals = struct.unpack(f"<{pcm_samples}h", pcm)
            sq_sum = sum(v * v for v in s_vals)
            rms = math.sqrt(sq_sum / pcm_samples) / 32768.0
            if rms < 1e-4:
                raise RuntimeError(f"Captured audio for {project} is silent (rms={rms})")
            pcm_rms_dbfs = round(20.0 * math.log10(rms), 3)

        # DMC event digest (includes every trigger's frame, regs, and referenced ROM sample bytes)
        dmc_digest = hashlib.sha256(
            json.dumps(dmc_events, sort_keys=True).encode()
        ).hexdigest()

        return {
            "project": project,
            "rom_name": info["rom_name"],
            "rom_size": info["rom_size"],
            "rom_sha256": info["rom_sha256"],
            "frames": frame_count,
            "samples": pcm_samples,
            "pcm_s16le_sha256": pcm_sha256,
            "pcm_rms_dbfs": pcm_rms_dbfs,
            "ordered_apu_sha256": h_ordered_apu.hexdigest(),
            "timed_writes_sha256": h_timed_writes.hexdigest(),
            "state_sha256": h_state.hexdigest(),
            "dmc_events_sha256": dmc_digest,
            "dmc_total_starts": len(dmc_events),
            "dmc_events": dmc_events,
            "total_apu_writes": total_apu_writes,
            "passes": passes,
            "switch_1_to_2": meta["switch_1_to_2"],
            "wrap_or_return": meta["wrap_or_return"],
            "max_nmi_cycles": meta["max_nmi_cycles"],
            "max_nmi_frame": meta["max_nmi_frame"],
            "nmi_count": meta["nmi_count"],
            "missed_nmi_count": meta["missed_nmi_count"],
            "stack_peak_bytes": meta["stack_peak_bytes"],
            "startup_skips": meta["startup_skips"],
            "max_startup_cycles": meta["max_startup_cycles"],
            "star_cb_calls": meta["star_cb_calls"],
            "star_spawn_calls": meta["star_spawn_calls"],
            "layout": {
                "prg_origin": info["prg_origin"],
                "prg_size": info["prg_size"],
                "song_headers": headers,
                "stride": info["stride"],
                "mixer_size": info["mixer_size"],
                "pads": info["pads"],
                "vectors": info["vectors"],
                "dmc": info["dmc"],
                "ram": info["ram"],
                "first_free_gap": info["pads"][0]["gap_bytes"] if info["pads"] else None,
            },
            "trace_rel": f"traces/{project}.csv.gz",
            "wav_rel": f"wav/{project}.wav" if with_wav else None,
        }


def write_paired_wav_excerpt(
    ref_wav_path: str,
    cand_wav_path: str,
    out_wav_path: str,
    start_frame: int,
    ref_total_frames: int,
    cand_total_frames: int,
    duration_sec: float = 8.0,
    gap_sec: float = 0.5,
    fade_ms: float = 5.0,
) -> dict:
    """Create an aligned before/after mono PCM WAV excerpt (8s ref + 0.5s gap + 8s cand)
    with 5 ms fades on cut edges, matching Evidence-guide.md."""
    def extract_slice(wav_path: str, total_frames: int) -> List[int]:
        with wave.open(wav_path, "rb") as wf:
            n = wf.getnframes()
            raw = wf.readframes(n)
        samples = list(struct.unpack(f"<{n}h", raw))
        frac = max(0.0, (start_frame - 1) / float(total_frames))
        start_s = int(round(frac * n))
        count = int(round(duration_sec * SAMPLE_RATE))
        chunk = samples[start_s : start_s + count]
        if len(chunk) < count:
            chunk.extend([0] * (count - len(chunk)))
        fade_n = min(int(round(fade_ms * SAMPLE_RATE / 1000.0)), len(chunk) // 2)
        for i in range(fade_n):
            g = i / float(fade_n)
            chunk[i] = int(round(chunk[i] * g))
            chunk[-(i + 1)] = int(round(chunk[-(i + 1)] * g))
        return chunk

    ref_chunk = extract_slice(ref_wav_path, ref_total_frames)
    cand_chunk = extract_slice(cand_wav_path, cand_total_frames)
    gap = [0] * int(round(gap_sec * SAMPLE_RATE))
    combined = ref_chunk + gap + cand_chunk

    os.makedirs(os.path.dirname(out_wav_path), exist_ok=True)
    with wave.open(out_wav_path, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(struct.pack(f"<{len(combined)}h", *combined))

    return {
        "path": out_wav_path,
        "start_frame": start_frame,
        "duration_sec": duration_sec,
        "sha256": sha256_file(out_wav_path),
    }


def _strip_cycles(ordered_writes_str: str) -> List[Tuple[int, int]]:
    if not ordered_writes_str:
        return []
    out = []
    for tok in ordered_writes_str.split():
        a_s, rest = tok.split("=")
        v_s, _ = rest.split("@")
        out.append((int(a_s, 16), int(v_s, 16)))
    return out


def _with_cycles(ordered_writes_str: str) -> List[Tuple[int, int, int]]:
    if not ordered_writes_str:
        return []
    out = []
    for tok in ordered_writes_str.split():
        a_s, rest = tok.split("=")
        v_s, c_s = rest.split("@")
        out.append((int(a_s, 16), int(v_s, 16), int(c_s)))
    return out


def _song_for_frame(passes: List[dict], frame: int) -> int:
    for p in passes:
        if p["first_frame"] <= frame <= p["last_frame"]:
            return p["song_id"]
    if passes and frame < passes[0]["first_frame"]:
        return 0
    return passes[-1]["song_id"] if passes else 0


def validate_capture_entry(
    capture_dir: str,
    entry: dict,
    role: str,
    require_wav: bool = False,
) -> Tuple[List[dict], Optional[Tuple[str, int]]]:
    """Independently verify trace rows, digests, song pass boundaries, tail length,
    and WAV PCM contents against the capture directory on disk."""
    proj = entry.get("project")
    if proj not in PROJECTS:
        raise RuntimeError(f"{role}: unknown project {proj!r}")

    trace_rel = entry.get("trace_rel")
    if not trace_rel:
        raise RuntimeError(f"{role} ({proj}): missing trace_rel in summary")
    trace_p = os.path.join(capture_dir, trace_rel)
    if not os.path.isfile(trace_p):
        raise RuntimeError(f"{role} ({proj}): missing trace file {trace_p}")

    with gzip.open(trace_p, "rt", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    claimed_frames = entry.get("frames")
    if len(rows) != claimed_frames or len(rows) == 0:
        raise RuntimeError(
            f"{role} ({proj}): trace frame count mismatch ({len(rows)} != {claimed_frames})"
        )

    h_ordered_apu = hashlib.sha256()
    h_timed_writes = hashlib.sha256()
    h_state = hashlib.sha256()
    first_music_frame: Optional[int] = None
    dmc_frames: List[int] = []
    song_by_frame: List[int] = []

    for idx, row in enumerate(rows, 1):
        fr = int(row["frame"])
        if fr != idx:
            raise RuntimeError(
                f"{role} ({proj}): non-contiguous trace frame {fr} at row {idx}"
            )
        song = int(row["song"])
        ord_pos = int(row["order_pos"])
        rnum = int(row["row"])
        tick = int(row["tick"])
        spd = int(row["speed"])
        ws_str = row["ordered_writes"]
        ws = ws_str.split() if ws_str else []

        song_by_frame.append(song)
        if first_music_frame is None and song == 1 and 1 <= ord_pos < 250:
            first_music_frame = fr

        h_state.update(f"{fr},{song},{ord_pos},{rnum},{tick},{spd}\n".encode())
        h_timed_writes.update(f"{fr}:{ws_str}\n".encode())
        h_ordered_apu.update(bytes([len(ws)]))
        for w in ws:
            addr_s, rest = w.split("=")
            val_s, _ = rest.split("@")
            addr = int(addr_s, 16)
            val = int(val_s, 16)
            h_ordered_apu.update(bytes([addr - 0x4000, val]))
            if addr == 0x4015 and val == 0x1F:
                dmc_frames.append(fr)

    if first_music_frame is None:
        raise RuntimeError(f"{role} ({proj}): trace never entered song 1")

    if h_ordered_apu.hexdigest() != entry.get("ordered_apu_sha256"):
        raise RuntimeError(
            f"{role} ({proj}): ordered_apu_sha256 mismatch between summary and trace"
        )
    if h_timed_writes.hexdigest() != entry.get("timed_writes_sha256"):
        raise RuntimeError(
            f"{role} ({proj}): timed_writes_sha256 mismatch between summary and trace"
        )
    if h_state.hexdigest() != entry.get("state_sha256"):
        raise RuntimeError(
            f"{role} ({proj}): state_sha256 mismatch between summary and trace"
        )
    dmc_events = entry.get("dmc_events")
    if not isinstance(dmc_events, list) or len(dmc_events) != len(dmc_frames):
        raise RuntimeError(
            f"{role} ({proj}): dmc_events count ({len(dmc_events) if isinstance(dmc_events, list) else 'invalid'}) "
            f"does not match trace 4015=1F writes ({len(dmc_frames)})"
        )
    if [e["frame"] for e in dmc_events] != dmc_frames:
        raise RuntimeError(
            f"{role} ({proj}): dmc_events frames do not match trace 4015=1F writes"
        )

    # Validate expected song IDs, pass boundaries, DMC counts, and >= 120-frame tail.
    expected_song_ids = [1, 2] if proj in TWO_SONG_PROJECTS else [1]
    passes = entry.get("passes")
    if not isinstance(passes, list) or [p.get("song_id") for p in passes] != expected_song_ids:
        raise RuntimeError(
            f"{role} ({proj}): invalid or incomplete song passes manifest: "
            f"got {[p.get('song_id') for p in passes] if isinstance(passes, list) else passes}, "
            f"expected {expected_song_ids}"
        )

    if passes[0]["first_frame"] != first_music_frame:
        raise RuntimeError(
            f"{role} ({proj}): pass 1 first_frame ({passes[0]['first_frame']}) "
            f"!= trace first music frame ({first_music_frame})"
        )

    for p in passes:
        pf, pl = p["first_frame"], p["last_frame"]
        if pf < 1 or pl < pf or pl > len(rows):
            raise RuntimeError(f"{role} ({proj}): out-of-bounds pass range {p}")
        if p["frames"] != pl - pf + 1:
            raise RuntimeError(f"{role} ({proj}): pass frame count mismatch {p}")
        actual_dmc = sum(1 for fr in dmc_frames if pf <= fr <= pl)
        if p["dmc_starts"] != actual_dmc:
            raise RuntimeError(
                f"{role} ({proj}): pass {p['song_id']} dmc_starts ({p['dmc_starts']}) != trace ({actual_dmc})"
            )

    wrap_or_ret = entry.get("wrap_or_return", 0)
    if proj in TWO_SONG_PROJECTS:
        sw1 = entry.get("switch_1_to_2", 0)
        if passes[0]["last_frame"] != sw1 or passes[1]["first_frame"] != sw1 + 1 or passes[1]["last_frame"] != wrap_or_ret:
            raise RuntimeError(
                f"{role} ({proj}): two-song pass boundaries inconsistent with switches "
                f"(sw1={sw1}, ret={wrap_or_ret}, passes={passes})"
            )
        if song_by_frame[sw1 - 1] != 2 or song_by_frame[wrap_or_ret - 1] != 1:
            raise RuntimeError(
                f"{role} ({proj}): trace song transitions do not match sw1={sw1}, ret={wrap_or_ret}"
            )
        if len(rows) - wrap_or_ret < 120:
            raise RuntimeError(
                f"{role} ({proj}): insufficient post-return tail ({len(rows) - wrap_or_ret} < 120)"
            )
    else:
        if passes[0]["last_frame"] != wrap_or_ret - 1:
            raise RuntimeError(
                f"{role} ({proj}): single-song pass end ({passes[0]['last_frame']}) != wrap-1 ({wrap_or_ret - 1})"
            )
        if len(rows) - wrap_or_ret < 120:
            raise RuntimeError(
                f"{role} ({proj}): insufficient post-wrap tail ({len(rows) - wrap_or_ret} < 120)"
            )

    # Validate WAV artifact and recompute PCM SHA-256 and sample count directly.
    wav_rel = entry.get("wav_rel")
    wav_verified: Optional[Tuple[str, int]] = None
    if require_wav and not wav_rel:
        raise RuntimeError(f"{role} ({proj}): WAV artifact is required but wav_rel is missing")
    if wav_rel:
        wav_p = os.path.join(capture_dir, wav_rel)
        if not os.path.isfile(wav_p):
            raise RuntimeError(f"{role} ({proj}): missing WAV artifact {wav_p}")
        with wave.open(wav_p, "rb") as wf:
            if wf.getnchannels() != 1 or wf.getsampwidth() != 2 or wf.getframerate() != SAMPLE_RATE:
                raise RuntimeError(
                    f"{role} ({proj}): unexpected WAV format "
                    f"(ch={wf.getnchannels()} sw={wf.getsampwidth()} sr={wf.getframerate()})"
                )
            nframes = wf.getnframes()
            if nframes <= 0:
                raise RuntimeError(f"{role} ({proj}): empty WAV file {wav_p}")
            pcm_bytes = wf.readframes(nframes)
        pcm_sha = hashlib.sha256(pcm_bytes).hexdigest()
        if nframes != entry.get("samples"):
            raise RuntimeError(
                f"{role} ({proj}): WAV sample count ({nframes}) != summary ({entry.get('samples')})"
            )
        if pcm_sha != entry.get("pcm_s16le_sha256"):
            raise RuntimeError(
                f"{role} ({proj}): WAV PCM SHA-256 ({pcm_sha}) != summary ({entry.get('pcm_s16le_sha256')})"
            )
        wav_verified = (pcm_sha, nframes)

    return rows, wav_verified


def compare_project_captures(
    ref_dir: str,
    cand_dir: str,
    ref_entry: dict,
    cand_entry: dict,
    wav_out_dir: Optional[str] = None,
    require_wav: bool = False,
) -> dict:
    proj = ref_entry["project"]
    ref_rows, ref_wav_v = validate_capture_entry(ref_dir, ref_entry, "reference", require_wav=require_wav)
    cand_rows, cand_wav_v = validate_capture_entry(cand_dir, cand_entry, "candidate", require_wav=require_wav)

    first_state_diff = None
    state_diff_frames = 0
    first_reg_diff = None
    reg_diff_frames = 0
    reg_diff_frames_by_song: Dict[int, int] = {}
    cycle_only_diff_frames = 0
    first_cycle_diff = None
    last_reg_diff_frame = None

    max_n = max(len(ref_rows), len(cand_rows))
    for i in range(max_n):
        fr = i + 1
        r = ref_rows[i] if i < len(ref_rows) else None
        c = cand_rows[i] if i < len(cand_rows) else None
        if r is None or c is None:
            state_diff_frames += 1
            reg_diff_frames += 1
            if first_state_diff is None:
                first_state_diff = {
                    "frame": fr,
                    "reason": "length_mismatch",
                    "ref_frames": len(ref_rows),
                    "cand_frames": len(cand_rows),
                }
            if first_reg_diff is None:
                first_reg_diff = {
                    "frame": fr,
                    "reason": "length_mismatch",
                    "ref_frames": len(ref_rows),
                    "cand_frames": len(cand_rows),
                }
            last_reg_diff_frame = fr
            continue

        r_st = (r["song"], r["order_pos"], r["row"], r["tick"], r["speed"])
        c_st = (c["song"], c["order_pos"], c["row"], c["tick"], c["speed"])
        if r_st != c_st:
            state_diff_frames += 1
            if first_state_diff is None:
                first_state_diff = {
                    "frame": fr,
                    "song": _song_for_frame(ref_entry["passes"], fr),
                    "ref": {
                        "song": int(r["song"]),
                        "order_pos": int(r["order_pos"]),
                        "row": int(r["row"]),
                        "tick": int(r["tick"]),
                        "speed": int(r["speed"]),
                    },
                    "cand": {
                        "song": int(c["song"]),
                        "order_pos": int(c["order_pos"]),
                        "row": int(c["row"]),
                        "tick": int(c["tick"]),
                        "speed": int(c["speed"]),
                    },
                }

        r_ops = _strip_cycles(r["ordered_writes"])
        c_ops = _strip_cycles(c["ordered_writes"])
        if r_ops != c_ops:
            reg_diff_frames += 1
            last_reg_diff_frame = fr
            sid = _song_for_frame(ref_entry["passes"], fr)
            reg_diff_frames_by_song[sid] = reg_diff_frames_by_song.get(sid, 0) + 1
            if first_reg_diff is None:
                # Find earliest differing write entry
                w_idx = 0
                while w_idx < len(r_ops) and w_idx < len(c_ops) and r_ops[w_idx] == c_ops[w_idx]:
                    w_idx += 1
                r_w = r_ops[w_idx] if w_idx < len(r_ops) else None
                c_w = c_ops[w_idx] if w_idx < len(c_ops) else None
                reg_addr = r_w[0] if r_w else (c_w[0] if c_w else 0)
                first_reg_diff = {
                    "frame": fr,
                    "song": sid,
                    "order_pos": int(r["order_pos"]),
                    "row": int(r["row"]),
                    "tick": int(r["tick"]),
                    "speed": int(r["speed"]),
                    "write_index": w_idx,
                    "register": f"${reg_addr:04X}",
                    "channel": _channel_for_apu_reg(reg_addr),
                    "ref_write": f"${r_w[0]:04X}=${r_w[1]:02X}" if r_w else None,
                    "cand_write": f"${c_w[0]:04X}=${c_w[1]:02X}" if c_w else None,
                    "ref_count": len(r_ops),
                    "cand_count": len(c_ops),
                }
        else:
            if r["ordered_writes"] != c["ordered_writes"]:
                cycle_only_diff_frames += 1
                if first_cycle_diff is None:
                    first_cycle_diff = {
                        "frame": fr,
                        "song": _song_for_frame(ref_entry["passes"], fr),
                        "ref": r["ordered_writes"],
                        "cand": c["ordered_writes"],
                    }

    # Compare DMC events separately
    ref_dmc = ref_entry["dmc_events"]
    cand_dmc = cand_entry["dmc_events"]
    first_dmc_diff = None
    if ref_dmc != cand_dmc:
        for idx in range(max(len(ref_dmc), len(cand_dmc))):
            re_ = ref_dmc[idx] if idx < len(ref_dmc) else None
            ce_ = cand_dmc[idx] if idx < len(cand_dmc) else None
            if re_ != ce_:
                first_dmc_diff = {"index": idx, "ref": re_, "cand": ce_}
                break

    # Compare layout / DMC placement / vectors
    ref_lay = ref_entry["layout"]
    cand_lay = cand_entry["layout"]
    dmc_placement_same = (ref_lay["dmc"] == cand_lay["dmc"])

    # PCM comparison (using freshly verified on-disk WAV hashes) + optional paired WAV excerpt
    pcm_exact = (
        ref_wav_v is not None
        and cand_wav_v is not None
        and ref_wav_v == cand_wav_v
    )
    excerpt_info = None
    if wav_out_dir and not pcm_exact and ref_entry.get("wav_rel") and cand_entry.get("wav_rel"):
        ref_w = os.path.join(ref_dir, ref_entry["wav_rel"])
        cand_w = os.path.join(cand_dir, cand_entry["wav_rel"])
        if os.path.isfile(ref_w) and os.path.isfile(cand_w):
            anchor = 1
            if first_reg_diff:
                anchor = max(1, first_reg_diff["frame"] - 60)
            elif first_cycle_diff:
                anchor = max(1, first_cycle_diff["frame"] - 60)
            excerpt_path = os.path.join(wav_out_dir, f"{proj}-diff.wav")
            excerpt_info = write_paired_wav_excerpt(
                ref_w, cand_w, excerpt_path, anchor,
                ref_entry["frames"], cand_entry["frames"]
            )

    return {
        "project": proj,
        "rom_exact": ref_entry["rom_sha256"] == cand_entry["rom_sha256"],
        "ref_rom_sha256": ref_entry["rom_sha256"],
        "cand_rom_sha256": cand_entry["rom_sha256"],
        "frames_match": ref_entry["frames"] == cand_entry["frames"],
        "ref_frames": ref_entry["frames"],
        "cand_frames": cand_entry["frames"],
        "passes_match": ref_entry["passes"] == cand_entry["passes"],
        "ref_passes": ref_entry["passes"],
        "cand_passes": cand_entry["passes"],
        "state_exact": state_diff_frames == 0,
        "state_diff_frames": state_diff_frames,
        "first_state_diff": first_state_diff,
        "ordered_apu_exact": (
            reg_diff_frames == 0
            and ref_entry["ordered_apu_sha256"] == cand_entry["ordered_apu_sha256"]
        ),
        "reg_diff_frames": reg_diff_frames,
        "reg_diff_frames_by_song": reg_diff_frames_by_song,
        "first_reg_diff": first_reg_diff,
        "last_reg_diff_frame": last_reg_diff_frame,
        "cycle_exact": cycle_only_diff_frames == 0 and reg_diff_frames == 0,
        "cycle_only_diff_frames": cycle_only_diff_frames,
        "first_cycle_diff": first_cycle_diff,
        "dmc_exact": first_dmc_diff is None,
        "ref_dmc_starts": len(ref_dmc),
        "cand_dmc_starts": len(cand_dmc),
        "first_dmc_diff": first_dmc_diff,
        "dmc_placement_same": dmc_placement_same,
        "pcm_exact": pcm_exact,
        "ref_pcm_sha256": ref_entry["pcm_s16le_sha256"],
        "cand_pcm_sha256": cand_entry["pcm_s16le_sha256"],
        "ref_ordered_apu_sha256": ref_entry["ordered_apu_sha256"],
        "cand_ordered_apu_sha256": cand_entry["ordered_apu_sha256"],
        "ref_first_gap": ref_lay["first_free_gap"],
        "cand_first_gap": cand_lay["first_free_gap"],
        "ref_max_nmi_cycles": ref_entry["max_nmi_cycles"],
        "cand_max_nmi_cycles": cand_entry["max_nmi_cycles"],
        "cand_missed_nmis": cand_entry["missed_nmi_count"],
        "excerpt": excerpt_info,
    }


def expected_mixer_snapshot(stride: int) -> List[int]:
    """Calculate expected post-mixer_reset snapshot after filling mixer with $A5."""
    total = 8 * stride + 17
    buf = [0xA5] * total
    # 4 tonal channels: offsets 0..3 = 0 (period_index, period.lo, period.hi, effect.kind)
    # pulse 0 and pulse 1: square.period_save at offset 11 = $80
    for ch in range(4):
        base = ch * stride
        buf[base + 0] = 0x00
        buf[base + 1] = 0x00
        buf[base + 2] = 0x00
        buf[base + 3] = 0x00
        if ch in (0, 1):
            buf[base + 11] = 0x80
    # 4 envelopes starting at 4 * stride:
    # phase (offset 0) = 0, vol (offset 4) = 0, master (offset 8) = $F0
    for ch in range(4):
        base = (4 + ch) * stride
        buf[base + 0] = 0x00
        buf[base + 4] = 0x00
        buf[base + 8] = 0xF0
    # master_vol (last byte of mixer) = $F0
    buf[total - 1] = 0xF0
    return buf


def run_mixer_reset_test(
    root: str,
    projects: List[str],
    fceux_path: str,
    mixer_memory_csv: Optional[str] = None,
    expect_fail: bool = False,
) -> dict:
    csv_expected: Dict[str, List[int]] = {}
    if mixer_memory_csv:
        with open(mixer_memory_csv, "r", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["state"] == "proposed":
                    csv_expected[r["project"]] = [
                        int(b, 16) for b in r["mixer_hex"].split()
                    ]

    results = {}
    all_passed = True
    for proj in projects:
        pdir = os.path.join(root, "music", proj)
        info = xorobj2.resolve_project(pdir)
        mixer_addr = info["syms"]["mixer"]
        mixer_size = info["mixer_size"]
        stride = info["stride"]
        reset_addr = info["syms"]["mixer_reset"]
        rts_addr = info["mixer_reset_rts"]

        exp_bytes = expected_mixer_snapshot(stride)
        if proj in csv_expected:
            assert exp_bytes == csv_expected[proj], (
                f"Internal mismatch with mixer-memory.csv for {proj}"
            )

        with tempfile.TemporaryDirectory(prefix=f"mreset_{proj}_") as td:
            out_json = os.path.join(td, "mreset.json")
            lua = f"""
local done = false
local entry_pre, entry_post, ret_pre, ret_post = 0, 0, 0, 0
local entry_bytes, seeded_bytes, ret_bytes = {{}}, {{}}, {{}}
local mixer_addr = {mixer_addr}
local mixer_size = {mixer_size}

memory.registerexec({reset_addr}, 1, function()
  if done then return end
  entry_pre = memory.readbyte(mixer_addr - 1)
  entry_post = memory.readbyte(mixer_addr + mixer_size)
  for i = 0, mixer_size - 1 do
    entry_bytes[i + 1] = memory.readbyte(mixer_addr + i)
    memory.writebyte(mixer_addr + i, 0xA5)
    seeded_bytes[i + 1] = memory.readbyte(mixer_addr + i)
  end
end)

memory.registerexec({rts_addr}, 1, function()
  if done or #seeded_bytes == 0 then return end
  ret_pre = memory.readbyte(mixer_addr - 1)
  ret_post = memory.readbyte(mixer_addr + mixer_size)
  for i = 0, mixer_size - 1 do
    ret_bytes[i + 1] = memory.readbyte(mixer_addr + i)
  end
  done = true
end)

emu.speedmode("maximum")
for f = 1, 60 do
  emu.frameadvance()
  if done then break end
end

local function tohex(t)
  local s = {{}}
  for i = 1, #t do s[i] = string.format("%02X", t[i]) end
  return table.concat(s, " ")
end

local jf = assert(io.open({out_json!r}, "w"))
jf:write(string.format(
  '{{"done":%s,"entry_pre":%d,"entry_post":%d,"ret_pre":%d,"ret_post":%d,"entry_hex":"%s","seeded_hex":"%s","ret_hex":"%s"}}\\n',
  done and "true" or "false",
  entry_pre, entry_post, ret_pre, ret_post,
  tohex(entry_bytes), tohex(seeded_bytes), tohex(ret_bytes)
))
jf:close()
emu.exit()
"""
            run_fceux(fceux_path, info["rom_path"], lua, timeout=60)
            with open(out_json, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not data["done"]:
                raise RuntimeError(f"mixer_reset never hit on {proj}")
            ret_bytes = [int(b, 16) for b in data["ret_hex"].split()]
            guards_ok = (
                data["entry_pre"] == data["ret_pre"]
                and data["entry_post"] == data["ret_post"]
            )
            diffs = [
                {"offset": i, "actual": f"{ret_bytes[i]:02X}", "expected": f"{exp_bytes[i]:02X}"}
                for i in range(mixer_size)
                if ret_bytes[i] != exp_bytes[i]
            ]
            ok = guards_ok and len(diffs) == 0
            if not ok:
                all_passed = False
            results[proj] = {
                "stride": stride,
                "mixer_addr": f"${mixer_addr:04X}",
                "mixer_size": mixer_size,
                "guards_ok": guards_ok,
                "passed": ok,
                "diff_count": len(diffs),
                "diffs": diffs,
            }

    if expect_fail:
        if all_passed:
            raise RuntimeError("Expected mixer_reset test to fail, but all projects passed!")
    else:
        if not all_passed:
            bad = {k: v for k, v in results.items() if not v["passed"]}
            raise RuntimeError(f"mixer_reset test FAILED: {json.dumps(bad, indent=2)}")
    return results


def check_rom_start_delay(root: str, fceux_path: str) -> None:
    """Exercise the ROM clock and independent object/link stamps in a disposable demo."""
    project = "mega-jean-trooper"
    with tempfile.TemporaryDirectory(prefix="rom-delay-") as td:
        demo = os.path.join(td, "music", project)
        shutil.copytree(os.path.join(root, "lib"), os.path.join(td, "lib"))
        shutil.copytree(os.path.join(root, "music", project), demo)

        def make(*args, expected=0):
            run = subprocess.run(["make", "-s", *args], cwd=demo, capture_output=True, text=True)
            if run.returncode != expected:
                raise RuntimeError(f"ROM delay build {args}: exit {run.returncode} {run.stderr}")

        make("clean-build")
        make("nsf")
        for invalid in ("", "-1", "256", "1x", "1 2", "00", "01", "030"):
            make(f"ROM_START_DELAY={invalid}", expected=2)
        for delay in (30, 0, 1, 255):
            flags = [] if delay == 30 else [f"ROM_START_DELAY={delay}"]
            make(*flags, "nmi.o")
            make(*flags, "-q", expected=1)
            make(*flags)
            make(*flags, "-q")
            make(*flags, "-q", "nsf")
            info = xorobj2.resolve_project(demo)
            syms = info["syms"]
            path = os.path.join(td, f"delay-{delay}")
            # Count from the first loaded song. The boot NMI may be nested
            # during graphics setup. Count controller polls as well as frames.
            lua = f"""
local frame, loaded, first, polls = 0, nil, nil, 0
memory.registerexec({syms['start_song']}, 1, function() loaded=frame end)
memory.registerexec({syms['read_joypad']}, 1, function()
  if loaded then polls=polls+1 end
end)
memory.registerexec({syms['update_sound']}, 1, function()
  if loaded and not first then first=frame end
end)
emu.speedmode("maximum")
for n=1,320 do
  frame=n
  emu.frameadvance()
  if first then break end
end
local f=assert(io.open({path!r}, "w"))
if first then f:write(first-loaded-1, " ", polls-1) end
f:close()
emu.exit()
"""
            run_fceux(fceux_path, info["rom_path"], lua)
            with open(path, encoding="ascii") as stream:
                measured = stream.read()
            if measured != f"{delay} {delay}":
                raise RuntimeError(f"Expected {delay} boot frames and polls, observed {measured!r}")


def run_controls_and_callbacks_test(
    root: str,
    projects: List[str],
    fceux_path: str,
) -> dict:
    """Verify controller mute/unmute toggles, pause-bit preservation,
    note callbacks, and two-song handoffs (unmuted + muted)."""
    results = {}
    for proj in projects:
        pdir = os.path.join(root, "music", proj)
        info = xorobj2.resolve_project(pdir)
        syms = info["syms"]
        status_addr = syms["sound_status"]
        cur_addr = syms["current_song"]
        spec = proj_reg.PROJECT_SPECS.get(proj, {})
        controls = spec.get("controls")
        tonal_map = (controls or {}).get("tonal") or {}
        dmc_btns = (controls or {}).get("dmc") or []
        has_dmc_btn = bool(dmc_btns)
        is_two = proj in TWO_SONG_PROJECTS
        has_note_cb = bool(spec.get("note_callback", False))
        set_cb_addr = syms.get("set_play_note_callback")

        btn_entries_lua = ",\n".join(
            f'  {{name="{btn}", mask={1 << int(ch)}, ch={int(ch)}}}'
            for btn, ch in tonal_map.items()
        )
        first_tonal_btn = next(iter(tonal_map.items()), None)

        with tempfile.TemporaryDirectory(prefix=f"ctrl_{proj}_") as td:
            out_json = os.path.join(td, "ctrl.json")
            lua = f"""
local status_addr = {status_addr}
local cur_addr = {cur_addr}
local has_dmc_btn = {'true' if has_dmc_btn else 'false'}
local is_two = {'true' if is_two else 'false'}

local apu_vol = {{[0]=0, [1]=0, [2]=0, [3]=0}}
local dmc_starts = 0
local status4015_writes = {{}}
local cur_frame = 0
local track_dmc = false
local track_4015 = false

memory.registerwrite(0x4000, 0x18, function(addr, size, val)
  if addr == 0x4000 then apu_vol[0] = bit.band(val, 0x0F)
  elseif addr == 0x4004 then apu_vol[1] = bit.band(val, 0x0F)
  elseif addr == 0x4008 then apu_vol[2] = val
  elseif addr == 0x400C then apu_vol[3] = bit.band(val, 0x0F)
  elseif addr == 0x4015 then
    if track_dmc and val == 0x1F then dmc_starts = dmc_starts + 1 end
    if track_4015 then status4015_writes[#status4015_writes + 1] = string.format("%d:%02X", cur_frame, val) end
  end
end)

local star_cb = 0
local star_spawn = 0
"""
            if has_note_cb and set_cb_addr is not None:
                lua += f"""
local cb_hooked = false
memory.registerexec({set_cb_addr}, 1, function()
  if cb_hooked then return end
  local cb = memory.getregister("a") + memory.getregister("y") * 256
  if cb >= 0x8000 then
    cb_hooked = true
    memory.registerexec(cb, 1, function()
      star_cb = star_cb + 1
      if memory.getregister("x") == 0 then
        star_spawn = star_spawn + 1
      end
    end)
  end
end)
"""

            dmc_mute_btn = dmc_btns[0] if dmc_btns else "A"
            dmc_unmute_btn = dmc_btns[-1] if dmc_btns else "B"

            lua += f"""
emu.speedmode("maximum")
local function step(n, pad)
  for i = 1, n do
    cur_frame = cur_frame + 1
    if pad then joypad.set(1, pad) else joypad.set(1, {{}}) end
    emu.frameadvance()
  end
end

-- Boot past startup and play ~120 frames
step(120, nil)
local initial_status = memory.readbyte(status_addr)

-- Wait for at least one note callback trigger on songs with a silent/drum intro
if {'true' if has_note_cb else 'false'} and star_cb == 0 then
  for w = 1, 600 do
    step(1, nil)
    if star_cb > 0 then break end
  end
end

-- Test tonal mute buttons declared for this project
local checks = {{}}
local buttons = {{
{btn_entries_lua}
}}

for _, b in ipairs(buttons) do
  local pad = {{}}; pad[b.name] = true
  step(2, pad)
  step(6, nil)
  local st_on = memory.readbyte(status_addr)
  local vol_muted = apu_vol[b.ch]
  -- Unmute
  step(2, pad)
  step(6, nil)
  local st_off = memory.readbyte(status_addr)
  checks[#checks + 1] = string.format(
    '{{"btn":"%s","st_on":%d,"vol_muted":%d,"st_off":%d,"mask":%d}}',
    b.name, st_on, vol_muted, st_off, b.mask
  )
end

-- Test DMC mute button(s) on demos with DMC toggle
local dmc_check = "null"
if has_dmc_btn then
  dmc_starts = 0; track_dmc = true
  for w = 1, 4000 do
    cur_frame = cur_frame + 1
    joypad.set(1, {{}})
    emu.frameadvance()
    if dmc_starts > 0 then break end
  end
  step(300, nil)
  local unmuted_starts = dmc_starts
  step(2, {{{dmc_mute_btn}=true}})
  step(4, nil)
  local st_dmc_muted = memory.readbyte(status_addr)
  dmc_starts = 0
  step(300, nil)
  local muted_starts = dmc_starts
  step(2, {{{dmc_unmute_btn}=true}})
  step(4, nil)
  local st_dmc_unmuted = memory.readbyte(status_addr)
  dmc_starts = 0
  step(300, nil)
  local resumed_starts = dmc_starts
  track_dmc = false
  dmc_check = string.format(
    '{{"st_muted":%d,"st_unmuted":%d,"unmuted_starts":%d,"muted_starts":%d,"resumed_starts":%d}}',
    st_dmc_muted, st_dmc_unmuted, unmuted_starts, muted_starts, resumed_starts
  )
end

-- Test pause-bit preservation while toggling mute bits via controller
local st_paused_toggle = -1
"""
            if first_tonal_btn is not None:
                fb_name, fb_ch = first_tonal_btn
                lua += f"""
memory.writebyte(status_addr, 0x20)
step(2, {{{fb_name}=true}})
step(4, nil)
st_paused_toggle = memory.readbyte(status_addr)
memory.writebyte(status_addr, 0x00)
step(4, nil)
"""

            lua += f"""
-- For two-song projects, test mute survival across BOTH switches (1->2 and 2->1)
local switch_check = "null"
if is_two then
  step(2, {{up=true, left=true}})
  step(4, nil)
  local st_before_sw1 = memory.readbyte(status_addr)
  local sw1_frame, st_after_sw1 = 0, -1
  local sw2_frame, st_after_sw2 = 0, -1
  local sw1_4015, sw2_4015 = "", ""

  for i = 1, 18000 do
    cur_frame = cur_frame + 1
    joypad.set(1, {{}})
    if sw1_frame == 0 then
      status4015_writes = {{}}; track_4015 = true
    elseif sw2_frame == 0 then
      status4015_writes = {{}}; track_4015 = true
    end
    emu.frameadvance()
    local s = memory.readbyte(cur_addr)
    if sw1_frame == 0 and s == 2 then
      sw1_frame = cur_frame
      st_after_sw1 = memory.readbyte(status_addr)
      sw1_4015 = table.concat(status4015_writes, " ")
      step(2, {{down=true}})
      step(4, nil)
    elseif sw1_frame > 0 and sw2_frame == 0 and s == 1 then
      sw2_frame = cur_frame
      st_after_sw2 = memory.readbyte(status_addr)
      sw2_4015 = table.concat(status4015_writes, " ")
      break
    end
  end
  track_4015 = false
  switch_check = string.format(
    '{{"st_before_sw1":%d,"sw1_frame":%d,"st_after_sw1":%d,"sw1_4015":"%s","sw2_frame":%d,"st_after_sw2":%d,"sw2_4015":"%s"}}',
    st_before_sw1, sw1_frame, st_after_sw1, sw1_4015, sw2_frame, st_after_sw2, sw2_4015
  )
end

local jf = assert(io.open({out_json!r}, "w"))
jf:write(string.format(
  '{{"initial_status":%d,"buttons":[%s],"dmc":%s,"st_paused_toggle":%d,"switch":%s,"star_cb":%d,"star_spawn":%d}}\\n',
  initial_status,
  table.concat(checks, ","),
  dmc_check,
  st_paused_toggle,
  switch_check,
  star_cb,
  star_spawn
))
jf:close()
emu.exit()
"""
            run_fceux(fceux_path, info["rom_path"], lua, timeout=180)
            with open(out_json, "r", encoding="utf-8") as f:
                data = json.load(f)

            # Validate assertions
            assert data["initial_status"] == 0, f"{proj}: initial_status={data['initial_status']}"
            for b in data["buttons"]:
                assert b["st_on"] == b["mask"], f"{proj}: button {b['btn']} did not set bit: {b}"
                assert b["vol_muted"] == 0, f"{proj}: channel not muted for {b['btn']}: {b}"
                assert b["st_off"] == 0, f"{proj}: button {b['btn']} did not clear bit: {b}"
            if first_tonal_btn is not None:
                expected_paused = 0x20 | (1 << int(first_tonal_btn[1]))
                assert data["st_paused_toggle"] == expected_paused, (
                    f"{proj}: pause bit not preserved during mute toggle: "
                    f"{data['st_paused_toggle']:02X} != {expected_paused:02X}"
                )
            if has_dmc_btn:
                d = data["dmc"]
                assert d["st_muted"] == 0x10 and d["st_unmuted"] == 0x00, f"{proj}: DMC mute bits: {d}"
                assert d["unmuted_starts"] > 0, f"{proj}: no unmuted DMC starts: {d}"
                assert d["muted_starts"] == 0, f"{proj}: DMC fired while muted: {d}"
                assert d["resumed_starts"] > 0, f"{proj}: DMC did not resume after unmute: {d}"
            if is_two:
                sw = data["switch"]
                assert sw["st_before_sw1"] == 0x05 and sw["st_after_sw1"] == 0x05, f"{proj}: sw1 mute lost: {sw}"
                assert sw["sw1_frame"] > 0 and sw["sw2_frame"] > sw["sw1_frame"], f"{proj}: switch missed: {sw}"
                assert sw["st_after_sw2"] == 0x07, f"{proj}: sw2 mute lost: {sw}"
                for label, w_str in (("sw1", sw["sw1_4015"]), ("sw2", sw["sw2_4015"])):
                    vals = [tok.split(":")[1] for tok in w_str.split()] if w_str else []
                    if vals and vals[-1] == "0F":
                        raise RuntimeError(
                            f"{proj}: spurious trailing $4015=$0F on {label} switch frame: {w_str}"
                        )
            if has_note_cb:
                assert data["star_cb"] > 0, (
                    f"{proj}: note callback did not fire: cb={data['star_cb']}"
                )
            if proj == "live-and-learn":
                assert data["star_spawn"] > 0, (
                    f"live-and-learn star spawn callback failed: cb={data['star_cb']} spawn={data['star_spawn']}"
                )
            results[proj] = data
    return results


def _copy_capture_tree(src_dir: str, dst_dir: str) -> None:
    """Create a disposable copy of a capture directory (symlinking large traces/WAVs)."""
    os.makedirs(dst_dir, exist_ok=True)
    for sub in ("traces", "wav"):
        s_sub = os.path.join(src_dir, sub)
        d_sub = os.path.join(dst_dir, sub)
        if os.path.isdir(s_sub):
            os.makedirs(d_sub, exist_ok=True)
            for fn in os.listdir(s_sub):
                os.symlink(os.path.abspath(os.path.join(s_sub, fn)), os.path.join(d_sub, fn))
    shutil.copy2(os.path.join(src_dir, "summary.json"), os.path.join(dst_dir, "summary.json"))


def _recompute_trace_digests(rows: List[dict]) -> Tuple[str, str, str]:
    h_ordered_apu = hashlib.sha256()
    h_timed_writes = hashlib.sha256()
    h_state = hashlib.sha256()
    for r in rows:
        fr = int(r["frame"])
        ws_str = r["ordered_writes"]
        ws = ws_str.split() if ws_str else []
        h_state.update(f"{fr},{int(r['song'])},{int(r['order_pos'])},{int(r['row'])},{int(r['tick'])},{int(r['speed'])}\n".encode())
        h_timed_writes.update(f"{fr}:{ws_str}\n".encode())
        h_ordered_apu.update(bytes([len(ws)]))
        for tok in ws:
            a_s, rest = tok.split("=")
            v_s, _ = rest.split("@")
            h_ordered_apu.update(bytes([int(a_s, 16) - 0x4000, int(v_s, 16)]))
    return h_ordered_apu.hexdigest(), h_timed_writes.hexdigest(), h_state.hexdigest()


def run_negative_controls(
    capture_dir: str,
    repo_dir: Optional[str] = None,
    fceux: str = DEFAULT_FCEUX,
) -> dict:
    """Prove the real CLI verifier rejects:
    1) 1-frame shift
    2) missing DMC sample start
    3) extra APU register write
    4) truncated trace
    5) missing WAV artifact (in both exact-audio and exact-rom)
    6) dropped song from two-song pass manifest (in both exact-audio and exact-rom)
    7) skipped project in summary
    8) build-reference invalid ref without deleting an existing directory
    9) build-reference non-empty destination directory
    10-14) build-reference positive export and capture destination/race safety
    """
    summary_p = os.path.join(capture_dir, "summary.json")
    with open(summary_p, "r", encoding="utf-8") as f:
        summary = json.load(f)

    # Pick a DMC project (prefer wishmaster so both DMC and 2-song cases work)
    proj = "wishmaster" if "wishmaster" in summary["projects"] else next(
        (p for p in ("bob-omb-battlefield", "dire-dire-docks") if p in summary["projects"]),
        None,
    )
    if proj is None:
        raise RuntimeError("Need at least one DMC project in capture_dir for negative controls")

    ref_entry = summary["projects"][proj]
    orig_trace_p = os.path.join(capture_dir, ref_entry["trace_rel"])
    with gzip.open(orig_trace_p, "rt", encoding="utf-8") as f:
        orig_rows = list(csv.DictReader(f))

    script_path = os.path.abspath(__file__)
    cli_base = [sys.executable, script_path, "--fceux", fceux]

    def _run_cli_compare(cand_dir: str, mode: str, projs: Optional[str] = None) -> subprocess.CompletedProcess:
        cmd = cli_base + ["compare", "--ref", capture_dir, "--cand", cand_dir, "--mode", mode]
        if projs:
            cmd.extend(["--projects", projs])
        return subprocess.run(cmd, capture_output=True, text=True)

    def _make_mutated_capture(td: str, name: str, rows: Optional[List[dict]] = None, mutate_sum=None) -> str:
        mdir = os.path.join(td, name)
        _copy_capture_tree(capture_dir, mdir)
        msum = copy.deepcopy(summary)
        ent = msum["projects"][proj]
        if rows is not None:
            tp = os.path.join(mdir, ent["trace_rel"])
            if os.path.islink(tp) or os.path.exists(tp):
                os.unlink(tp)
            with gzip.open(tp, "wt", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=["frame", "song", "order_pos", "row", "tick", "speed", "ordered_writes"])
                w.writeheader()
                w.writerows(rows)
            h_apu, h_timed, h_st = _recompute_trace_digests(rows)
            ent["ordered_apu_sha256"] = h_apu
            ent["timed_writes_sha256"] = h_timed
            ent["state_sha256"] = h_st
            ent["frames"] = len(rows)
        if mutate_sum:
            mutate_sum(mdir, msum, ent)
        with open(os.path.join(mdir, "summary.json"), "w", encoding="utf-8") as f:
            json.dump(msum, f, indent=2)
        return mdir

    outcomes = {}
    with tempfile.TemporaryDirectory(prefix="neg_ctrl_") as td:
        # 0) Baseline check: unmutated copy of capture_dir MUST pass compare cleanly
        #    in both exact-audio and exact-rom so an invalid reference cannot cause
        #    false-positive mutation detections below.
        baseline_dir = _make_mutated_capture(td, "baseline_unmutated")
        baseline_scopes = [proj]
        if "wishmaster" in summary["projects"] and "wishmaster" != proj:
            baseline_scopes.append("wishmaster")
        if len(summary["projects"]) == len(PROJECTS):
            baseline_scopes.append(None)  # full 9-project suite
        for bscope in baseline_scopes:
            for bmode in ("exact-audio", "exact-rom"):
                bres = _run_cli_compare(baseline_dir, bmode, bscope)
                if bres.returncode != 0:
                    raise RuntimeError(
                        f"Reference capture failed unmutated baseline compare "
                        f"(mode={bmode}, projects={bscope or 'ALL'}, rc={bres.returncode}): "
                        f"{(bres.stderr or bres.stdout).strip()}"
                    )
        outcomes["unmutated_baseline_valid"] = {"verified": True, "project": proj}

        # 1) Insert a silent frame after the first active tick, regardless
        # of the ROM boot delay. Keep the full post-return tail.
        shifted = copy.deepcopy(orig_rows)
        insert_frame = ref_entry["passes"][0]["first_frame"] + 1
        shifted.insert(insert_frame - 1, dict(shifted[insert_frame - 2], ordered_writes=""))
        for i, r in enumerate(shifted):
            r["frame"] = str(i + 1)
        # Keep pass boundaries and dmc_events internally consistent with the shifted trace
        # so failure is specifically the ref-vs-cand 1-frame shift comparison diff.
        def _sync_shift(mdir, msum, ent):
            if ent.get("wrap_or_return", 0) >= insert_frame:
                ent["wrap_or_return"] += 1
            if ent.get("switch_1_to_2", 0) >= insert_frame:
                ent["switch_1_to_2"] += 1
            for p in ent["passes"]:
                if p["first_frame"] >= insert_frame:
                    p["first_frame"] += 1
                if p["last_frame"] >= insert_frame:
                    p["last_frame"] += 1
                p["frames"] = p["last_frame"] - p["first_frame"] + 1
            frames_1f = [
                int(r["frame"]) for r in shifted
                if any(t.startswith("4015=1F@") for t in (r["ordered_writes"].split() if r["ordered_writes"] else []))
            ]
            ent["dmc_events"] = [{"frame": fr} for fr in frames_1f]
            ent["dmc_total_starts"] = len(frames_1f)
            for p in ent["passes"]:
                p["dmc_starts"] = sum(1 for fr in frames_1f if p["first_frame"] <= fr <= p["last_frame"])
        mdir = _make_mutated_capture(td, "shift", shifted, _sync_shift)
        res = _run_cli_compare(mdir, "exact-audio", proj)
        assert res.returncode != 0 and "Comparison failed in mode exact-audio" in (res.stdout + res.stderr), (
            f"CLI failed to detect 1-frame shift: {res.stdout}\n{res.stderr}"
        )
        outcomes["one_frame_shift"] = {"detected": True, "cli_rc": res.returncode}

        # 2) Missing DMC sample start (remove first 4015=1F write + drop 1 dmc event)
        no_dmc = copy.deepcopy(orig_rows)
        removed_fr = None
        for r in no_dmc:
            toks = r["ordered_writes"].split()
            new_toks = [t for t in toks if not t.startswith("4015=1F@")]
            if len(new_toks) != len(toks):
                r["ordered_writes"] = " ".join(new_toks)
                removed_fr = int(r["frame"])
                break
        assert removed_fr is not None, "No 4015=1F found in trace"
        def _drop_first_dmc(mdir, msum, ent):
            ent["dmc_events"] = [e for e in ent["dmc_events"] if e["frame"] != removed_fr]
            ent["dmc_total_starts"] = len(ent["dmc_events"])
            for p in ent["passes"]:
                if p["first_frame"] <= removed_fr <= p["last_frame"]:
                    p["dmc_starts"] -= 1
        mdir = _make_mutated_capture(td, "no_dmc", no_dmc, _drop_first_dmc)
        res = _run_cli_compare(mdir, "exact-audio", proj)
        assert res.returncode != 0 and "Comparison failed in mode exact-audio" in (res.stdout + res.stderr), (
            f"CLI failed to detect missing DMC start: {res.stdout}\n{res.stderr}"
        )
        outcomes["missing_sample_start"] = {"detected": True, "cli_rc": res.returncode, "removed_frame": removed_fr}

        # 3) Extra APU register write (append extra 4003=00@6500 on frame 15)
        extra_w = copy.deepcopy(orig_rows)
        extra_w[14]["ordered_writes"] = (extra_w[14]["ordered_writes"] + " 4003=00@6500").strip()
        mdir = _make_mutated_capture(td, "extra_write", extra_w)
        res = _run_cli_compare(mdir, "exact-audio", proj)
        assert res.returncode != 0 and "Comparison failed in mode exact-audio" in (res.stdout + res.stderr), (
            f"CLI failed to detect extra register write: {res.stdout}\n{res.stderr}"
        )
        outcomes["extra_register_write"] = {"detected": True, "cli_rc": res.returncode}

        # 4) Truncated trace (row count < claimed frames)
        trunc = copy.deepcopy(orig_rows[:-5])
        mdir = _make_mutated_capture(td, "trunc", trunc, lambda d, s, e: e.__setitem__("frames", len(orig_rows)))
        res = _run_cli_compare(mdir, "exact-audio", proj)
        assert res.returncode != 0 and "trace frame count mismatch" in (res.stdout + res.stderr), (
            f"CLI failed to detect truncated trace: {res.stdout}\n{res.stderr}"
        )
        outcomes["truncated_trace"] = {"detected": True, "cli_rc": res.returncode}

        # 5) Missing WAV artifact while keeping summary intact -> MUST fail in BOTH exact-audio and exact-rom!
        def _rm_wav(mdir, msum, ent):
            wp = os.path.join(mdir, ent["wav_rel"])
            if os.path.islink(wp) or os.path.exists(wp):
                os.unlink(wp)
        mdir = _make_mutated_capture(td, "missing_wav", None, _rm_wav)
        res_aud = _run_cli_compare(mdir, "exact-audio", proj)
        res_rom = _run_cli_compare(mdir, "exact-rom", proj)
        assert res_aud.returncode != 0 and "missing WAV artifact" in (res_aud.stdout + res_aud.stderr), (
            f"exact-audio missed missing WAV! {res_aud.stdout}\n{res_aud.stderr}"
        )
        assert res_rom.returncode != 0 and "missing WAV artifact" in (res_rom.stdout + res_rom.stderr), (
            f"exact-rom missed missing WAV! {res_rom.stdout}\n{res_rom.stderr}"
        )
        outcomes["missing_wav_artifact"] = {
            "detected": True,
            "exact_audio_rc": res_aud.returncode,
            "exact_rom_rc": res_rom.returncode,
        }

        # 6) Dropped song 2 from two-song pass manifest while keeping trace & WAV -> MUST fail in BOTH modes!
        if "wishmaster" in summary["projects"]:
            def _drop_song2(mdir, msum, ent):
                msum["projects"]["wishmaster"]["passes"] = [
                    p for p in msum["projects"]["wishmaster"]["passes"] if p["song_id"] == 1
                ]
            mdir = _make_mutated_capture(td, "drop_song2", None, _drop_song2)
            res_aud = _run_cli_compare(mdir, "exact-audio", "wishmaster")
            res_rom = _run_cli_compare(mdir, "exact-rom", "wishmaster")
            assert res_aud.returncode != 0 and "invalid or incomplete song passes manifest" in (res_aud.stdout + res_aud.stderr), (
                f"exact-audio missed dropped song 2! {res_aud.stdout}\n{res_aud.stderr}"
            )
            assert res_rom.returncode != 0 and "invalid or incomplete song passes manifest" in (res_rom.stdout + res_rom.stderr), (
                f"exact-rom missed dropped song 2! {res_rom.stdout}\n{res_rom.stderr}"
            )
            outcomes["dropped_song_from_manifest"] = {
                "detected": True,
                "exact_audio_rc": res_aud.returncode,
                "exact_rom_rc": res_rom.returncode,
            }

        # 7) Skipped project in summary (through real CLI compare on full suite)
        if len(summary["projects"]) == len(PROJECTS):
            def _drop_proj(mdir, msum, ent):
                msum["projects"].pop("wishmaster", None)
            mdir = _make_mutated_capture(td, "skip_proj", None, _drop_proj)
            res_skip = _run_cli_compare(mdir, "exact-audio")
            assert res_skip.returncode != 0 and "Missing project wishmaster in candidate summary" in (res_skip.stdout + res_skip.stderr), (
                f"CLI missed skipped project! {res_skip.stdout}\n{res_skip.stderr}"
            )
            outcomes["skipped_project"] = {"detected": True, "cli_rc": res_skip.returncode}

        # 8 & 9) build-reference safety: invalid ref & non-empty destination must NEVER delete sentinel file
        check_repo = repo_dir or os.path.abspath(os.path.join(SCRIPT_DIR, "../../../.."))
        if os.path.exists(os.path.join(check_repo, ".git")):
            sentinel_dir = os.path.join(td, "precious_dir")
            os.makedirs(sentinel_dir)
            sentinel_file = os.path.join(sentinel_dir, "keep_me.txt")
            with open(sentinel_file, "w", encoding="utf-8") as f:
                f.write("DO NOT DELETE\n")

            res_badref = subprocess.run(
                cli_base + ["build-reference", "--repo", check_repo, "--ref", "nonexistent-ref-xyz-999", "--out", sentinel_dir],
                capture_output=True, text=True,
            )
            assert res_badref.returncode != 0, "build-reference accepted invalid ref!"
            assert os.path.isfile(sentinel_file) and open(sentinel_file).read() == "DO NOT DELETE\n", (
                "build-reference deleted sentinel file on invalid ref!"
            )
            outcomes["build_ref_invalid_ref_safe"] = {"detected": True, "sentinel_preserved": True}

            res_nonempty = subprocess.run(
                cli_base + ["build-reference", "--repo", check_repo, "--ref", "HEAD", "--out", sentinel_dir],
                capture_output=True, text=True,
            )
            assert res_nonempty.returncode != 0, "build-reference overwrote non-empty directory!"
            assert os.path.isfile(sentinel_file) and open(sentinel_file).read() == "DO NOT DELETE\n", (
                "build-reference deleted sentinel file on non-empty destination!"
            )
            outcomes["build_ref_nonempty_rejected"] = {"detected": True, "sentinel_preserved": True}

            # 10) build-reference positive CLI check on BOTH absent and empty destinations;
            #     include mega-jean-trooper so subsequent live capture tests run against a
            #     clean freshly built export (works even on an unbuilt fresh clone!).
            built_export = os.path.join(td, "ref_ok_absent")
            for mode_lbl, precreate, req_projs in (
                ("absent", False, "bob-omb-battlefield,mega-jean-trooper"),
                ("empty", True, "bob-omb-battlefield"),
            ):
                ref_out = os.path.join(td, f"ref_ok_{mode_lbl}")
                if precreate:
                    os.makedirs(ref_out)
                res_ok = subprocess.run(
                    cli_base + ["build-reference", "--repo", check_repo,
                     "--ref", "HEAD", "--projects", req_projs, "--out", ref_out],
                    capture_output=True, text=True,
                )
                assert res_ok.returncode == 0, f"build-reference failed on {mode_lbl} dir: {res_ok.stderr}"
                man = json.loads(open(os.path.join(ref_out, "reference-manifest.json"), encoding="utf-8").read())
                for rproj in req_projs.split(","):
                    pinfo = man["projects"][rproj]
                    rom_p = os.path.join(ref_out, pinfo["rom_rel"])
                    assert os.path.isfile(rom_p), f"Missing ROM at manifest rom_rel: {rom_p}"
                    assert sha256_file(rom_p) == pinfo["rom_sha256"], f"Manifest ROM hash mismatch for {rproj}!"
            outcomes["build_ref_success_absent_and_empty"] = {"verified": True}

            # 11) capture destination safety: dummy summary.json + sentinel README.txt MUST be rejected
            #     both with and without --overwrite, leaving README.txt intact!
            dummy_cap = os.path.join(td, "dummy_cap")
            os.makedirs(dummy_cap)
            with open(os.path.join(dummy_cap, "summary.json"), "w", encoding="utf-8") as f:
                f.write("{}\n")
            readme_p = os.path.join(dummy_cap, "README.txt")
            with open(readme_p, "w", encoding="utf-8") as f:
                f.write("UNRELATED USER FILE\n")
            for extra in ([], ["--overwrite"]):
                res_cap = subprocess.run(
                    cli_base + ["capture", "--root", built_export,
                     "--projects", "mega-jean-trooper", "--no-wav", "--out", dummy_cap] + extra,
                    capture_output=True, text=True,
                )
                assert res_cap.returncode != 0, f"capture overwrote dummy summary+sentinel dir ({extra})!"
                assert os.path.isfile(readme_p) and open(readme_p).read() == "UNRELATED USER FILE\n", (
                    f"capture deleted sentinel README.txt ({extra})!"
                )
            outcomes["capture_sentinel_with_dummy_summary_rejected"] = {"detected": True, "sentinel_preserved": True}

            # 12) capture subset over full capture MUST be rejected both with and without --overwrite!
            if len(summary["projects"]) == len(PROJECTS):
                full_copy = os.path.join(td, "full_copy")
                _copy_capture_tree(capture_dir, full_copy)
                for extra in ([], ["--overwrite"]):
                    res_sub = subprocess.run(
                        cli_base + ["capture", "--root", built_export,
                         "--projects", "mega-jean-trooper", "--no-wav", "--out", full_copy] + extra,
                        capture_output=True, text=True,
                    )
                    assert res_sub.returncode != 0, f"capture subset overwrote full 9-project capture ({extra})!"
                    still_sum = json.loads(open(os.path.join(full_copy, "summary.json"), encoding="utf-8").read())
                    assert len(still_sum["projects"]) == len(PROJECTS), "capture subset discarded projects!"
                outcomes["capture_subset_over_full_rejected"] = {"detected": True, "projects_preserved": len(PROJECTS)}

            # 13 & 14) Mid-capture race safety (running against freshly built export):
            #   (a) Absent destination without --overwrite: README.txt created while FCEUX runs -> MUST fail & keep README.txt!
            #   (b) Valid capture with --overwrite: README.txt added while FCEUX runs -> MUST fail & restore README.txt!
            def _run_mid_capture_race(out_dir: str, extra_args: List[str]) -> subprocess.CompletedProcess:
                parent = os.path.dirname(out_dir)
                before_stages = {f for f in os.listdir(parent) if f.startswith(".capture_stage_")}
                proc = subprocess.Popen(
                    cli_base + ["capture", "--root", built_export,
                     "--projects", "mega-jean-trooper", "--no-wav", "--out", out_dir] + extra_args,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                )
                deadline = time.time() + 30.0
                injected = False
                while time.time() < deadline:
                    if proc.poll() is not None:
                        break
                    cur_stages = {f for f in os.listdir(parent) if f.startswith(".capture_stage_")}
                    if cur_stages - before_stages:
                        os.makedirs(out_dir, exist_ok=True)
                        with open(os.path.join(out_dir, "README.txt"), "w", encoding="utf-8") as rf:
                            rf.write("MID-CAPTURE SENTINEL\n")
                        injected = True
                        break
                    time.sleep(0.05)
                out_s, err_s = proc.communicate(timeout=120)
                assert injected, f"Failed to observe .capture_stage_* before capture exited (rc={proc.returncode}, err={err_s})"
                return subprocess.CompletedProcess(proc.args, proc.returncode, out_s, err_s)

            # (a) Absent destination, no --overwrite
            race_absent = os.path.join(td, "race_absent_out")
            res_ra = _run_mid_capture_race(race_absent, [])
            assert res_ra.returncode != 0, f"Mid-capture race on absent dest succeeded! {res_ra.stdout}\n{res_ra.stderr}"
            ra_readme = os.path.join(race_absent, "README.txt")
            assert os.path.isfile(ra_readme) and open(ra_readme, encoding="utf-8").read() == "MID-CAPTURE SENTINEL\n", (
                "Mid-capture race on absent dest deleted README.txt!"
            )
            assert not [f for f in os.listdir(td) if f.startswith(".capture_stage_")], "Leftover stage dir after race!"
            outcomes["capture_race_absent_preserves_sentinel"] = {"detected": True, "sentinel_preserved": True}

            # (b) Valid single-project capture with --overwrite: seed valid capture first, then inject README.txt mid-run
            race_ow = os.path.join(td, "race_overwrite_out")
            seed_res = subprocess.run(
                cli_base + ["capture", "--root", built_export,
                 "--projects", "mega-jean-trooper", "--no-wav", "--out", race_ow],
                capture_output=True, text=True,
            )
            assert seed_res.returncode == 0, f"Failed to seed valid single-project capture: {seed_res.stderr}"
            # Verify clean --overwrite succeeds when untouched
            ow_ok = subprocess.run(
                cli_base + ["capture", "--root", built_export,
                 "--projects", "mega-jean-trooper", "--no-wav", "--overwrite", "--out", race_ow],
                capture_output=True, text=True,
            )
            assert ow_ok.returncode == 0, f"Clean --overwrite on untouched capture failed: {ow_ok.stderr}"
            # Now race: add README.txt during --overwrite run!
            res_row = _run_mid_capture_race(race_ow, ["--overwrite"])
            assert res_row.returncode != 0, f"Mid-capture race on --overwrite dest succeeded! {res_row.stdout}\n{res_row.stderr}"
            row_readme = os.path.join(race_ow, "README.txt")
            assert os.path.isfile(row_readme) and open(row_readme, encoding="utf-8").read() == "MID-CAPTURE SENTINEL\n", (
                "Mid-capture race on --overwrite dest deleted README.txt!"
            )
            assert os.path.isfile(os.path.join(race_ow, "summary.json")), "Original summary.json was not restored!"
            assert not [f for f in os.listdir(td) if f.startswith(".capture_stage_")], "Leftover stage dir after race!"
            outcomes["capture_race_overwrite_preserves_sentinel"] = {"detected": True, "sentinel_preserved": True}

    return outcomes


def _snapshot_dir(pdir: str) -> Dict[str, Tuple[int, int, str]]:
    snap = {}
    for fn in sorted(os.listdir(pdir)):
        fp = os.path.join(pdir, fn)
        if os.path.isfile(fp):
            st = os.stat(fp)
            snap[fn] = (st.st_size, st.st_mtime_ns, sha256_file(fp))
    return snap


def run_build_hygiene_test(root: str, projects: List[str]) -> dict:
    """Test fresh, incremental, concurrent (-j), dry-run/query non-destructiveness,
    sound and common header invalidation, same-second flag invalidation,
    packchr.nam recovery, conversion-failure include preservation, and absence
    of local sound/common or song table shadowing."""
    report = {}
    # 1) Verify no local sound/common directory exists to shadow lib/nes/{sound,common}
    shadow_projects = list(proj_reg.PROJECT_SPECS) if set(projects) == set(PROJECTS) else projects
    for proj in shadow_projects:
        table = os.path.join(root, "music", proj, "songtable.asm")
        if os.path.lexists(table):
            raise RuntimeError(f"Stale local song table exists: {table}")
        for rel in (("src", "sound"), ("sound",)):
            shadow = os.path.join(root, "music", proj, *rel)
            if os.path.exists(shadow):
                raise RuntimeError(f"Stale local sound directory exists: {shadow}")
        for rel in (("src", "common"), ("common",)):
            shadow = os.path.join(root, "music", proj, *rel)
            if os.path.exists(shadow):
                raise RuntimeError(f"Stale local common directory exists: {shadow}")
    report["no_local_sound_shadow"] = True
    report["no_local_common_shadow"] = True

    # 2) Fresh concurrent build across all projects
    for proj in projects:
        build_project(root, proj, keep_includes=True, clean=True, jobs=4)
    report["fresh_concurrent_build"] = "ok"

    # 3) Incremental build must do no work
    for proj in projects:
        pdir = os.path.join(root, "music", proj)
        res = subprocess.run(
            ["make", "-q", "-o", "song.inc", "-o", "song2.inc"],
            cwd=pdir,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            raise RuntimeError(f"Incremental build not up-to-date in {proj}: rc={res.returncode}")
    report["incremental_noop"] = "ok"

    # 4) Toggle a live header bit, including when a subset already uses literal
    # speeds. The player code must remain identical for every timing policy.
    test_proj = "bob-omb-battlefield" if "bob-omb-battlefield" in projects else projects[0]
    pdir = os.path.join(root, "music", test_proj)
    original = xorobj2.resolve_project(pdir)
    parts = xorobj2.check_song_headers(original, pdir)
    timing = parts[0]["flags"]
    if timing & 1:
        alt_flag_arg, toggle_bit = "EXTRA_AFLAGS=-DNO_SPEED_ADJUSTMENT", 1
    elif timing & 2:
        alt_flag_arg, toggle_bit = "SOUND_VARIANT_FLAGS=", 2
    else:
        alt_flag_arg, toggle_bit = "EXTRA_AFLAGS=-DSOUND_TICK_BIAS", 2
    with open(original["rom_path"], "rb") as f:
        expected_alt = bytearray(f.read())
    for part in parts:
        expected_alt[16 + part["address"] - original["prg_origin"] + 6] ^= toggle_bit

    # 4b) Dry-run (make -n) and query (make -q) with changed flags MUST NOT delete or modify any files!
    before_snap = _snapshot_dir(pdir)
    for dry_flag in ("-n", "-q"):
        res = subprocess.run(
            ["make", dry_flag, alt_flag_arg, "-o", "song.inc", "-o", "song2.inc"],
            cwd=pdir,
            capture_output=True,
            text=True,
        )
        if dry_flag == "-n" and res.returncode != 0:
            raise RuntimeError(f"make -n failed in {test_proj}: {res.stderr}")
        if dry_flag == "-q" and res.returncode != 1:
            raise RuntimeError(f"make -q with changed flags ({alt_flag_arg}) should exit 1, got {res.returncode}")
        after_snap = _snapshot_dir(pdir)
        if after_snap != before_snap:
            raise RuntimeError(
                f"make {dry_flag} with changed flags modified/deleted build artifacts in {test_proj}!"
            )
    report["dry_run_and_query_nondestructive"] = "ok"

    # 5) Header invalidation in disposable sandboxes (so caller shared header
    #    timestamps are never modified and unrelated project builds stay valid).
    def _snapshot_shared_header_mtimes() -> Dict[str, int]:
        mtimes: Dict[str, int] = {}
        for sub in ("sound", "common"):
            hdir = os.path.join(root, "lib", "nes", sub)
            if not os.path.isdir(hdir):
                continue
            for fn in sorted(os.listdir(hdir)):
                if fn.endswith(".h"):
                    fp = os.path.join(hdir, fn)
                    mtimes[f"{sub}/{fn}"] = os.stat(fp).st_mtime_ns
        return mtimes

    def _check_header_invalidation_sandbox(
        proj_name: str,
        cases: List[Tuple[Tuple[str, ...], Tuple[str, ...]]],
    ) -> None:
        with tempfile.TemporaryDirectory(prefix=f"hdr_inv_{proj_name}_") as td:
            sim_root = os.path.join(td, "repo")
            shutil.copytree(os.path.join(root, "lib"), os.path.join(sim_root, "lib"))
            shutil.copytree(
                os.path.join(root, "music", proj_name),
                os.path.join(sim_root, "music", proj_name),
            )
            sim_pdir = os.path.join(sim_root, "music", proj_name)
            build_project(sim_root, proj_name, keep_includes=True, clean=True, jobs=4)
            for hdr_rel, expected_objs in cases:
                hdr_path = os.path.join(sim_root, *hdr_rel)
                old_mtimes = {
                    obj: os.stat(os.path.join(sim_pdir, obj)).st_mtime_ns
                    for obj in expected_objs
                }
                time.sleep(1.1)
                os.utime(hdr_path, None)
                rq = subprocess.run(
                    ["make", "-q", "-o", "song.inc", "-o", "song2.inc"],
                    cwd=sim_pdir, capture_output=True, text=True,
                )
                if rq.returncode != 1:
                    raise RuntimeError(
                        f"Touching {'/'.join(hdr_rel)} did not mark {proj_name} out of date (rc={rq.returncode})"
                    )
                build_project(sim_root, proj_name, keep_includes=True, clean=False, jobs=4)
                for obj in expected_objs:
                    new_mt = os.stat(os.path.join(sim_pdir, obj)).st_mtime_ns
                    if new_mt <= old_mtimes[obj]:
                        raise RuntimeError(
                            f"Header invalidation failed in {proj_name} after touching {'/'.join(hdr_rel)}: "
                            f"{obj} mtime {old_mtimes[obj]}->{new_mt}"
                        )
                rq_after = subprocess.run(
                    ["make", "-q", "-o", "song.inc", "-o", "song2.inc"],
                    cwd=sim_pdir, capture_output=True, text=True,
                )
                if rq_after.returncode != 0:
                    raise RuntimeError(
                        f"{proj_name} still out of date after rebuilding for {'/'.join(hdr_rel)} (rc={rq_after.returncode})"
                    )

    # NO_DMC builds omit the driver, while timing-only tracks still link it.
    header_users = ("sequencer.o", "songtable.o")
    if "dmc.o" in _known_clean_targets(pdir):
        header_users += ("dmc.o",)
    hdr_mtimes_before = _snapshot_shared_header_mtimes()
    _check_header_invalidation_sandbox(
        test_proj,
        [
            (("lib", "nes", "sound", "track.h"), ("sequencer.o", "main.o", "songtable.o")),
            (("lib", "nes", "sound", "song-header.h"), header_users),
            (("lib", "nes", "common", "ppu.h"), ("ppu.o", "main.o")),
        ],
    )
    report["header_invalidation"] = "ok"
    report["common_header_invalidation"] = "ok"

    if "somebody" in projects:
        _check_header_invalidation_sandbox(
            "somebody",
            [
                (("lib", "nes", "common", "int16.h"), ("scroller.o",)),
                (
                    ("lib", "nes", "common", "dimension.h"),
                    ("attribtable.o", "nametable.o", "renderer.o", "scroller.o"),
                ),
            ],
        )
        report["somebody_scroller_header_invalidation"] = "ok"

    if _snapshot_shared_header_mtimes() != hdr_mtimes_before:
        raise RuntimeError("Header invalidation tests modified caller shared header timestamps!")
    report["caller_headers_untouched"] = "ok"

    # 6) Obtain clean reference hash for alternate flag build, then test:
    #    (a) same-second full switch + restore,
    #    (b) partial target (main.o) with alt flags followed by full build in same second,
    #    (c) failed build with alt flags followed by retry.
    orig_rom_sha = original["rom_sha256"]
    clean_alt_sha = build_project(
        root, test_proj, keep_includes=True, clean=True, jobs=4,
        extra_make_args=[alt_flag_arg],
    )["rom_sha256"]
    if clean_alt_sha != hashlib.sha256(expected_alt).hexdigest():
        raise RuntimeError(f"{alt_flag_arg} must change exactly the timing bit in each part header")

    # (a) Same-second restore and flip
    info_restored = build_project(root, test_proj, keep_includes=True, clean=False, jobs=4)
    if info_restored["rom_sha256"] != orig_rom_sha:
        raise RuntimeError("Same-second flag invalidation (restore) did not restore original ROM!")
    info_alt = build_project(
        root, test_proj, keep_includes=True, clean=False, jobs=4,
        extra_make_args=[alt_flag_arg],
    )
    if info_alt["rom_sha256"] != clean_alt_sha:
        raise RuntimeError("Same-second flag invalidation (switch) did not match clean alternate ROM!")
    # Restore to default before partial-build test
    info_restored = build_project(root, test_proj, keep_includes=True, clean=False, jobs=4)
    if info_restored["rom_sha256"] != orig_rom_sha:
        raise RuntimeError("Failed to restore default ROM before partial-build test!")
    report["same_second_flag_invalidation"] = "ok"

    # (b) Partial target rebuild (main.o only) with alt flags followed by full build in same second!
    res_part = subprocess.run(
        ["make", "-j4", "-o", "song.inc", "-o", "song2.inc", "main.o", alt_flag_arg],
        cwd=pdir, capture_output=True, text=True,
    )
    if res_part.returncode != 0:
        raise RuntimeError(f"Partial main.o build failed: {res_part.stderr}")
    res_q_mid = subprocess.run(
        ["make", "-q", "-o", "song.inc", "-o", "song2.inc", alt_flag_arg],
        cwd=pdir, capture_output=True, text=True,
    )
    if res_q_mid.returncode != 1:
        raise RuntimeError(
            f"After partial main.o flag change, make -q {alt_flag_arg} reported up-to-date (rc={res_q_mid.returncode})!"
        )
    info_after_part = build_project(
        root, test_proj, keep_includes=True, clean=False, jobs=4,
        extra_make_args=[alt_flag_arg],
    )
    if info_after_part["rom_sha256"] != clean_alt_sha:
        raise RuntimeError(
            f"Full build after partial main.o flag change retained stale ROM: "
            f"{info_after_part['rom_sha256']} != {clean_alt_sha}"
        )
    res_q_done = subprocess.run(
        ["make", "-q", "-o", "song.inc", "-o", "song2.inc", alt_flag_arg],
        cwd=pdir, capture_output=True, text=True,
    )
    if res_q_done.returncode != 0:
        raise RuntimeError(f"Full build after partial rebuild still not up-to-date: rc={res_q_done.returncode}")
    report["partial_flag_change_rebuilds_correctly"] = "ok"

    # (c) Failed flag-change build followed by clean retry back to default
    res_fail = subprocess.run(
        ["make", "-o", "song.inc", "-o", "song2.inc", "XASM=false"],
        cwd=pdir, capture_output=True, text=True,
    )
    if res_fail.returncode == 0:
        raise RuntimeError("Simulated failing build with XASM=false unexpectedly succeeded!")
    res_q_retry = subprocess.run(
        ["make", "-q", "-o", "song.inc", "-o", "song2.inc"],
        cwd=pdir, capture_output=True, text=True,
    )
    if res_q_retry.returncode != 1:
        raise RuntimeError("After failed build, make -q with default flags should still report out-of-date!")
    info_retry = build_project(root, test_proj, keep_includes=True, clean=False, jobs=4)
    if info_retry["rom_sha256"] != orig_rom_sha:
        raise RuntimeError("Retry after failed build did not reproduce default ROM!")
    report["failed_build_retry_rebuilds_correctly"] = "ok"

    # 7) Is It Scary packchr.nam-only deletion must cleanly regenerate under make -j4
    if "is-it-scary" in projects:
        iis_dir = os.path.join(root, "music", "is-it-scary")
        iis_orig_sha = xorobj2.resolve_project(iis_dir)["rom_sha256"]
        os.remove(os.path.join(iis_dir, "packchr.nam"))
        iis_rebuilt = build_project(root, "is-it-scary", keep_includes=True, clean=False, jobs=4)
        if not os.path.isfile(os.path.join(iis_dir, "packchr.nam")):
            raise RuntimeError("is-it-scary did not regenerate deleted packchr.nam!")
        if iis_rebuilt["rom_sha256"] != iis_orig_sha:
            raise RuntimeError("is-it-scary ROM hash changed after packchr.nam recovery!")
        report["is_it_scary_packchr_nam_recovery"] = "ok"

    # 8) Failed xm2nes conversion via Makefile must preserve the last good song*.inc intact
    with tempfile.TemporaryDirectory(prefix="conv_fail_") as td:
        fake_bin = os.path.join(td, "bin")
        os.makedirs(fake_bin)
        fake_xm2nes = os.path.join(fake_bin, "xm2nes")
        with open(fake_xm2nes, "w", encoding="utf-8") as f:
            f.write("#!/bin/sh\necho 'simulated conversion failure' >&2\nexit 1\n")
        os.chmod(fake_xm2nes, 0o755)

        sim_root = os.path.join(td, "repo")
        shutil.copytree(os.path.join(root, "lib"), os.path.join(sim_root, "lib"))
        shutil.copytree(os.path.join(root, "music", "wishmaster"), os.path.join(sim_root, "music", "wishmaster"))
        wdir = os.path.join(sim_root, "music", "wishmaster")
        inc2 = os.path.join(wdir, "song2.inc")
        good_bytes = open(inc2, "rb").read()
        env = os.environ.copy()
        env["PATH"] = fake_bin + os.pathsep + env.get("PATH", "")
        res = subprocess.run(["make", "-B", "song2.inc"], cwd=wdir, env=env, capture_output=True, text=True)
        if res.returncode == 0:
            raise RuntimeError("Expected simulated failing xm2nes to fail make -B song2.inc!")
        if not os.path.isfile(inc2) or open(inc2, "rb").read() != good_bytes:
            raise RuntimeError("Failed conversion destroyed or corrupted existing song2.inc!")
        leftovers = [fn for fn in os.listdir(wdir) if ".tmp." in fn]
        if leftovers:
            raise RuntimeError(f"Failed conversion left temp files behind: {leftovers}")
    report["conversion_failure_preserves_include"] = "ok"

    # 9) Clean builds (verify_sound clean=True and make clean-build) must remove real stale
    #    target stamps while preserving unrelated hidden *.flags / *.flags.tmp files.
    #    Run strictly in a disposable temporary copy so caller files are never touched!
    mjt_src = os.path.join(root, "music", "mega-jean-trooper")
    if os.path.isdir(mjt_src):
        with tempfile.TemporaryDirectory(prefix="clean_pres_") as td:
            sim_root = os.path.join(td, "repo")
            shutil.copytree(os.path.join(root, "lib"), os.path.join(sim_root, "lib"))
            shutil.copytree(mjt_src, os.path.join(sim_root, "music", "mega-jean-trooper"))
            mjt_dir = os.path.join(sim_root, "music", "mega-jean-trooper")
            unrelated_a = os.path.join(mjt_dir, ".local.flags")
            unrelated_b = os.path.join(mjt_dir, ".other.flags.tmp")
            stale_real = os.path.join(mjt_dir, ".tonal.o.flags")
            bytes_a = b"keep local sentinel\n"
            bytes_b = b"keep other tmp sentinel\n"
            with open(unrelated_a, "wb") as f:
                f.write(bytes_a)
            with open(unrelated_b, "wb") as f:
                f.write(bytes_b)
            with open(stale_real, "w", encoding="utf-8") as f:
                f.write("flags:STALE_SENTINEL\n")

            inc1_before = sha256_file(os.path.join(mjt_dir, "song.inc"))
            inc2_before = sha256_file(os.path.join(mjt_dir, "song2.inc"))

            # (a) verify_sound build_project(clean=True) (used by capture --build --clean)
            build_project(sim_root, "mega-jean-trooper", keep_includes=True, clean=True, jobs=4)
            if not (os.path.isfile(unrelated_a) and open(unrelated_a, "rb").read() == bytes_a):
                raise RuntimeError("build_project(clean=True) deleted or modified .local.flags!")
            if not (os.path.isfile(unrelated_b) and open(unrelated_b, "rb").read() == bytes_b):
                raise RuntimeError("build_project(clean=True) deleted or modified .other.flags.tmp!")
            if open(stale_real, encoding="utf-8").read().strip() == "flags:STALE_SENTINEL":
                raise RuntimeError("build_project(clean=True) did not replace stale .tonal.o.flags!")

            # (b) make clean-build target must delete real target stamps & preserve unrelated files + song*.inc
            res_cb = subprocess.run(["make", "clean-build"], cwd=mjt_dir, capture_output=True, text=True)
            if res_cb.returncode != 0:
                raise RuntimeError(f"make clean-build failed: {res_cb.stderr}")
            if os.path.exists(stale_real):
                raise RuntimeError("make clean-build did not remove .tonal.o.flags!")
            if not (os.path.isfile(unrelated_a) and open(unrelated_a, "rb").read() == bytes_a):
                raise RuntimeError("make clean-build deleted or modified .local.flags!")
            if not (os.path.isfile(unrelated_b) and open(unrelated_b, "rb").read() == bytes_b):
                raise RuntimeError("make clean-build deleted or modified .other.flags.tmp!")
            if sha256_file(os.path.join(mjt_dir, "song.inc")) != inc1_before or sha256_file(os.path.join(mjt_dir, "song2.inc")) != inc2_before:
                raise RuntimeError("make clean-build modified song*.inc!")
        report["clean_preserves_unrelated_hidden_files"] = "ok"

    # 10) Verify Make rejects stale local shadow directories and a local song table
    #     even when BASESRCDIR is unset.
    with tempfile.TemporaryDirectory(prefix="shadow_guard_") as td:
        sim_root = os.path.join(td, "repo")
        shutil.copytree(os.path.join(root, "lib"), os.path.join(sim_root, "lib"))
        shutil.copytree(
            os.path.join(root, "music", test_proj),
            os.path.join(sim_root, "music", test_proj),
        )
        sdir = os.path.join(sim_root, "music", test_proj)
        for rel in (("src", "common"), ("common",), ("src", "sound"), ("sound",)):
            target_dir = os.path.join(sdir, *rel)
            os.makedirs(target_dir, exist_ok=True)
            res = subprocess.run(
                ["make", "-n", "-o", "song.inc", "-o", "song2.inc"],
                cwd=sdir, capture_output=True, text=True,
            )
            shutil.rmtree(target_dir)
            if len(rel) > 1:
                parent_dir = os.path.join(sdir, rel[0])
                if os.path.isdir(parent_dir) and not os.listdir(parent_dir):
                    os.rmdir(parent_dir)
            if res.returncode == 0 or "shadow" not in res.stderr:
                raise RuntimeError(
                    f"Make did not reject local shadow directory {'/'.join(rel)}: "
                    f"rc={res.returncode}, stderr={res.stderr!r}"
                )
        shutil.copyfile(
            os.path.join(sim_root, "lib", "nes", "sound", "songtable.asm"),
            os.path.join(sdir, "songtable.asm"),
        )
        for goals in ([], ["nsf"]):
            res = subprocess.run(["make", "-n", *goals], cwd=sdir, capture_output=True, text=True)
            if res.returncode == 0 or "shadow" not in res.stderr or "songtable.asm" not in res.stderr:
                raise RuntimeError(f"Make did not reject a local songtable.asm for {goals or ['default']}")
    report["local_shadow_rejected"] = "ok"

    return report


def _git_provenance(root: str) -> dict:
    prov: Dict[str, Any] = {"git_rev": None, "git_dirty": None}
    r = subprocess.run(["git", "-C", root, "rev-parse", "HEAD"], capture_output=True, text=True)
    if r.returncode == 0:
        prov["git_rev"] = r.stdout.strip()
        st = subprocess.run(["git", "-C", root, "status", "--porcelain"], capture_output=True, text=True)
        prov["git_dirty"] = bool(st.stdout.strip()) if st.returncode == 0 else None
    return prov


def _validate_overwritable_capture_dir(out_abs: str, requested_projects: List[str]) -> None:
    """Verify that out_abs is strictly a recognized verifier capture directory with
    no unrecognized files and no unselected projects that would be discarded."""
    summary_p = os.path.join(out_abs, "summary.json")
    if not os.path.isfile(summary_p):
        raise RuntimeError(
            f"Refusing to overwrite {out_abs}: missing summary.json"
        )
    try:
        with open(summary_p, "r", encoding="utf-8") as f:
            existing = json.load(f)
    except Exception as exc:
        raise RuntimeError(
            f"Refusing to overwrite {out_abs}: invalid summary.json ({exc})"
        ) from exc

    if not isinstance(existing, dict):
        raise RuntimeError(f"Refusing to overwrite {out_abs}: summary.json is not an object")
    fmt = existing.get("format")
    if fmt is not None and fmt != "nesdev-sound-capture-v1":
        raise RuntimeError(f"Refusing to overwrite {out_abs}: unrecognized capture format {fmt!r}")
    if not isinstance(existing.get("root"), str) or not isinstance(existing.get("tools"), dict):
        raise RuntimeError(
            f"Refusing to overwrite {out_abs}: summary.json is missing required capture metadata"
        )
    projs_dict = existing.get("projects")
    if not isinstance(projs_dict, dict) or not projs_dict:
        raise RuntimeError(
            f"Refusing to overwrite {out_abs}: summary.json has no valid projects map"
        )

    existing_projs = set(projs_dict.keys())
    if not existing_projs.issubset(set(PROJECTS)):
        raise RuntimeError(
            f"Refusing to overwrite {out_abs}: unrecognized project entries in summary.json"
        )
    missing_selected = sorted(existing_projs - set(requested_projects))
    if missing_selected:
        raise RuntimeError(
            f"Refusing to overwrite {out_abs}: capture contains unselected projects "
            f"{', '.join(missing_selected)} that would be discarded"
        )

    # Enumerate exact set of files owned by this capture and reject any unrecognized entries.
    expected_top = {"summary.json"}
    expected_traces = set()
    expected_wavs = set()
    for p, ent in projs_dict.items():
        if not isinstance(ent, dict) or ent.get("project") != p:
            raise RuntimeError(f"Refusing to overwrite {out_abs}: malformed entry for {p}")
        trel = ent.get("trace_rel")
        if trel != f"traces/{p}.csv.gz" or not os.path.isfile(os.path.join(out_abs, trel)):
            raise RuntimeError(f"Refusing to overwrite {out_abs}: invalid or missing trace for {p}")
        expected_top.add("traces")
        expected_traces.add(f"{p}.csv.gz")
        wrel = ent.get("wav_rel")
        if wrel is not None:
            if wrel != f"wav/{p}.wav" or not os.path.isfile(os.path.join(out_abs, wrel)):
                raise RuntimeError(f"Refusing to overwrite {out_abs}: invalid or missing WAV for {p}")
            expected_top.add("wav")
            expected_wavs.add(f"{p}.wav")

    actual_top = set(os.listdir(out_abs))
    extra_top = sorted(actual_top - expected_top)
    if extra_top:
        raise RuntimeError(
            f"Refusing to overwrite {out_abs}: unrecognized entries present: {', '.join(extra_top)}"
        )
    if "traces" in actual_top:
        tdir = os.path.join(out_abs, "traces")
        if not os.path.isdir(tdir) or set(os.listdir(tdir)) != expected_traces:
            raise RuntimeError(f"Refusing to overwrite {out_abs}: unrecognized entries in traces/")
    if "wav" in actual_top:
        wdir = os.path.join(out_abs, "wav")
        if not os.path.isdir(wdir) or set(os.listdir(wdir)) != expected_wavs:
            raise RuntimeError(f"Refusing to overwrite {out_abs}: unrecognized entries in wav/")


def cmd_capture(args: argparse.Namespace) -> None:
    tools = collect_tool_hashes(args.fceux)
    projects = _resolve_rom_projects(args.projects)
    out_abs = os.path.abspath(args.out)

    # Reject non-empty destinations by default; require explicit --overwrite and full capture verification.
    authorized_overwrite_id: Optional[Tuple[int, int]] = None
    if os.path.exists(out_abs):
        if not os.path.isdir(out_abs):
            raise RuntimeError(f"Capture destination exists and is not a directory: {out_abs}")
        existing_items = os.listdir(out_abs)
        if existing_items:
            if not args.overwrite:
                raise RuntimeError(
                    f"Refusing to overwrite non-empty capture destination: {out_abs} "
                    f"(use a new directory or pass --overwrite to replace an existing capture)"
                )
            _validate_overwritable_capture_dir(out_abs, projects)
            st = os.stat(out_abs)
            authorized_overwrite_id = (st.st_dev, st.st_ino)

    if args.build:
        for proj in projects:
            build_project(
                args.root,
                proj,
                keep_includes=not args.regen,
                clean=args.clean,
                jobs=args.make_jobs,
                extra_make_args=args.make_arg or [],
            )

    parent_dir = os.path.dirname(out_abs)
    os.makedirs(parent_dir, exist_ok=True)
    stage_dir = tempfile.mkdtemp(prefix=".capture_stage_", dir=parent_dir)
    try:
        results: Dict[str, dict] = {}
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = {
                ex.submit(
                    capture_project, args.root, proj, stage_dir, args.fceux, not args.no_wav
                ): proj
                for proj in projects
            }
            for fut in concurrent.futures.as_completed(futs):
                proj = futs[fut]
                res = fut.result()
                results[proj] = res
                print(
                    f"CAPTURED {proj:24s} frames={res['frames']:5d} "
                    f"rom={res['rom_sha256'][:12]} apu={res['ordered_apu_sha256'][:12]} "
                    f"pcm={(res['pcm_s16le_sha256'] or '-')[:12]} "
                    f"dmc={res['dmc_total_starts']:4d} nmi_max={res['max_nmi_cycles']:5d} "
                    f"gap={res['layout']['first_free_gap']}B"
                )

        summary = {
            "format": "nesdev-sound-capture-v1",
            "root": os.path.abspath(args.root),
            **_git_provenance(args.root),
            "make_args": args.make_arg or [],
            "no_wav": bool(args.no_wav),
            "tools": tools,
            "projects": {p: results[p] for p in projects},
        }
        with open(os.path.join(stage_dir, "summary.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)

        # Atomic TOCTOU-safe publication:
        # - Fresh/empty destinations publish directly via os.rename (atomically fails
        #   with ENOTEMPTY/EEXIST/ENOTDIR if unrelated files appeared mid-capture).
        # - Authorized --overwrite verifies directory identity, moves aside to a private
        #   backup, re-validates the moved directory before deleting anything, and restores
        #   (or preserves and reports) the backup if anything unexpected appeared.
        if authorized_overwrite_id is None:
            try:
                os.rename(stage_dir, out_abs)
            except OSError as exc:
                raise RuntimeError(
                    f"Refusing to overwrite capture destination that became occupied during capture: "
                    f"{out_abs} ({exc})"
                ) from None
        else:
            if not os.path.exists(out_abs):
                try:
                    os.rename(stage_dir, out_abs)
                except OSError as exc:
                    raise RuntimeError(
                        f"Refusing to overwrite capture destination that became occupied during capture: "
                        f"{out_abs} ({exc})"
                    ) from None
            else:
                cur_st = os.stat(out_abs)
                if (cur_st.st_dev, cur_st.st_ino) != authorized_overwrite_id:
                    raise RuntimeError(
                        f"Refusing to overwrite {out_abs}: destination directory identity changed during capture"
                    )
                backup_dir = tempfile.mkdtemp(prefix=".capture_old_", dir=parent_dir)
                os.rmdir(backup_dir)
                os.rename(out_abs, backup_dir)
                # Re-validate the private moved directory before deleting a single byte!
                try:
                    _validate_overwritable_capture_dir(backup_dir, projects)
                except Exception as exc:
                    try:
                        os.rename(backup_dir, out_abs)
                        restored = True
                    except OSError:
                        restored = False
                    if restored:
                        raise RuntimeError(
                            f"Capture destination changed during capture and was restored untouched: {exc}"
                        ) from None
                    raise RuntimeError(
                        f"Capture destination changed during capture; original contents preserved at "
                        f"{backup_dir}: {exc}"
                    ) from None

                try:
                    os.rename(stage_dir, out_abs)
                except OSError as exc:
                    try:
                        os.rename(backup_dir, out_abs)
                        restored = True
                    except OSError:
                        restored = False
                    if restored:
                        raise RuntimeError(
                            f"Refusing to overwrite capture destination that became occupied during publish: "
                            f"{out_abs} ({exc})"
                        ) from None
                    raise RuntimeError(
                        f"Publish failed because {out_abs} became occupied ({exc}); "
                        f"previous capture preserved at {backup_dir}"
                    ) from None

                shutil.rmtree(backup_dir, ignore_errors=True)
    finally:
        if os.path.exists(stage_dir):
            shutil.rmtree(stage_dir, ignore_errors=True)


def cmd_build_reference(args: argparse.Namespace) -> None:
    projects = _resolve_rom_projects(args.projects) if args.projects else list(ORIGINAL_NINE)
    tools = collect_tool_hashes(args.fceux)
    results = export_and_build_reference(
        args.repo, args.ref, args.out, projects, args.linked_images_csv, tools=tools
    )
    for proj in projects:
        info = results[proj]
        print(
            f"REF OK {proj:24s} {info['rom_name']:24s} {info['rom_size']:6d}B "
            f"{info['rom_sha256']} gap={info['pads'][0]['gap_bytes']}B"
        )


def cmd_check_ref(args: argparse.Namespace) -> None:
    """Verify a reference capture against linked-images.csv, fingerprints.csv, and songs.csv."""
    with open(os.path.join(args.capture, "summary.json"), "r", encoding="utf-8") as f:
        cap = json.load(f)

    linked_csv = os.path.join(args.plan_dir, "linked-images.csv")
    fp_csv = os.path.join(args.orig_dir, "evidence", "fingerprints.csv")
    if not os.path.isfile(fp_csv):
        fp_csv = os.path.join(args.orig_dir, "fingerprints.csv")
    songs_csv = os.path.join(args.orig_dir, "evidence", "songs.csv")
    if not os.path.isfile(songs_csv):
        songs_csv = os.path.join(args.orig_dir, "songs.csv")

    with open(linked_csv, "r", encoding="utf-8") as f:
        linked = {r["project"]: r for r in csv.DictReader(f)}
    with open(fp_csv, "r", encoding="utf-8") as f:
        fps = {r["project"]: r for r in csv.DictReader(f) if r.get("scope", "main") == "main"}
    with open(songs_csv, "r", encoding="utf-8") as f:
        songs_by_proj: Dict[str, List[dict]] = {}
        for r in csv.DictReader(f):
            if r.get("scope", "main") == "main":
                songs_by_proj.setdefault(r["project"], []).append(r)

    failures = []
    for proj in ORIGINAL_NINE:
        if proj not in cap["projects"]:
            failures.append(f"{proj}: missing from capture summary")
            continue
        ent = cap["projects"][proj]
        # Recompute and verify trace & WAV directly on disk
        validate_capture_entry(args.capture, ent, "reference", require_wav=True)

        l_exp = linked[proj]
        f_exp = fps[proj]
        s_exp = sorted(songs_by_proj[proj], key=lambda r: int(r["song_id"]))

        errs = []
        if ent["rom_name"] != l_exp["linked_rom"] or ent["rom_size"] != int(l_exp["rom_bytes"]):
            errs.append(f"rom name/size {ent['rom_name']}/{ent['rom_size']} != {l_exp['linked_rom']}/{l_exp['rom_bytes']}")
        if ent["rom_sha256"] != l_exp["baseline_sha256"] or ent["rom_sha256"] != f_exp["rom_sha256"]:
            errs.append(f"rom_sha256 {ent['rom_sha256']} != expected")
        if ent["ordered_apu_sha256"] != f_exp["ordered_apu_sha256"]:
            errs.append(f"ordered_apu_sha256 {ent['ordered_apu_sha256']} != {f_exp['ordered_apu_sha256']}")
        if ent["pcm_s16le_sha256"] != f_exp["pcm_s16le_sha256"]:
            errs.append(f"pcm_s16le_sha256 {ent['pcm_s16le_sha256']} != {f_exp['pcm_s16le_sha256']}")
        if ent["frames"] != int(f_exp["frames"]) or ent["samples"] != int(f_exp["samples"]):
            errs.append(f"frames/samples {ent['frames']}/{ent['samples']} != {f_exp['frames']}/{f_exp['samples']}")
        if len(ent["passes"]) != len(s_exp):
            errs.append(f"pass count {len(ent['passes'])} != {len(s_exp)}")
        else:
            for p_act, p_exp in zip(ent["passes"], s_exp):
                for fld in ("song_id", "first_frame", "last_frame", "frames", "dmc_starts"):
                    if p_act[fld] != int(p_exp[fld]):
                        errs.append(f"song {p_exp['song_id']} {fld}: {p_act[fld]} != {p_exp[fld]}")

        if errs:
            failures.append(f"{proj}: {'; '.join(errs)}")
            print(f"FAIL  {proj:24s} {'; '.join(errs)}")
        else:
            print(
                f"OK    {proj:24s} rom={ent['rom_sha256'][:12]} apu={ent['ordered_apu_sha256'][:12]} "
                f"pcm={ent['pcm_s16le_sha256'][:12]} songs={len(ent['passes'])}"
            )

    if failures:
        raise SystemExit(f"Reference verification failed ({len(failures)} project(s)):\n" + "\n".join(failures))
    print("CHECK-REF PASSED: 9/9 ROMs, APU traces, WAV PCMs, and 11/11 songs match reference packets!")


def cmd_compare(args: argparse.Namespace) -> None:
    with open(os.path.join(args.ref, "summary.json"), "r", encoding="utf-8") as f:
        ref_sum = json.load(f)
    with open(os.path.join(args.cand, "summary.json"), "r", encoding="utf-8") as f:
        cand_sum = json.load(f)

    projects = _resolve_rom_projects(args.projects)
    # Fail on skipped songs/projects when comparing full suite
    for p in projects:
        if p not in ref_sum["projects"]:
            raise RuntimeError(f"Missing project {p} in reference summary")
        if p not in cand_sum["projects"]:
            raise RuntimeError(f"Missing project {p} in candidate summary")

    require_wav = args.mode in ("exact-rom", "exact-audio")
    diffs = {}
    failures = []
    for p in projects:
        r = compare_project_captures(
            args.ref, args.cand, ref_sum["projects"][p], cand_sum["projects"][p],
            wav_out_dir=args.wav_out,
            require_wav=require_wav,
        )
        diffs[p] = r
        status = "MATCH"
        if args.mode == "exact-rom":
            if not (
                r["rom_exact"] and r["ordered_apu_exact"] and r["pcm_exact"]
                and r["state_exact"] and r["dmc_exact"] and r["passes_match"]
                and r["frames_match"] and r["dmc_placement_same"]
            ):
                status = "FAIL"
                failures.append(p)
        elif args.mode == "exact-audio":
            if not (
                r["ordered_apu_exact"] and r["pcm_exact"] and r["state_exact"]
                and r["dmc_exact"] and r["cycle_exact"] and r["passes_match"]
                and r["frames_match"] and r["dmc_placement_same"]
            ):
                status = "FAIL"
                failures.append(p)
        elif args.mode == "exact-registers":
            if not (
                r["ordered_apu_exact"] and r["state_exact"] and r["dmc_exact"]
                and r["passes_match"] and r["frames_match"] and r["dmc_placement_same"]
            ):
                status = "FAIL"
                failures.append(p)
        else:
            if not (r["ordered_apu_exact"] and r["pcm_exact"]):
                status = "DIFF"

        print(
            f"{status:5s} {p:24s} rom={'=' if r['rom_exact'] else '!'} "
            f"state={'=' if r['state_exact'] else str(r['state_diff_frames'])} "
            f"apu={'=' if r['ordered_apu_exact'] else str(r['reg_diff_frames'])} "
            f"cyc={'=' if r['cycle_exact'] else str(r['cycle_only_diff_frames'])} "
            f"dmc={'=' if r['dmc_exact'] else '!'} "
            f"pcm={'=' if r['pcm_exact'] else '!'} "
            f"gap={r['ref_first_gap']}->{r['cand_first_gap']}B "
            f"nmi={r['ref_max_nmi_cycles']}->{r['cand_max_nmi_cycles']}"
        )
        if r["first_reg_diff"]:
            print(f"      first_reg_diff: {r['first_reg_diff']}")
        if r["first_state_diff"] and r["first_state_diff"] != r["first_reg_diff"]:
            print(f"      first_state_diff: {r['first_state_diff']}")
        if r["first_dmc_diff"]:
            print(f"      first_dmc_diff: {r['first_dmc_diff']}")

    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(diffs, f, indent=2)

    if failures:
        raise SystemExit(f"Comparison failed in mode {args.mode} for: {', '.join(failures)}")


def cmd_test_mixer_reset(args: argparse.Namespace) -> None:
    projects = _resolve_rom_projects(args.projects)
    res = run_mixer_reset_test(
        args.root, projects, args.fceux, args.mixer_memory_csv, args.expect_fail
    )
    for p, r in res.items():
        print(
            f"{'PASS' if r['passed'] else 'FAIL'} {p:24s} stride={r['stride']} "
            f"mixer={r['mixer_addr']}({r['mixer_size']}B) guards={r['guards_ok']} diffs={r['diff_count']}"
        )
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)


def cmd_test_controls(args: argparse.Namespace) -> None:
    projects = _resolve_rom_projects(args.projects)
    if "mega-jean-trooper" in projects:
        check_rom_start_delay(args.root, args.fceux)
        print("PASS ROM boot delay, controller polls and independent NSF builds (30/0/1/255)")
    res = run_controls_and_callbacks_test(args.root, projects, args.fceux)
    for p, r in res.items():
        extra = ""
        if r["dmc"]:
            extra += f" dmc_mute=OK({r['dmc']['unmuted_starts']}/{r['dmc']['muted_starts']}/{r['dmc']['resumed_starts']})"
        if r["switch"]:
            extra += f" sw1={r['switch']['sw1_frame']} sw2={r['switch']['sw2_frame']}"
        if r["star_cb"] > 0:
            extra += f" note_cb={r['star_cb']}"
        if p == "live-and-learn":
            extra += f" star_spawn={r['star_spawn']}"
        btn_n = len(r["buttons"])
        pause_s = "OK" if r["st_paused_toggle"] >= 0 else "n/a"
        print(f"PASS {p:28s} buttons={btn_n}/{btn_n} pause_bit={pause_s}{extra}")
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)


def cmd_test_negative(args: argparse.Namespace) -> None:
    res = run_negative_controls(args.capture, args.repo, fceux=args.fceux)
    for k, v in res.items():
        print(f"DETECTED {k:28s}: {v}")
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=2)


def cmd_test_hygiene(args: argparse.Namespace) -> None:
    projects = _resolve_rom_projects(args.projects)
    res = run_build_hygiene_test(args.root, projects)
    print(json.dumps(res, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser(description="Shared NES sound engine verifier")
    ap.add_argument("--fceux", default=DEFAULT_FCEUX, help="Path to WAV-enabled FCEUX binary")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("build-reference", help="Export and build pinned reference ROMs")
    p.add_argument("--repo", required=True)
    p.add_argument("--ref", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--projects", default=None)
    p.add_argument("--linked-images-csv", default=None)
    p.set_defaults(func=cmd_build_reference)

    p = sub.add_parser("capture", help="Capture traces, WAVs, DMC, NMI, and layout for projects")
    p.add_argument("--root", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--projects", default=None)
    p.add_argument("--build", action="store_true")
    p.add_argument("--clean", action="store_true")
    p.add_argument("--regen", action="store_true")
    p.add_argument("--no-wav", action="store_true")
    p.add_argument("--overwrite", action="store_true", help="Explicitly replace a verified existing capture directory")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--make-jobs", type=int, default=4)
    p.add_argument("--make-arg", action="append", default=[])
    p.set_defaults(func=cmd_capture)

    p = sub.add_parser("compare", help="Compare candidate capture against reference capture")
    p.add_argument("--ref", required=True)
    p.add_argument("--cand", required=True)
    p.add_argument("--projects", default=None)
    p.add_argument("--mode", choices=("exact-rom", "exact-audio", "exact-registers", "report-diff"), default="exact-audio")
    p.add_argument("--wav-out", default=None)
    p.add_argument("--json-out", default=None)
    p.set_defaults(func=cmd_compare)

    p = sub.add_parser("test-mixer-reset", help="Run $A5 RAM-fill mixer_reset verification")
    p.add_argument("--root", required=True)
    p.add_argument("--projects", default=None)
    p.add_argument("--mixer-memory-csv", default=None)
    p.add_argument("--expect-fail", action="store_true")
    p.add_argument("--json-out", default=None)
    p.set_defaults(func=cmd_test_mixer_reset)

    p = sub.add_parser("test-controls", help="Run controller mute, pause-bit, callback, and handoff checks")
    p.add_argument("--root", required=True)
    p.add_argument("--projects", default=None)
    p.add_argument("--json-out", default=None)
    p.set_defaults(func=cmd_test_controls)

    p = sub.add_parser("check-ref", help="Verify capture against linked-images.csv, fingerprints.csv, and songs.csv")
    p.add_argument("--capture", required=True)
    p.add_argument("--plan-dir", required=True)
    p.add_argument("--orig-dir", required=True)
    p.set_defaults(func=cmd_check_ref)

    p = sub.add_parser("test-negative-controls", help="Demonstrate CLI detection of shifts, missing samples/WAVs, dropped songs, bad refs")
    p.add_argument("--capture", required=True)
    p.add_argument("--repo", default=None)
    p.add_argument("--json-out", default=None)
    p.set_defaults(func=cmd_test_negative)

    p = sub.add_parser("test-build-hygiene", help="Verify fresh, incremental, concurrent, header & flag invalidation")
    p.add_argument("--root", required=True)
    p.add_argument("--projects", default=None)
    p.set_defaults(func=cmd_test_hygiene)

    args = ap.parse_args()
    try:
        args.func(args)
    except RuntimeError as exc:
        raise SystemExit(f"error: {exc}") from None


if __name__ == "__main__":
    main()
