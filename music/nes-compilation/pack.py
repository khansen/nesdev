#!/usr/bin/env python3
"""Build or independently check the compilation's data-only PRG image."""

from __future__ import annotations

import argparse
from dataclasses import replace
import fcntl
import json
import os
from pathlib import Path
import tempfile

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
    return replace(song, title=title, ticks=number("TICKS", song.ticks, 1, 65535),
                   visualizer=number("VISUALIZER", 0, 0, 255))


def publish(out, image, report):
    """Stage both files. A failed image replacement must preserve the old pair."""
    out.mkdir(exist_ok=True)
    fd = os.open(out, os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        with tempfile.TemporaryDirectory(dir=out) as tmp:
            stage = Path(tmp)
            for name, data in ((IMAGE, image), (REPORT, report)):
                path = out / name
                if path.is_symlink() or (path.exists() and not path.is_file()):
                    raise ValueError(f"expected a regular file at {path}")
                if not path.exists() or path.read_bytes() != data:
                    (stage / name).write_bytes(data)
            backup = stage / "previous.json"
            changed = (stage / REPORT).exists()
            if changed:
                if (out / REPORT).exists():
                    os.link(out / REPORT, backup)
                os.replace(stage / REPORT, out / REPORT)
            if (stage / IMAGE).exists():
                try:
                    os.replace(stage / IMAGE, out / IMAGE)
                except OSError:
                    if backup.exists():
                        os.replace(backup, out / REPORT)
                    elif changed:
                        (out / REPORT).unlink()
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
    if args.verify:
        if (OUT / REPORT).read_bytes() != report:
            raise ValueError("catalog.json disagrees with independent readback")
    else:
        publish(OUT, image, report)
    print("Verified {selections} selections, {parts} parts, {ticks} ticks, "
          "{patterns} patterns ({unique_patterns} unique), {dmc_records} DMC records. "
          "{free} bytes free in 62 banks.".format(**result["totals"]))
    print(f"{result['sha256']}  build/{IMAGE}")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f"Compilation failed: {error}")
