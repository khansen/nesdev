"""Build selected NSFs in isolation and recover relocatable song objects."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
SOUND = ROOT / "lib/nes/sound"
sys.path.insert(0, str(SOUND / "tools"))
import build_nsf
import projects
import validate_dmc
import xorobj2

HEADER = xorobj2.SONG_HEADER
WORD = struct.Struct("<H")
NSF_TAIL = 120


@dataclass(frozen=True)
class Part:
    original: bytes
    origin: int
    body: int                     # Object-relative offsets throughout
    table: int
    patterns: tuple[bytes, ...]
    fixups: dict[int, int]        # Word offset -> original target offset
    flags: int

    @property
    def first(self):
        return self.fixups[self.table]

    @property
    def resident(self):
        return self.original[:self.first] + self.original[self.table:]

    def compact(self, offset):
        """Offset after removing the contiguous pattern streams."""
        if self.first <= offset < self.table:
            raise ValueError(f"unexpected reference into pattern data at {offset}")
        return offset if offset < self.first else offset - (self.table - self.first)


@dataclass(frozen=True)
class Selection:
    slug: str
    title: str
    ticks: int
    end_orders: tuple[int, int]
    parts: tuple[Part, ...]
    samples: tuple[validate_dmc.Record, ...]
    nsf_sha256: str
    credits: tuple[str, ...]
    visualizer: int = 0


def word_fixups(obj, data, origin):
    """Accept only data and local 16-bit anchor references from the song assembler."""
    offsets, words = [], []
    pos = 0
    for kind, index, count, *_ in obj["fragments"]:
        offsets.append(pos)
        if kind == 1:
            blob = obj["blobs"][index]
            if data[pos:pos + len(blob)] != blob:
                raise ValueError(f"linked data mismatch at {pos}")
            pos += len(blob)
        elif kind == 2:
            for n in range(index, index + count):
                expr, width, *_ = obj["fixups"][n]
                op, anchor, *_ = obj["expressions"][expr]
                if width != 2 or op != 4:
                    raise ValueError(f"unsupported fixup at {pos}")
                words.append((pos, anchor))
                pos += width
        else:
            raise ValueError(f"unsupported song fragment {kind}")
    if pos != len(data) or len(words) != len(obj["fixups"]):
        raise ValueError("incomplete song object")
    offsets.append(pos)
    targets = {}
    for pos, anchor in words:
        kind, index, delta, *_ = obj["anchors"][anchor]
        if kind not in (1, 5) or index >= len(offsets) - 1:
            raise ValueError(f"unsupported anchor at {pos}")
        target = offsets[index] + (delta if kind == 5 else 0)
        # A label at the end of one fragment may address the next one.
        if target > offsets[index + 1] or target >= len(data):
            raise ValueError(f"reference outside song at {pos}")
        if WORD.unpack_from(data, pos)[0] != origin + target:
            raise ValueError(f"invalid linked reference at {pos}")
        targets[pos] = target
    return targets


def read_part(directory, link, header, name, prg):
    start, end = link["obj_spans"][name]
    data = prg[start - link["prg_origin"]:end - link["prg_origin"]]
    targets = word_fixups(xorobj2.decode_xorobj2(directory / name), data, start)
    body = header["body"] - start
    if not 0 <= body < len(data):
        raise ValueError("part header points outside the song")
    pos = body
    tracks = []
    for channel in range(5):
        if data[pos] != 0xFF:
            tracks.append((channel, data[pos]))
            pos += 1
        pos += 1
    instruments, table = targets[pos], targets[pos + 2]
    count, rem = divmod(body - table, 2)
    if rem or not 1 <= count <= 0xF0:
        raise ValueError("invalid pattern pointer table")
    offsets = [targets[i] for i in range(table, body, 2)] + [table]
    if any(a >= b for a, b in zip(offsets, offsets[1:])):
        raise ValueError("unordered or empty pattern range")
    patterns = tuple(data[a:b] for a, b in zip(offsets, offsets[1:]))
    part = Part(data, start, body, table, patterns, targets, header["flags"])
    # Some projects put the instruments and envelopes after the order data.
    env_words = set(targets) - set(range(table, body, 2)) - {pos, pos + 2}
    if not env_words or env_words != set(range(instruments, instruments + 8 * len(env_words), 8)):
        raise ValueError("invalid instrument table")
    limit = instruments if instruments > body else len(data)
    if instruments + 8 * len(env_words) > (len(data) if instruments > body else part.first):
        raise ValueError("instrument table exceeds resident data")
    if len(env_words) > 32:
        raise ValueError("more than 32 tonal instruments")
    envelope_start = instruments + 8 * len(env_words)
    envelope_end = len(data) if instruments > body else part.first
    for target in {targets[source] for source in env_words}:
        if not envelope_start <= target < envelope_end:
            raise ValueError(f"invalid envelope pointer at {target}")
        check_envelope(data[target:envelope_end])
    check_orders(data[pos + 4:limit], tracks, patterns, len(env_words), header["dmc_count"])
    return part


def check_envelope(data):
    # Start volume, triples, then a stop or a loop to a complete triple.
    for offset in range(1, min(255, len(data) - 1), 3):
        if data[offset] == 0xFF:
            loop = data[offset + 1]
            if loop != 0xFF and loop not in range(1, offset, 3):
                raise ValueError(f"invalid envelope loop to {loop}")
            return
    raise ValueError("unterminated envelope")


def check_stream(stream, dmc, instruments, samples):
    """Only check byte boundaries and indices. Leave playback to the shared engine."""
    pos = 0

    def fetch():
        nonlocal pos
        if pos >= len(stream):
            raise ValueError("row crosses pattern boundary")
        pos += 1
        return stream[pos - 1]

    for row in range(fetch() or 256):
        if row % 8 == 0:
            status = fetch()
        if not status & (1 << (row % 8)):
            continue
        while True:
            cmd = fetch()
            if cmd == 0xF3:
                break
            if cmd == 0xF2:
                fetch()
            elif dmc:
                if cmd < 0x80:
                    if cmd >= samples:
                        raise ValueError(f"invalid DMC index {cmd}")
                    break
                if cmd >= 0xD0:
                    raise ValueError(f"invalid DMC command {cmd}")
            elif cmd < 0xB0:
                break
            elif cmd < 0xC0 or cmd == 0xF0:
                instrument = fetch() if cmd == 0xF0 else cmd & 15
                if instrument >= instruments:
                    raise ValueError(f"invalid instrument {instrument}")
            elif 0xE1 <= cmd <= 0xEF:
                fetch()
            elif cmd > 0xF3:
                raise ValueError(f"invalid tonal command {cmd}")
    if pos != len(stream):
        raise ValueError("trailing pattern data")


def check_orders(orders, tracks, patterns, instruments, samples):
    """Validate the byte-sized order offsets and operands before bank placement."""
    checked = set()
    for index, (channel, start) in enumerate(tracks):
        end = tracks[index + 1][1] if index + 1 < len(tracks) else len(orders)
        if not start < end <= 256:
            raise ValueError(f"invalid order span for channel {channel}")
        pos, boundaries, jumps = start, set(), []
        while pos < end:
            boundaries.add(pos)
            cmd = orders[pos]
            pos += 1
            if cmd in (0xFA, 0xFB, 0xFD, 0xFE):
                if pos >= end:
                    raise ValueError("missing order operand")
                if cmd == 0xFE:
                    jumps.append(orders[pos])
                pos += 1
            elif cmd not in (0xFC, 0xFF):
                if cmd >= len(patterns):
                    raise ValueError(f"invalid pattern index {cmd} for channel {channel}")
                if (channel, cmd) not in checked:
                    try:
                        check_stream(patterns[cmd], channel == 4, instruments, samples)
                    except ValueError as error:
                        raise ValueError(f"channel {channel} pattern {cmd}: {error}") from error
                    checked.add((channel, cmd))
        if cmd not in (0xFF, 0xFE) or not boundaries.issuperset(jumps):
            raise ValueError(f"invalid order termination for channel {channel}")


def extract(directory, spec, objects, ticks):
    nsf = (directory / spec["nsf"]).read_bytes()
    meta = build_nsf.parse_nsf_header(nsf)
    if (len(nsf) != spec["nsf_bytes"] or meta["load_addr"] != spec["load_addr"]
            or meta["artist"] != projects.nsf_artist(spec)
            or meta["title"] != spec["title"] or meta["magic"] != build_nsf.NSF_MAGIC):
        raise ValueError("NSF disagrees with the project registry")
    prg = nsf[build_nsf.NSF_HEADER_SIZE:]
    layout = build_nsf.extract_link_layout(directory / "link.s", objects)
    if layout["dmc_origin"] != spec["dmc_base"]:
        raise ValueError("DMC origin disagrees with the project registry")
    dmc = "dmcdata.o" if spec["dmc_base"] is not None else None
    script = build_nsf.link_script_text(layout, "input.prg", [o for o in objects if o != dmc], dmc)
    (directory / "input.prg").write_bytes(prg)
    (directory / "input.link").write_text(script)
    link = xorobj2.resolve_project(directory, "input.link")
    headers = xorobj2.check_song_headers(link, directory)
    if len(headers) != 1 + spec["two_song"]:
        raise ValueError("incorrect part count")
    samples = []
    if dmc:
        raw, samples = validate_dmc.check_object(directory, spec["dmc_base"], ["xasm"])
        lo, hi = link["obj_file_offsets"][dmc]
        if prg[lo:hi] != raw:
            raise ValueError("linked DMC data disagrees with source")
    parts = tuple(read_part(directory, link, h, obj, prg)
                  for h, obj in zip(headers, ("song.o", "song2.o")))
    # Read the switches actually assembled into the standalone driver.
    flags = (directory / ".nsf.o.flags").read_text().split()
    ends = []
    for n in (1, 2):
        prefix = f"-DSONG{n}_END_ORDER="
        values = [int(arg[len(prefix):]) for arg in flags if arg.startswith(prefix)]
        if len(values) != int(spec["two_song"]) or any(not 1 <= v <= 255 for v in values):
            raise ValueError(f"invalid {prefix} threshold")
        ends.append(values[0] if values else 0)
    return Selection(directory.name, meta["title"], ticks, tuple(ends), parts,
                     tuple(samples), hashlib.sha256(nsf).hexdigest(), tuple(spec["credits"]))


def build_one(root, slug, spec, ticks):
    src = ROOT / "music" / slug
    dest = root / "music" / slug
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns(
        "*.o", "*.nes", "*.nsf", "*.sav", "*.flags", "*.flags.tmp", "__pycache__"))
    # Ask the project Makefile for its actual NSF link order. Regenerate every
    # include here, never in the caller's tree or from leftover objects.
    rules = ".PHONY: inputs\ninputs: nsf\n\t@echo $(NSF_OBJS) > input.objects\n"
    env = os.environ.copy()
    for key in ("MAKEFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "MFLAGS", "NSF_ARTIST"):
        env.pop(key, None)
    res = subprocess.run(["make", "-sB", "-f", "Makefile", "-f", "-", "inputs"],
                         input=rules, text=True, capture_output=True, cwd=dest, env=env)
    if res.returncode:
        raise ValueError((res.stderr or res.stdout).strip()[-1200:])
    includes = ("song.inc", "song2.inc") if spec["two_song"] else ("song.inc",)
    for name in includes:
        if (src / name).read_bytes() != (dest / name).read_bytes():
            raise ValueError(f"regenerated {name} differs from the standalone source")
    return extract(dest, spec, (dest / "input.objects").read_text().split(), ticks)


def duration(slug, spec, clocks):
    ref = "playback.json" if spec["rom"] else "nsf-playback.json"
    if ref not in clocks:
        clocks[ref] = json.loads((SOUND / "tests" / ref).read_text())
    entry = clocks[ref].get(slug)
    if not entry:
        raise ValueError(f"{slug}: missing {ref} entry")
    if spec["rom"]:
        passes = entry.get("passes", [])
        expected = [1, 2] if spec["two_song"] else [1]
        if [p.get("song_id") for p in passes] != expected:
            raise ValueError(f"{slug}: missing or unexpected song pass")
        lengths = [p.get("frames") for p in passes]
    else:
        lengths = [entry.get("play_calls")]
    if any(type(n) is not int or n <= 0 for n in lengths):
        raise ValueError(f"{slug}: invalid pass lengths")
    ticks = sum(lengths) - (0 if spec["rom"] else NSF_TAIL)
    if not 1 <= ticks <= 65535:
        raise ValueError(f"{slug}: invalid duration {ticks}")
    return ticks


def load(slugs):
    if not slugs:
        raise ValueError("SONGS is empty")
    seen = set()
    for slug in slugs:
        if not re.fullmatch("[a-z0-9-]+", slug) or slug not in projects.PROJECT_SPECS:
            raise ValueError(f"unknown project {slug!r}")
        if slug in seen:
            raise ValueError(f"duplicate project {slug!r}")
        seen.add(slug)
    clocks = {}
    with tempfile.TemporaryDirectory(prefix="nes-catalog-") as tmp:
        root = Path(tmp)
        (root / "music").mkdir()
        shutil.copytree(ROOT / "lib", root / "lib", ignore=shutil.ignore_patterns("__pycache__"))
        jobs = {}
        with ThreadPoolExecutor(max_workers=4) as pool:
            for slug in sorted(slugs):
                spec = projects.get_project(slug)
                ticks = duration(slug, spec, clocks)
                jobs[slug] = pool.submit(build_one, root, slug, spec, ticks)
            result = []
            for slug in slugs:
                try:
                    result.append(jobs[slug].result())
                except (OSError, IndexError, KeyError, RuntimeError, ValueError,
                        subprocess.CalledProcessError, struct.error) as error:
                    raise ValueError(f"{slug}: {error}") from error
            return result
