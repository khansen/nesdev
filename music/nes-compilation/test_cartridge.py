#!/usr/bin/env python3
"""Trace the actual MMC3 cartridge and compare each pilot to its standalone NSF."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import tempfile

import cartridge
import pack
from packing import PAGE
import standalone
import test_nsf
import verify_sound

PILOTS = ("candy-shop", "live-and-learn", "fade-into-a-dark-nes", "sweet-child-o-mine",
          "legend-of-the-black-shawarma", "mr-brownstone", "help", "deadlock",
          "wishmaster", "mega-jean-trooper")


def compiled():
    report = json.loads((pack.OUT / pack.REPORT).read_text())
    rom = (pack.OUT / cartridge.ROM).read_bytes()
    expected, info = cartridge.build((pack.OUT / pack.IMAGE).read_bytes(), report)
    if rom != expected:
        raise ValueError("rebuild the cartridge before running playback tests")
    return rom, info, report


def run_lua(work, rom, info, name, setup, fceux):
    path = work / "test.nes"
    path.write_bytes(rom)
    syms = ",".join(f"{k}={v}" for k, v in info["syms"].items())
    script = (f"local dir={str(work)!r}\nlocal s={{{syms}}}\n" + setup + "\n" +
              (cartridge.HERE / name).read_text())
    res = verify_sound.run_fceux(fceux, str(path), script, timeout=300)
    if "Lua thread bombed" in res.stderr:
        raise RuntimeError(res.stderr[-600:])
    lines = (work / "trace").read_text().splitlines()
    if not lines or not lines[-1].startswith("done "):
        raise ValueError(f"incomplete {name} trace: {lines[-2:]} {res.stderr[-300:]}")
    return lines


def trace(rom, info, report, entry, count, fceux):
    pc = info["syms"]["fetch_pattern_byte"]
    offset = 16 + cartridge.FIXED + pc - 0x8000
    n = standalone.xorobj2.OP_LEN[rom[offset]]
    if rom[offset+n] != 0xB1:
        raise ValueError("expected LDA (pattern),Y")
    ranges = report["banks"][entry["bank"]]["ranges"]
    end = max((r["offset"]+r["size"] for r in ranges if r["kind"] == "sample"), default=0)
    lua = f"""
local choice, bank, limit = {entry['index']+1}, {entry['bank']}, {count}
local after_read, zp, sample_end = {pc+n+2}, {rom[offset+n+1]}, {end}
"""
    with tempfile.TemporaryDirectory(prefix="mmc3-playback-") as td:
        return run_lua(Path(td), rom, info, "pilot.lua", lua, fceux)


def compare(rom, entry, lines, reference, samples):
    peak, vblank, stack, reads, switches, starts, dma = map(int, lines[-1].split()[1:])
    if not (0 < peak < 29780 and 0 < vblank < 2200 and 0 < stack < 64 and reads and switches):
        raise ValueError(f"frame or mapper budget: {lines[-1]}")
    if starts and not dma:
        raise ValueError("did not observe any DMC DMA")
    ticks = 0
    events = []
    parts = []
    transitions = []
    for line in lines[:-1]:
        cmd, num, *args = line.split()
        if cmd == "sample":
            number, bank = map(int, args)
            if int(num) != ticks + 1 or bank != entry["bank"] or not 0 <= number < len(samples):
                raise ValueError(f"bad launch: {line}")
            events.append(number)
        elif cmd == "part":
            part, mask, volume, countdown = map(int, args)
            if mask or volume != 240 or countdown != max(0, entry["ticks"] - int(num)):
                raise ValueError(f"transport reset at {line}")
            parts.append(part)
            transitions.append(int(num))
        elif cmd == "tick":
            if int(num) != ticks+1:
                raise ValueError(f"non-contiguous playback at {num}")
            # Match each $4012 to its original sample index and all its bytes.
            # All other registers, including $4010, $4011 and $4013, must be exact.
            for i, write in enumerate(args):
                if write.startswith("4012="):
                    if not events:
                        raise ValueError(f"unmatched DMC address at tick {num}")
                    sample = samples[events.pop(0)]
                    address = int(write[5:], 16) * 64
                    at = 16 + entry["bank"]*PAGE + address
                    if address + len(sample.payload) > PAGE or rom[at:at+len(sample.payload)] != sample.payload:
                        raise ValueError(f"changed DMC bytes at tick {num}")
                    args[i] = f"4012={sample.regs[2]:02X}"
            if events or args != reference[ticks]:
                raise ValueError(f"tick {num}: {args} != {reference[ticks]}")
            ticks += 1
        else:
            raise ValueError(line)
    if ticks != len(reference) or parts[:1] != [1]:
        raise ValueError("incomplete playback")
    expected = [(0, 1)]
    if len(entry["headers"]) == 2:
        passes = json.loads((standalone.SOUND / "tests/playback.json").read_text())[entry["slug"]]["passes"]
        expected.extend([(passes[0]["frames"], 2), (sum(p["frames"] for p in passes), 1)])
    if list(zip(transitions, parts)) != [p for p in expected if p[0] <= ticks]:
        raise ValueError(f"wrong handoff: {parts} at {transitions}")
    return dict(ticks=ticks, parts=parts, peak_nmi=peak, vblank=vblank, stack=stack,
                pattern_reads=reads, r7_writes=switches, starts=starts, dma_bytes=dma)


def dmc_state(path):
    """Read FCEUX's uncompressed FCSX sound fields, including the live DAC."""
    data = path.read_bytes()
    if data[:4] != b"FCSX" or data[12:16] != b"\xff"*4:
        raise ValueError("expected uncompressed FCEUX state")
    values = []
    for name, size in ((b"RWDA",1), (b"5HVD",1), (b"5HVS",1), (b"5SIZ",4)):
        key = name + size.to_bytes(4, "little")
        if data.count(key) != 1:
            raise ValueError(f"missing or ambiguous state field {name}")
        pos = data.index(key) + len(key)
        values.append(int.from_bytes(data[pos:pos+size], "little"))
    return tuple(values)


def switches(rom, info, report, fceux):
    entries = {e["slug"]:e for e in report["selections"]}
    candy, live = entries["candy-shop"], entries["live-and-learn"]
    # Seed the cache with the first track's requested bank during a dirty switch.
    first = next(b["bank"] for b in report["banks"] for r in b["ranges"]
                 if "live-and-learn/part1/0" in r.get("owners", ()))
    setup = f"""
local candy, live, limit = {candy['index']+1}, {live['index']+1}, 240
local candybank, livebank, firstbank = {candy['bank']}, {live['bank']}, {first}
"""
    results = []
    for dirty in ("false", "true"):
        with tempfile.TemporaryDirectory(prefix="mmc3-switch-") as temp:
            work = Path(temp)
            lines = run_lua(work, rom, info, "switches.lua", setup+"local dirty="+dirty, fceux)
            if dirty == "true":
                hit = dmc_state(work/"hit.fcs")
                if not hit[0] or not hit[2] or not hit[3]:
                    raise ValueError(f"expected an active DMC hit, got {hit}")
            if dmc_state(work/"clean.fcs") != (0,0,0,0):
                raise ValueError("DMC output unit or DAC is still live after the reset")
            ram = (work/"engine").read_bytes()
            if len(lines) != 241 or len(ram) != 240 * 480:
                raise ValueError("incomplete cold-start comparison")
            results.append((lines[:-1], ram))
    levels = [line.split()[1:3] for line in results[0][0]]
    if not all(any(float(row[i]) > 0 for row in levels) for i in (0, 1)):
        raise ValueError("transition test missed a sounding triangle or noise note")
    if results[0] != results[1]:
        raise ValueError("dirty switch differs from cold start in RAM, writes or TND levels")
    print(f"PASS Candy Shop (DAC {hit[0]}) to Live and Learn (DAC 0), "
          "240 ticks of matching engine RAM, APU writes and triangle/noise levels")


def controls(rom, info, report, fceux):
    medleys = [e["index"]+1 for e in report["selections"] if len(e["headers"]) == 2]
    # The sentinel shifts out on the last ROL. Inject a corrupt sample
    # immediately after its BCC falls through, before comparing the polls.
    poll = info["syms"]["poll_pad"]
    pos = 16 + 63*PAGE + poll - 0xE000
    start = rom[pos:pos+60].index(bytes.fromhex("26 f3 90 f8")) + 4
    for mode in (0, 64):
        lua = f"""
local durations = {{{",".join(str(e["ticks"]) for e in report["selections"])}}}
local titles = {{{",".join(json.dumps(e['title']) for e in report["selections"])}}}
local after_poll = {poll+start}
local count, mode = {len(report["selections"])}, {mode}
local medleys = {{{",".join(map(str, medleys))}}}
local first, second = {rom[16+53*PAGE]}, {rom[16+41*PAGE]}
"""
        with tempfile.TemporaryDirectory(prefix="mmc3-controls-") as temp:
            result = run_lua(Path(temp), rom, info, "controls.lua", lua, fceux)
            _, peak, display, handoffs = result[-1].split()
            print(f"PASS initial PRG mode {mode>>6} NMI={peak} display={display} handoffs={handoffs}")
    print("PASS both initial mappings, wrap, restart and internal mixer continuity")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--projects", help="comma-separated slugs, or all")
    ap.add_argument("--limit", type=int, help="maximum play ticks per song for a smoke test")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--fceux", default=verify_sound.DEFAULT_FCEUX)
    args = ap.parse_args()
    rom, info, report = compiled()
    entries = {e["slug"]:e for e in report["selections"]}
    chosen = args.projects.split(",") if args.projects else [k for k in PILOTS if k in entries]
    if args.limit is not None and args.limit <= 0:
        ap.error("limit must be positive")
    if args.projects == "all" or not chosen:
        chosen = list(entries)
    if not entries.keys() >= set(chosen):
        ap.error("requested song absent from this edition")
    controls(rom, info, report, args.fceux)
    if "candy-shop" in chosen:
        with tempfile.TemporaryDirectory(prefix="mmc3-samples-") as temp:
            setup = f"local choice={entries['candy-shop']['index']+1}"
            run_lua(Path(temp), rom, info, "sample-controls.lua", setup, args.fceux)
        print("PASS DMC mute, master zero, both release orders, pause and later authored hits")
    if {"candy-shop", "live-and-learn"} <= set(chosen):
        switches(rom, info, report, args.fceux)
    with tempfile.TemporaryDirectory(prefix="mmc3-sources-") as td:
        root = Path(td)
        shutil.copytree(standalone.ROOT/"lib", root/"lib")
        (root/"music").mkdir()

        def check(slug):
            entry = entries[slug]
            spec = standalone.projects.get_project(slug)
            song = standalone.build_one(root, slug, spec, entry["ticks"])
            if song.nsf_sha256 != entry["nsf_sha256"]:
                raise ValueError(f"stale input: {slug}")
            count = standalone.duration(slug, spec, {}) + 120
            if args.limit:
                count = min(count, args.limit)
            nsf = root/"music"/slug/spec["nsf"]
            ref = test_nsf.capture_nsf_playback(str(nsf), count, args.fceux, 300)["ticks"]
            lines = trace(rom, info, report, entry, count, args.fceux)
            return compare(rom, entry, lines, ref, song.samples)

        with ThreadPoolExecutor(args.workers) as pool:
            # Keep each song and its JSON together under unbuffered CI output.
            for slug, result in zip(chosen, pool.map(check, chosen)):
                print(slug, json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
