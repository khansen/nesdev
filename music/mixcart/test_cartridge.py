#!/usr/bin/env python3
"""Compare the actual MMC3 cartridge with separately linked standalone NSFs."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import shutil
import struct
import tempfile

import cartridge
import font
import pack
from packing import PAGE, R6
import readback
import standalone
import test_nsf
import verify_sound

PILOTS = ("candy-shop", "live-and-learn", "fade-into-a-dark-nes", "sweet-child-o-mine",
          "legend-of-the-black-shawarma", "mr-brownstone", "help", "deadlock",
          "wishmaster", "mega-jean-trooper", "eh-eh", "libertango",
          "love-is-a-blue-bomber", "ripe-seeds-praying-hands", "moon-magic")


def compiled():
    report = json.loads((pack.OUT / pack.REPORT).read_text())
    rom = (pack.OUT / cartridge.ROM).read_bytes()
    if "edition_date" not in report:
        raise ValueError("rebuild the cartridge to record the edition date")
    expected, info = cartridge.build((pack.OUT / pack.IMAGE).read_bytes(), report,
                                     report["auto_gap_frames"], report["edition_date"])
    if rom != expected:
        raise ValueError("rebuild the cartridge before running playback tests")
    return rom, info, report


def run_lua(work, rom, info, name, setup, fceux, timeout=300):
    path = work / "test.nes"
    path.write_bytes(rom)
    syms = ",".join(f"{k}={v}" for k, v in info["syms"].items())
    script = (f"local dir={str(work)!r}\nlocal s={{{syms}}}\n" + setup + "\n" +
              (cartridge.HERE / name).read_text())
    res = verify_sound.run_fceux(fceux, str(path), script, timeout=timeout)
    if "Lua thread bombed" in res.stderr:
        raise RuntimeError(res.stderr[-600:])
    lines = (work / "trace").read_text().splitlines()
    if not lines or not lines[-1].startswith("done "):
        raise ValueError(f"incomplete {name} trace: {lines[-2:]} {res.stderr[-300:]}")
    return lines


def expected_panel(entry):
    """Lua literal for all five credit rows, including their blank margins."""
    data = bytearray(160)
    rows = font.credit_rows(entry)
    for y, label in rows.items():
        x = (32 - len(label)) // 2
        start = (y-20) * 32 + x
        if y == min(rows):
            label = label.translate(font.CREDIT_LABEL)
        data[start:start+len(label)] = label.encode("ascii")
    return '"' + ''.join(f'\\{v:03}' for v in data) + '"'


def album(rom, info, report, fceux):
    durations = [item["ticks"] for item in report["selections"]]
    total = sum(durations)
    lua = f"local durations={{{','.join(map(str, durations))}}}\nlocal limit={total}"
    lua += f"\nlocal gap={report['auto_gap_frames']}"
    with tempfile.TemporaryDirectory(prefix="mmc3-album-") as tmp:
        lines = run_lua(Path(tmp), rom, info, "album.lua", lua, fceux,
                        timeout=max(300, total // 200))
    expected = [f"{i} {n}" for i, n in enumerate(durations, 1)]
    if lines != expected + [f"done {total}"]:
        raise ValueError("Album durations disagree with catalog")
    print(f"PASS Album: {len(durations)} selections, {total} active ticks and wrap")


def trace(rom, info, report, entry, count, fceux, fault=None):
    pc = info["syms"]["fetch_pattern_byte"]
    offset = 16 + cartridge.FIXED + pc - 0x8000
    n = standalone.xorobj2.OP_LEN[rom[offset]]
    if rom[offset+n] != 0xB1:
        raise ValueError("expected LDA (pattern),Y")
    ranges = report["banks"][entry["bank"]]["ranges"]
    end = max((r["offset"]+r["size"] for r in ranges if r["kind"] == "sample"), default=0)
    lua = f"""
local choice, bank, limit = {entry['index']+1}, {entry['bank']}, {count}
local visualizer = {entry['visualizer']}
local credits = {expected_panel(entry)}
local after_read, zp, sample_end = {pc+n+2}, {rom[offset+n+1]}, {end}
local wrong_bank, skip_second = {str(fault == "bank").lower()}, {str(fault == "part").lower()}
"""
    with tempfile.TemporaryDirectory(prefix="mmc3-playback-") as td:
        observations = Path(td) / "player.bin"
        lua += test_nsf.player_trace_lua(info["syms"], str(observations))
        lines = run_lua(Path(td), rom, info, "pilot.lua", lua, fceux)
        return lines, observations.read_bytes()


def compare_player(actual, expected, writes):
    """Each tick has 61 state bytes, a write count and 16-bit cycle offsets."""
    pos = shifted = 0
    earliest = latest = None
    for tick, row in enumerate(writes, 1):
        end = pos + 62 + len(row)*2
        if end > min(len(actual), len(expected)) or any(
                data[pos+61] != len(row) for data in (actual, expected)):
            raise ValueError(f"incomplete player trace at tick {tick}")
        if actual[pos:pos+61] != expected[pos:pos+61]:
            for offset in range(61):
                a, b = actual[pos+offset], expected[pos+offset]
                if a != b:
                    if offset == 0:
                        label = "part"
                    elif offset < 6:
                        label = f"track {offset} groove"
                    else:
                        index, field = divmod(offset-6, 11)
                        name = ("speed", "tick", "order", "order loop", "order count",
                                "position", "pattern count", "row", "rows", "status", "transpose")[field]
                        label = f"track {index+1} {name}"
                    raise ValueError(f"tick {tick} {label}: cartridge {a}, NSF {b}")
        fmt = f"<{len(row)}H"
        cart = struct.unpack_from(fmt, actual, pos+62)
        nsf = struct.unpack_from(fmt, expected, pos+62)
        shifted += cart != nsf
        for a, b in zip(cart, nsf):
            delta = a - b
            if earliest is None or delta < earliest:
                earliest = delta
            if latest is None or delta > latest:
                latest = delta
        pos = end
    if pos != len(actual) or pos != len(expected):
        raise ValueError("trailing player trace data")
    return dict(shifted_ticks=shifted, min_cycle_delta=earliest, max_cycle_delta=latest)


def compare(rom, entry, lines, reference, samples):
    peak, vblank, stack, reads, switches, starts, dma, uploads, missed = map(int, lines[-1].split()[1:])
    if missed:
        raise ValueError(f"missed {missed} NMI(s)")
    if not (0 < peak < 29780 and 0 < vblank < 2200 and 0 < stack < 64 and reads and switches):
        raise ValueError(f"frame or mapper budget: {lines[-1]}")
    if uploads > 81 or (len(reference) > 2 and uploads != 81):
        raise ValueError(f"unexpected VBlank upload: {uploads} writes")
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
    check_handoffs(entry, ticks, list(zip(transitions, parts)))
    return dict(ticks=ticks, parts=parts, peak_nmi=peak, vblank=vblank, stack=stack,
                vblank_writes=uploads, missed_nmis=missed,
                pattern_reads=reads, r7_writes=switches, starts=starts, dma_bytes=dma)


def check_handoffs(entry, ticks, observed):
    expected = [(0, 1)]
    if len(entry["headers"]) == 2:
        passes = json.loads((standalone.SOUND / "tests/playback.json").read_text())[entry["slug"]]["passes"]
        expected.extend([(passes[0]["frames"], 2), (sum(p["frames"] for p in passes), 1)])
    if observed != [p for p in expected if p[0] <= ticks]:
        raise ValueError(f"wrong handoff: {observed} over {ticks} ticks")


def check_samples(rom, entry, song):
    prg = rom[len(cartridge.INES):-PAGE]
    hashes = readback.Reader(prg).check_kit(song, entry["bank"], entry["dmc_table"])
    return dict(dmc_records=len(hashes), dmc_ranges_sha256=hashlib.sha256(b"".join(hashes)).hexdigest())


def must_reject(expected, func, *args):
    try:
        func(*args)
    except ValueError as error:
        if expected in str(error):
            return
        raise
    raise ValueError(f"negative control passed unexpectedly: {expected}")


def negative_controls(rom, info, report, entries, fceux):
    """Exercise the comparison paths with actual mapper and handoff faults."""
    first = entries[0]
    must_reject("R7 pattern fetch", trace, rom, info, report, first, 64, fceux, "bank")
    print("PASS rejected wrong R7 during a CPU fetch")
    medley = next((e for e in entries if len(e["headers"]) == 2), None)
    if medley is None:
        print("SKIP missing part 2 control (no medley selected)")
    else:
        passes = json.loads((standalone.SOUND / "tests/playback.json").read_text())
        count = passes[medley["slug"]]["passes"][0]["frames"] + 1
        lines, _ = trace(rom, info, report, medley, count, fceux, "part")
        parts = [tuple(map(int, line.split()[1:3])) for line in lines if line.startswith("part ")]
        if parts != [(0, 1)]:
            raise ValueError(f"could not suppress second part: {parts}")
        must_reject("wrong handoff", check_handoffs, medley, count, parts)
        print("PASS rejected missing part 2 in", medley["slug"])


def check_tail_mutation(rom, entry, song):
    bank = len(cartridge.INES) + entry["bank"] * PAGE
    table = bank + entry["dmc_table"] - R6
    last = bank + 64 * rom[table+2] + 16 * rom[table+3]
    changed = bytearray(rom)
    changed[last] ^= 1
    must_reject("changed DMC bytes", check_samples, bytes(changed), entry, song)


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
local last_credits = {expected_panel(report["selections"][-1])}
local edition_date = {json.dumps(report["edition_date"])}
local gap = {report["auto_gap_frames"]}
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
    ap.add_argument("--negative-controls", action="store_true")
    ap.add_argument("--album", action="store_true", help="also play the entire edition in Album")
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
    if len(set(chosen)) != len(chosen) or args.workers < 1:
        ap.error("choose distinct songs and a positive worker count")
    if args.negative_controls and args.limit is not None and args.limit < 2:
        ap.error("tick shift control requires at least two ticks")
    controls(rom, info, report, args.fceux)
    if "candy-shop" in chosen:
        with tempfile.TemporaryDirectory(prefix="mmc3-samples-") as temp:
            setup = f"local choice={entries['candy-shop']['index']+1}"
            run_lua(Path(temp), rom, info, "sample-controls.lua", setup, args.fceux)
        print("PASS DMC mute, master zero, both release orders, pause and later authored hits")
    if {"candy-shop", "live-and-learn"} <= set(chosen):
        switches(rom, info, report, args.fceux)
    sample_control = next((name for name in chosen if entries[name]["dmc_records"]), None)
    if args.negative_controls:
        negative_controls(rom, info, report, [entries[k] for k in chosen], args.fceux)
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
            digests = check_samples(rom, entry, song)
            if args.negative_controls and slug == sample_control:
                check_tail_mutation(rom, entry, song)
            count = standalone.duration(slug, spec, {}) + 120
            if args.limit:
                count = min(count, args.limit)
            nsf = root/"music"/slug/spec["nsf"]
            link = standalone.xorobj2.resolve_project(nsf.parent, "input.link")
            ref = test_nsf.capture_nsf_playback(str(nsf), count, args.fceux,
                                                300, player_symbols=link["syms"])
            lines, observed = trace(rom, info, report, entry, count, args.fceux)
            result = compare(rom, entry, lines, ref["ticks"], song.samples)
            result.update(compare_player(observed, ref["player_trace"], ref["ticks"]))
            result.update(digests)
            if args.negative_controls and slug == chosen[0]:
                # Shift the first state by one real tick while leaving all
                # register writes and their timings intact.
                data = ref["player_trace"]
                second = 62 + 2 * len(ref["ticks"][0])
                shifted = data[second:second+61] + data[61:]
                must_reject("tick 1 ", compare_player, observed, shifted, ref["ticks"])
            return result

        results = []
        with ThreadPoolExecutor(args.workers) as pool:
            # Keep each song and its JSON together under unbuffered CI output.
            for slug, result in zip(chosen, pool.map(check, chosen)):
                print(slug, json.dumps(result), flush=True)
                results.append(result)
    if args.negative_controls:
        print("PASS rejected one-tick state shift")
        print("PASS rejected final DMC byte mutation in " + sample_control if sample_control
              else "SKIP final DMC byte control (no sample kit selected)")
    total = sum(item["ticks"] for item in results)
    print(f"PASS {len(results)} selections, {total} ticks, zero missed NMIs")
    if args.album:
        album(rom, info, report, args.fceux)


if __name__ == "__main__":
    main()
