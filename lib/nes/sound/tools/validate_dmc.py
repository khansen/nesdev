#!/usr/bin/env python3
"""Check the intended and hardware-visible DMC ranges, including unused records."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

import build_nsf
import projects
import xorobj2

TABLE = "dmc_sample_table"
END = TABLE + "_end"
# Accept the two address forms in use. Never infer the intended address from
# the already divided byte, or evaluate arbitrary assembler expressions here.
ADDRESS = re.compile(r"\((\w+)(?:\+(\d+|\$[\da-fA-F]+))?-\$[cC]000\)/64")


@dataclass(frozen=True)
class Record:
    label: str
    start: int
    regs: bytes
    payload: bytes

    def describe(self):
        return dict(label=self.label, start=self.start, last=self.start + len(self.payload) - 1,
                    registers=self.regs.hex(), sha256=hashlib.sha256(self.payload).hexdigest())


def assemble(directory, base, xasm):
    """Retain even unused labels via xasm's pure-binary cross-reference output."""
    with tempfile.TemporaryDirectory(prefix="dmc-") as tmp:
        src = Path(tmp) / "probe.asm"
        xref = Path(tmp) / "xref.json"
        binary = Path(tmp) / "samples.bin"
        src.write_text(f'.org ${base:04X}\n.include "dmcdata.asm"\n', encoding="ascii")
        subprocess.run([*xasm, "-I.", "--no-warn", "--pure-binary", "--xref-format=json",
                        f"--xref={xref}", str(src), "-o", str(binary)], cwd=directory, check=True)
        return binary.read_bytes(), json.loads(xref.read_text(encoding="utf-8"))


def validate(data, xref, base):
    if base < 0xC000 or base + len(data) > 0xFFFA:
        raise ValueError("DMC data outside $C000..$FFF9 (vectors reserved)")
    labels = {s["name"]: s["definition"]["output_offset"] for s in xref["symbols"]
              if s["kind"] == "label" and s["defined"]}
    if TABLE not in labels or END not in labels:
        raise ValueError(f"missing {TABLE} or {END}")
    table, end = labels[TABLE], labels[END]
    span = end - table
    if span % 4 or not 4 <= span <= 64 * 4 or end != len(data):
        raise ValueError(f"invalid DMC table ({span} bytes, expected 1..64 final four-byte records)")
    refs = {}
    for ref in xref["references"]:
        pos = ref["use_output_offset"]
        if pos < table:
            raise ValueError(f"embedded expression before DMC table at ${base + pos:04X}")
        if (pos - table) % 4 == 2:
            if pos in refs:
                raise ValueError("ambiguous DMC sample address")
            refs[pos] = ref
    records = []
    for index, pos in enumerate(range(table, end, 4)):
        ref = refs.get(pos + 2, {})
        expr = ref.get("expression", "")
        match = ADDRESS.fullmatch("".join(expr.split()))
        if not match or match[1] != ref["symbol"] or match[1] not in labels:
            raise ValueError(f"record {index}: expected (label[+offset]-$C000)/64, got {expr!r}")
        name, offset = match.groups()
        anchor = labels[name]
        target = base + anchor + int((offset or "0").replace("$", "0x"), 0)
        where = f"record {index} ({expr})"
        if target % 64:
            raise ValueError(f"{where}: unaligned target ${target:04X}")
        regs = data[pos:pos + 4]
        start = 0xC000 + 64 * regs[2]
        if start != target:
            raise ValueError(f"{where}: programmed ${start:04X}, expected ${target:04X}")
        # Bound offsets by the original label's region. An offset cannot skip
        # into the next sample. Multiple records may share one region.
        if anchor >= table:
            raise ValueError(f"{where}: target inside DMC table")
        boundary, following = min((addr, label) for label, addr in labels.items() if addr > anchor)
        last = start + 16 * regs[3]
        if last >= base + boundary:
            raise ValueError(f"{where}: last byte ${last:04X} overlaps {following} "
                             f"at ${base + boundary:04X}")
        records.append(Record(name, start, regs, data[start - base:last - base + 1]))
    return records


def compare(old, new):
    """Permit relocation only. Compare bytes even for interrupted or unused samples."""
    if len(old) != len(new):
        raise ValueError("DMC record count changed")
    for i, (a, b) in enumerate(zip(old, new)):
        if a.regs[:2] != b.regs[:2] or a.regs[3] != b.regs[3]:
            raise ValueError(f"record {i}: DMC rate, DAC or length changed")
        if a.payload != b.payload:
            raise ValueError(f"record {i}: DMC stream changed "
                             f"{a.describe()['sha256']} -> {b.describe()['sha256']}")


def check_object(directory, base, xasm, object_file="dmcdata.o"):
    obj = xorobj2.decode_xorobj2(directory / object_file)
    public = {obj["blobs"][name].decode() for name, kind, exported, *_ in obj["definitions"]
              if kind == 1 and exported}
    if not {TABLE, END} <= public:
        raise ValueError(f"export both {TABLE} and {END}")
    data, xref = assemble(directory, base, xasm)
    return data, validate(data, xref, base)


def check_linked(directory, spec):
    base = spec["dmc_base"]
    data, expected = check_object(directory, base, ["xasm"])
    for kind in ("rom", "nsf"):
        if not spec[kind]:
            continue
        path = directory / spec[kind]
        image = path.read_bytes()
        header_size = 16 if kind == "rom" else build_nsf.NSF_HEADER_SIZE
        if len(image) < header_size:
            raise ValueError(f"{path}: truncated header ({len(image)} of {header_size} bytes)")
        if kind == "rom":
            origin = 0x10000 - 16384 * image[4]
        else:
            origin = int.from_bytes(image[8:10], "little")
        offset = header_size + base - origin
        end = offset + len(data)
        if offset < header_size or end > len(image):
            raise ValueError(f"{path}: DMC range ${base:04X}..${base + len(data) - 1:04X} "
                             f"outside linked payload (origin ${origin:04X}, {len(image) - header_size} bytes)")
        linked = image[offset:end]
        if linked != data:
            raise ValueError(f"{path}: linked DMC bytes differ from source at ${base:04X}")
    return expected


def catalog(root):
    specs = projects.load_registry(root / "lib/nes/sound/tools/projects.json")["projects"]
    result = {}
    for slug, spec in specs.items():
        if spec["dmc_base"] is not None:
            try:
                result[slug] = check_linked(root / "music" / slug, spec)
            except ValueError as exc:
                raise ValueError(f"{slug}: {exc}") from exc
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--object", type=Path, metavar="FILE",
                       help="check dmcdata.o before linking in the current project")
    modes.add_argument("--root", type=Path, help="check every built ROM and NSF")
    parser.add_argument("--link-script", type=Path, default=Path("link.s"))
    parser.add_argument("--compare-root", type=Path, help="require unchanged streams from another build")
    parser.add_argument("--json-out", type=Path, help="write inclusive ranges, registers and SHA-256")
    args = parser.parse_args()
    if args.object:
        if args.compare_root or args.json_out:
            parser.error("--compare-root and --json-out require --root")
        base = build_nsf.extract_link_layout(args.link_script, ["dmcdata.o"])["dmc_origin"]
        check_object(Path.cwd(), base, shlex.split(os.getenv("DMC_XASM", "xasm")), args.object)
        return
    result = catalog(args.root.resolve())
    if args.compare_root:
        old = catalog(args.compare_root.resolve())
        if old.keys() != result.keys():
            raise ValueError("DMC project set changed")
        for slug in result:
            try:
                compare(old[slug], result[slug])
            except ValueError as exc:
                raise ValueError(f"{slug}: {exc}") from exc
    if args.json_out:
        report = {p: [rec.describe() for rec in rows] for p, rows in result.items()}
        args.json_out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    print(f"Validated {sum(map(len, result.values()))} DMC records in {len(result)} projects")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"DMC validation failed: {error}")
