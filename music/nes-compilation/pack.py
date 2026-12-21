#!/usr/bin/env python3
"""Build or independently check the compilation's PRG image and MMC3 cartridge."""

from __future__ import annotations

import argparse
from dataclasses import replace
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="read existing files without writing")
    parser.add_argument("overrides", nargs="*", metavar="NAME=value")
    args = parser.parse_args()
    values = parse_overrides(args.overrides)
    songs = [override(s, values) for s in standalone.load(os.environ.get("SONGS", "").split())]
    image = (OUT / IMAGE).read_bytes() if args.verify else packing.pack(songs)
    result = readback.verify(image, songs)
    report = (json.dumps(result, indent=2, sort_keys=True) + "\n").encode("ascii")
    expected, info = cartridge.build(image, result)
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


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Compilation failed: {error}")
