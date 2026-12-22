#!/usr/bin/env python3
"""Build or independently check the compilation's PRG image and MMC3 cartridge."""

from __future__ import annotations

import argparse
from dataclasses import replace
from datetime import date
import fcntl
import json
import os
import subprocess
from pathlib import Path
import tempfile

import cartridge
import packing
import readback
import standalone

OUT = Path(__file__).resolve().parent / "build"
IMAGE = "catalog.prg"
REPORT = "catalog.json"


def parse_overrides(assignments):
    """Check all names, including settings for songs omitted from this edition."""
    values = {}
    for assignment in assignments:
        name, sep, value = assignment.partition("=")
        field, _, slug = name.partition("_")
        if not sep or field not in ("TITLE", "TICKS", "VISUALIZER"):
            raise ValueError(f"invalid override {name!r}")
        if slug not in standalone.projects.PROJECT_SPECS:
            raise ValueError(f"{name}: unknown project {slug!r}")
        values[name] = value
    return values


def override(song, values):
    def number(key, default, low, high):
        name = f"{key}_{song.slug}"
        value = values.get(name, str(default))
        if not value.isascii() or not value.isdecimal() or not low <= int(value) <= high:
            raise ValueError(f"{name} must be {low}..{high}")
        return int(value)

    title = values.get(f"TITLE_{song.slug}", song.title)
    if not title.strip() or not title.isascii() or not title.isprintable():
        raise ValueError(f"{song.slug}: expected a printable ASCII title")
    return replace(song, title=title, ticks=number("TICKS", song.ticks - 60, 1, 65535),
                   visualizer=number("VISUALIZER", 0, 0, 255))


def publish(out, files):
    """Validate and stage the whole edition before replacing any output."""
    out.mkdir(exist_ok=True)
    fd = os.open(out, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            stage = Path(tmp)
            changes = []
            for name, data in files.items():
                path = out / name
                if path.is_symlink() or (path.exists() and not path.is_file()):
                    raise ValueError(f"expected a regular file at {path}")
                if path.exists():
                    if path.read_bytes() == data:
                        continue
                    os.link(path, stage / ("old-" + name))
                (stage / name).write_bytes(data)
                changes.append(name)
            published = []
            try:
                for name in changes:
                    os.replace(stage / name, out / name)
                    published.append(name)
            except OSError:
                for name in reversed(published):
                    backup = stage / ("old-" + name)
                    if backup.exists():
                        os.replace(backup, out / name)
                    else:
                        (out / name).unlink()
                raise
    finally:
        os.close(fd)


def size_report(report, info):
    """Report final bank use, including content added by the fixed-bank linker."""
    print("Bank   Used   Free   Contents (bytes)")
    for page in report["banks"]:
        bank = page["bank"]
        sizes = {}
        for item in page["ranges"]:
            kind = item["kind"]
            sizes[kind] = sizes.get(kind, 0) + item["size"]
        free = page["free"]
        if bank >= packing.SWITCHABLE:
            free = info["free"][bank - packing.SWITCHABLE]
            sizes["engine+screens" if bank == 62 else "player+vectors"] = page["free"] - free
        detail = " ".join(f"{k}={v}" for k, v in sorted(sizes.items()))
        print(f"{bank:4} {packing.PAGE-free:6} {free:6}   {detail or 'empty'}")
    engine_end = max(end for name, (_, end) in info["obj_spans"].items()
                     if name not in ("vectors.o", "player.o"))
    print(f"Bank 62 free before screens: {0x9000-engine_end}, after: "
          f"{0x1000-len(cartridge.screens())} bytes")
    print(f"Credits: {info['credit_bytes']}/4096 bytes in the second CHR pattern table")
    # Ordinary allocations can also occupy zero page. Count actual placements.
    free = info["ram"]["free_blocks"]
    zp = 224 - sum(end - start for start, end in free if start < 256)
    print(f"Engine allocations: {zp}/224 zero-page bytes, "
          f"{info['ram']['total_used'] - zp}/256 bytes in page 3")


def duration_report(sources, songs, values):
    def clock(ticks):
        minutes, seconds = divmod(round(ticks / 60.0988), 60)
        return f"{minutes//60}:{minutes%60:02}:{seconds:02}"

    print(" #  Full pass   Auto   Margin   Auto time   Arrangement")
    for i, (src, song) in enumerate(zip(sources, songs), 1):
        explicit = " (override)" if f"TICKS_{song.slug}" in values else ""
        print(f"{i:2} {src.ticks:10} {song.ticks:6} {src.ticks-song.ticks:8} "
              f"{clock(song.ticks):>11}   {song.slug}{explicit}")
    full = sum(s.ticks for s in sources)
    auto = sum(s.ticks for s in songs)
    print(f"Full passes {full} ticks ({clock(full)}), automatic {auto} ticks ({clock(auto)})")
    print("Times use 60.0988 Hz NTSC and exclude menu, pause and switch frames.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--verify", action="store_true", help="read existing files without writing")
    parser.add_argument("--size-report", action="store_true")
    parser.add_argument("--duration-report", action="store_true")
    mode.add_argument("--credits", action="store_true", help="print the playlist credits without publishing")
    parser.add_argument("overrides", nargs="*", metavar="NAME=value")
    args = parser.parse_args()
    edition_date = os.environ.get("EDITION_DATE", cartridge.DEFAULT_EDITION_DATE)
    try:
        # Newer Python versions also accept compact dates and ISO week dates.
        if date.fromisoformat(edition_date).isoformat() != edition_date:
            raise ValueError
    except ValueError:
        raise ValueError("EDITION_DATE must be a valid date in YYYY-MM-DD format") from None
    gap = os.environ.get("AUTO_GAP_FRAMES", "0")
    # Match the decimal spellings accepted by ROM_START_DELAY in sound.mk.
    if gap not in map(str, range(256)):
        raise ValueError("AUTO_GAP_FRAMES must be 0..255 without leading zeros")
    gap = int(gap)
    values = parse_overrides(args.overrides)
    sources = standalone.load(os.environ.get("SONGS", "").split())
    songs = [override(s, values) for s in sources]
    image = (OUT / IMAGE).read_bytes() if args.verify else packing.pack(songs)
    result = readback.verify(image, songs)
    # Driver options are independent of the packed data and active song clocks.
    manifest = dict(result, auto_gap_frames=gap, edition_date=edition_date)
    report = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode("ascii")
    expected, info = cartridge.build(image, result, gap, edition_date)
    if args.credits:
        for i, song in enumerate(songs, 1):
            print(f"{i:2}  {song.title}  /  {', '.join(song.credits)}")
        return
    rom = (OUT / cartridge.ROM).read_bytes() if args.verify else expected
    cartridge.verify(rom, expected, songs, result)
    if args.verify:
        if (OUT / REPORT).read_bytes() != report:
            raise ValueError("catalog.json disagrees with independent readback")
    else:
        publish(OUT, {REPORT: report, IMAGE: image, cartridge.ROM: rom})
    print("Verified {selections} selections, {parts} parts, {ticks} ticks, "
          "{patterns} patterns ({unique_patterns} unique), {dmc_records} DMC records. "
          "{free} bytes free in 62 banks.".format(**result["totals"]))
    engine, driver = info["free"]
    print(f"Fixed banks free: {engine} bytes in 62, {driver} in 63.  build/{cartridge.ROM}")
    print(f"{result['sha256']}  build/{IMAGE}")
    if args.size_report:
        size_report(result, info)
    if args.duration_report:
        duration_report(sources, songs, values)
        print(f"Extra silence per automatic change: {gap} NTSC frames")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Compilation failed: {error}")
