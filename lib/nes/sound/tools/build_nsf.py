#!/usr/bin/env python3
"""Build a standalone NTSC NSF v1 file from linked audio objects and a project link.s.

Reuses xorobj2.parse_link_script so RAM ranges, PRG bank origin/size, and fixed
DMC sample pads stay defined in one place (each project's link.s). Metadata overrides
come from environment variables (NSF_TITLE, NSF_ARTIST, NSF_COPYRIGHT)
so titles with spaces, commas, apostrophes, or other printable ASCII characters
are never interpolated into shell commands or assembly source.
"""

from __future__ import annotations

import argparse
import os
import shlex
import shutil
import stat
import struct
import subprocess
import sys
import tempfile
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import projects
import xorobj2

NSF_HEADER_FMT = "<5sBBBHHH32s32s32sH8xH6x"
NSF_HEADER_SIZE = 128
NSF_MAGIC = b"NESM\x1a"
NSF_VERSION = 1
NSF_NTSC_PERIOD_US = 16639
NSF_NTSC_PERIOD_MIN = 16600
NSF_NTSC_PERIOD_MAX = 16700
NSF_PAL_PERIOD_US = 19997
NSF_MAX_FIELD_BYTES = 31


def encode_stamp_field(value: str) -> str:
    """Encode a string identically to lib/nes/nsf.mk's _NSF_ENC macro."""
    return (
        value.replace("%", "%25")
        .replace("|", "%7C")
        .replace(",", "%2C")
        .replace("(", "%28")
        .replace(")", "%29")
    )


def validate_ntsc_period(value: Optional[str]) -> int:
    """Validate optional NTSC PLAY period in microseconds (default 16639)."""
    if value is None:
        return NSF_NTSC_PERIOD_US
    if not value or not value.isascii() or not value.isdigit():
        raise ValueError(
            f"NSF_NTSC_PERIOD must be an unsigned decimal integer in "
            f"{NSF_NTSC_PERIOD_MIN}..{NSF_NTSC_PERIOD_MAX}, got {value!r}"
        )
    period = int(value, 10)
    if not (NSF_NTSC_PERIOD_MIN <= period <= NSF_NTSC_PERIOD_MAX):
        raise ValueError(
            f"NSF_NTSC_PERIOD={period} is outside the allowed NTSC 60 Hz range "
            f"{NSF_NTSC_PERIOD_MIN}..{NSF_NTSC_PERIOD_MAX}"
        )
    return period


def format_nsf_stamp(
    title: str,
    artist: str,
    copyright_str: str,
    xasm_cmd: str,
    xlnk_cmd: str,
    ntsc_period_raw: str = str(NSF_NTSC_PERIOD_US),
    artist_mode: str = "override",
) -> str:
    return (
        "v3|"
        f"{encode_stamp_field(title)}|"
        f"{artist_mode}|{encode_stamp_field(artist)}|"
        f"{encode_stamp_field(copyright_str)}|"
        f"{encode_stamp_field(ntsc_period_raw)}|"
        f"{encode_stamp_field(xasm_cmd)}|"
        f"{encode_stamp_field(xlnk_cmd)}|end\n"
    )


def validate_metadata_field(name: str, value: Optional[str], required: bool = False) -> bytes:
    """Validate an NSF ASCII header text field and return its 32-byte zero-padded form."""
    if value is None:
        if required:
            raise ValueError(f"{name} is missing; set {name} in the project Makefile")
        value = ""
    if required and not value.strip():
        raise ValueError(f"{name} must not be empty or blank")
    for idx, ch in enumerate(value):
        code = ord(ch)
        if code < 0x20 or code > 0x7E:
            raise ValueError(
                f"{name} contains non-printable or non-ASCII character U+{code:04X} at index {idx} "
                "(only printable ASCII 0x20..0x7E is allowed)"
            )
    raw = value.encode("ascii")
    if len(raw) > NSF_MAX_FIELD_BYTES:
        raise ValueError(
            f"{name} is {len(raw)} bytes ({value!r}), exceeding the {NSF_MAX_FIELD_BYTES}-byte "
            "maximum (32 bytes including terminating NUL)"
        )
    return raw.ljust(32, b"\x00")


def pack_nsf_header(
    load_addr: int,
    title: Optional[str],
    artist: Optional[str],
    copyright_str: Optional[str],
    ntsc_period: int = NSF_NTSC_PERIOD_US,
) -> bytes:
    if not (0x8000 <= load_addr <= 0xFFF9):
        raise ValueError(f"Unsupported NSF LOAD address: ${load_addr:04X}")
    if not (NSF_NTSC_PERIOD_MIN <= ntsc_period <= NSF_NTSC_PERIOD_MAX):
        raise ValueError(
            f"NSF_NTSC_PERIOD={ntsc_period} is outside {NSF_NTSC_PERIOD_MIN}..{NSF_NTSC_PERIOD_MAX}"
        )
    title_bytes = validate_metadata_field("NSF_TITLE", title, required=True)
    artist_bytes = validate_metadata_field("NSF_ARTIST", artist, required=False)
    copyright_bytes = validate_metadata_field("NSF_COPYRIGHT", copyright_str, required=False)
    header = struct.pack(
        NSF_HEADER_FMT,
        NSF_MAGIC,
        NSF_VERSION,
        1,
        1,
        load_addr,
        load_addr,
        load_addr + 3,
        title_bytes,
        artist_bytes,
        copyright_bytes,
        ntsc_period,
        NSF_PAL_PERIOD_US,
    )
    assert len(header) == NSF_HEADER_SIZE
    return header


def parse_nsf_header(data: bytes) -> dict:
    """Decode and return all 128-byte NSF v1 header fields."""
    if len(data) < NSF_HEADER_SIZE:
        raise ValueError(f"NSF file too small ({len(data)} < {NSF_HEADER_SIZE} bytes)")
    magic, version, total_songs, start_song, load_addr, init_addr, play_addr = struct.unpack_from(
        "<5sBBBHHH", data, 0
    )
    title_raw = data[0x0E:0x2E]
    artist_raw = data[0x2E:0x4E]
    copyright_raw = data[0x4E:0x6E]
    ntsc_period = struct.unpack_from("<H", data, 0x6E)[0]
    banks = list(data[0x70:0x78])
    pal_period = struct.unpack_from("<H", data, 0x78)[0]
    region = data[0x7A]
    expansion = data[0x7B]
    reserved = list(data[0x7C:0x80])
    return {
        "magic": magic,
        "version": version,
        "total_songs": total_songs,
        "start_song": start_song,
        "load_addr": load_addr,
        "init_addr": init_addr,
        "play_addr": play_addr,
        "title_raw": title_raw,
        "artist_raw": artist_raw,
        "copyright_raw": copyright_raw,
        "title": title_raw.split(b"\x00", 1)[0].decode("ascii", errors="replace"),
        "artist": artist_raw.split(b"\x00", 1)[0].decode("ascii", errors="replace"),
        "copyright": copyright_raw.split(b"\x00", 1)[0].decode("ascii", errors="replace"),
        "ntsc_period": ntsc_period,
        "banks": banks,
        "pal_period": pal_period,
        "region": region,
        "expansion": expansion,
        "reserved": reserved,
    }


def _parse_num(token: str) -> int:
    return int(token[1:], 16) if token.startswith("$") else int(token, 0)


def extract_link_layout(link_script: str, objects: List[str]) -> dict:
    """Extract RAM ranges, single mapped PRG bank, and DMC pad address from link.s."""
    cmds = xorobj2.parse_link_script(link_script)
    ram_ranges: List[Tuple[int, int]] = []
    prg_banks: List[Tuple[int, int, int]] = []  # (cmd_idx, origin, size)

    for idx, (kind, kv) in enumerate(cmds):
        if kind == "ram":
            if "start" not in kv or "end" not in kv:
                raise ValueError(f"Malformed ram directive in {link_script}: {kv}")
            start = _parse_num(kv["start"])
            end = _parse_num(kv["end"])
            if not (0 <= start < end <= 0x0800):
                raise ValueError(
                    f"Unsupported RAM range ${start:04X}..${end:04X} in {link_script}"
                )
            ram_ranges.append((start, end))
        elif kind == "bank" and "origin" in kv:
            if "size" not in kv:
                raise ValueError(f"Bank missing size in {link_script}: {kv}")
            origin = _parse_num(kv["origin"])
            size = _parse_num(kv["size"])
            prg_banks.append((idx, origin, size))

    if not ram_ranges:
        raise ValueError(f"No ram{{...}} ranges found in {link_script}")
    if len(prg_banks) != 1:
        raise ValueError(
            f"Expected exactly 1 mapped PRG bank in {link_script}, found {len(prg_banks)}"
        )

    bank_idx, prg_origin, prg_size = prg_banks[0]
    if prg_origin not in (0x8000, 0xC000) or prg_origin + prg_size != 0x10000:
        raise ValueError(
            f"Unsupported PRG bank layout origin=${prg_origin:04X} size=${prg_size:04X} "
            f"in {link_script} (expected $C000/$4000 or $8000/$8000 ending at $10000)"
        )

    # Scan directives belonging to this PRG bank (up to any subsequent bank{} directive).
    prg_cmds: List[Tuple[str, Dict[str, str]]] = []
    for kind, kv in cmds[bank_idx + 1 :]:
        if kind == "bank":
            break
        prg_cmds.append((kind, kv))

    dmc_indices = [
        i for i, (kind, kv) in enumerate(prg_cmds)
        if kind == "link" and kv.get("file") == "dmcdata.o"
    ]
    if len(dmc_indices) > 1:
        raise ValueError(f"Multiple link{{file=dmcdata.o}} directives in {link_script}")

    want_dmc = "dmcdata.o" in objects
    dmc_origin: Optional[int] = None
    if dmc_indices:
        if not want_dmc:
            raise ValueError(
                f"{link_script} links dmcdata.o, but dmcdata.o was omitted from --objects"
            )
        di = dmc_indices[0]
        if di == 0 or prg_cmds[di - 1][0] != "pad" or "origin" not in prg_cmds[di - 1][1]:
            raise ValueError(
                f"link{{file=dmcdata.o}} in {link_script} is not immediately preceded by pad{{origin=...}}"
            )
        dmc_origin = _parse_num(prg_cmds[di - 1][1]["origin"])
        if dmc_origin < 0xC000 or dmc_origin >= 0x10000 or ((dmc_origin - 0xC000) % 64) != 0:
            raise ValueError(
                f"Invalid DMC pad origin ${dmc_origin:04X} in {link_script} "
                "(must be 64-byte aligned in $C000..$FFC0)"
            )
    elif want_dmc:
        raise ValueError(
            f"dmcdata.o was passed in --objects, but {link_script} has no padded link{{file=dmcdata.o}}"
        )

    return {
        "ram_ranges": ram_ranges,
        "prg_origin": prg_origin,
        "prg_size": prg_size,
        "dmc_origin": dmc_origin,
    }


def link_script_text(layout: dict, output: str, non_dmc_objs: List[str],
                     dmc_obj_rel: Optional[str]) -> str:
    """Describe the same PRG to both the NSF linker and the catalog reader."""
    lines: List[str] = []
    for r_start, r_end in layout["ram_ranges"]:
        lines.append(f"ram{{start=${r_start:04X},end=${r_end:04X}}}")
    lines.append(f"output{{file={output}}}")
    lines.append(f"bank{{size=${layout['prg_size']:04X},origin=${layout['prg_origin']:04X}}}")
    for obj in non_dmc_objs:
        lines.append(f"link{{file={obj}}}")
    if layout["dmc_origin"] is not None:
        assert dmc_obj_rel is not None
        lines.append(f"pad{{origin=${layout['dmc_origin']:04X}}}")
        lines.append(f"link{{file={dmc_obj_rel}}}")
    return "\n".join(lines) + "\n"


def _target_file_mode(output_path: str) -> int:
    try:
        st = os.lstat(output_path)
    except FileNotFoundError:
        mask = os.umask(0)
        os.umask(mask)
        return 0o666 & ~mask
    if not stat.S_ISREG(st.st_mode):
        raise ValueError(f"Refusing to overwrite non-regular file: {output_path}")
    return stat.S_IMODE(st.st_mode)


def build_nsf(
    link_script: str,
    output_path: str,
    objects: List[str],
    title: Optional[str],
    artist: Optional[str],
    copyright_str: Optional[str],
    xlnk_cmd: str,
    stamp_path: Optional[str] = None,
    xasm_cmd: str = "",
    ntsc_period_raw: Optional[str] = None,
    registry_stamp: Optional[str] = None,
) -> dict:
    if not objects:
        raise ValueError("No input object files specified")
    if os.path.basename(objects[0]) != "nsf.o":
        raise ValueError(f"First linked object must be nsf.o, got {objects[0]!r}")
    if len(set(objects)) != len(objects):
        raise ValueError(f"Duplicate input object files specified: {objects}")

    out_abs = os.path.abspath(output_path)
    out_dir = os.path.dirname(out_abs)
    link_abs = os.path.abspath(link_script)
    stamp_abs: Optional[str] = None
    if stamp_path:
        stamp_abs = stamp_path if os.path.isabs(stamp_path) else os.path.join(out_dir, stamp_path)
        _target_file_mode(stamp_abs)

    # Check destination type and metadata before linking or creating staging files.
    target_mode = _target_file_mode(out_abs)
    layout = extract_link_layout(link_abs, [os.path.basename(o) for o in objects])
    ntsc_period = validate_ntsc_period(ntsc_period_raw)
    stamp_period_raw = str(NSF_NTSC_PERIOD_US) if ntsc_period_raw is None else ntsc_period_raw
    if registry_stamp == "":
        raise ValueError("missing project registry checksum")
    header_artist = projects.default_nsf_artist(out_dir) if registry_stamp is not None else artist
    header = pack_nsf_header(
        layout["prg_origin"], title, header_artist, copyright_str, ntsc_period=ntsc_period
    )

    resolved_objs: List[Tuple[str, str]] = []  # (basename, link_path_rel_to_out_dir)
    for obj in objects:
        obj_abs = os.path.abspath(obj)
        if not os.path.isfile(obj_abs):
            obj_alt = os.path.join(out_dir, obj)
            if os.path.isfile(obj_alt):
                obj_abs = os.path.abspath(obj_alt)
            else:
                raise FileNotFoundError(f"Missing input object file: {obj}")
        resolved_objs.append((os.path.basename(obj_abs), os.path.relpath(obj_abs, out_dir)))

    # Preserve caller order for non-DMC objects, placing padded dmcdata.o at the end.
    non_dmc_objs = [rel for base, rel in resolved_objs if base != "dmcdata.o"]
    dmc_obj_rel = next((rel for base, rel in resolved_objs if base == "dmcdata.o"), None)

    xlnk_argv = shlex.split(xlnk_cmd)
    if not xlnk_argv:
        raise ValueError("XLNK command must not be empty")

    stage_dir = tempfile.mkdtemp(prefix=".nsf_stage_", dir=out_dir)
    try:
        stage_rel = os.path.basename(stage_dir)
        staged_prg_rel = os.path.join(stage_rel, "prg.bin")
        staged_link_rel = os.path.join(stage_rel, "nsf.link")
        staged_prg_abs = os.path.join(stage_dir, "prg.bin")
        staged_link_abs = os.path.join(stage_dir, "nsf.link")
        staged_nsf_abs = os.path.join(stage_dir, "out.nsf")

        with open(staged_link_abs, "w", encoding="utf-8") as f:
            f.write(link_script_text(layout, staged_prg_rel, non_dmc_objs, dmc_obj_rel))

        res = subprocess.run(
            xlnk_argv + [staged_link_rel],
            cwd=out_dir,
            capture_output=True,
            text=True,
        )
        if res.returncode != 0:
            detail = (res.stderr or res.stdout).strip()
            raise RuntimeError(
                f"NSF link failed ({' '.join(xlnk_argv + [staged_link_rel])}): {detail}"
            )

        if not os.path.isfile(staged_prg_abs):
            raise RuntimeError(f"Linker did not produce staged PRG image: {staged_prg_abs}")

        with open(staged_prg_abs, "rb") as f:
            prg = f.read()

        if len(prg) != layout["prg_size"]:
            raise RuntimeError(
                f"Linked PRG size mismatch: got {len(prg)} bytes, expected {layout['prg_size']}"
            )

        # Verify the two 3-byte absolute JMP entry vectors at LOAD and LOAD+3.
        if len(prg) < 6 or prg[0] != 0x4C or prg[3] != 0x4C:
            raise RuntimeError(
                f"NSF entry table does not start with two 6502 JMP instructions: "
                f"{prg[:6].hex()}"
            )
        init_target = prg[1] | (prg[2] << 8)
        play_target = prg[4] | (prg[5] << 8)
        min_code = layout["prg_origin"] + 6
        if not (min_code <= init_target < 0x10000 and min_code <= play_target < 0x10000):
            raise RuntimeError(
                f"NSF JMP targets out of PRG range [${min_code:04X}, $FFFF]: "
                f"init=${init_target:04X}, play=${play_target:04X}"
            )

        # Resolve the PRG with the exact object order and RAM map used by xlnk.
        if "songtable.o" in non_dmc_objs:
            linked = xorobj2.resolve_project(out_dir, staged_link_abs)
            xorobj2.check_song_headers(linked, out_dir)

        nsf_bytes = header + prg
        expected_total = NSF_HEADER_SIZE + layout["prg_size"]
        if len(nsf_bytes) != expected_total:
            raise RuntimeError(
                f"NSF total size mismatch: {len(nsf_bytes)} != {expected_total}"
            )

        # Stage both the NSF and its metadata/flag stamp before publishing either.
        with open(staged_nsf_abs, "wb") as f:
            f.write(nsf_bytes)
            f.flush()
        os.chmod(staged_nsf_abs, target_mode)

        staged_stamp_abs: Optional[str] = None
        had_prev_stamp = False
        prev_stamp_bytes: Optional[bytes] = None
        prev_stamp_mode: Optional[int] = None
        if stamp_abs:
            try:
                st_stamp = os.lstat(stamp_abs)
                had_prev_stamp = True
                prev_stamp_mode = stat.S_IMODE(st_stamp.st_mode)
                with open(stamp_abs, "rb") as sf:
                    prev_stamp_bytes = sf.read()
            except FileNotFoundError:
                mask = os.umask(0)
                os.umask(mask)
                prev_stamp_mode = 0o666 & ~mask

            stamp_text = format_nsf_stamp(
                title or "",
                registry_stamp if registry_stamp is not None else (artist or ""),
                copyright_str or "",
                xasm_cmd,
                xlnk_cmd,
                ntsc_period_raw=stamp_period_raw,
                artist_mode="registry" if registry_stamp is not None else "override",
            )
            staged_stamp_abs = os.path.join(stage_dir, "stamp.flags")
            with open(staged_stamp_abs, "w", encoding="utf-8") as f:
                f.write(stamp_text)
                f.flush()
            os.chmod(staged_stamp_abs, prev_stamp_mode)

        # Publish the stamp first and the NSF last. If publishing the stamp fails,
        # out_abs is untouched (preserving it even under Make's .DELETE_ON_ERROR).
        # If publishing out_abs fails afterward, roll back or remove the stamp so
        # make -q never falsely reports the failed build as up to date.
        if stamp_abs and staged_stamp_abs:
            os.replace(staged_stamp_abs, stamp_abs)
        try:
            os.replace(staged_nsf_abs, out_abs)
        except Exception:
            if stamp_abs:
                try:
                    if had_prev_stamp and prev_stamp_bytes is not None:
                        restore_stamp = os.path.join(stage_dir, "restore.flags")
                        with open(restore_stamp, "wb") as rf:
                            rf.write(prev_stamp_bytes)
                            rf.flush()
                        if prev_stamp_mode is not None:
                            os.chmod(restore_stamp, prev_stamp_mode)
                        os.replace(restore_stamp, stamp_abs)
                    else:
                        os.unlink(stamp_abs)
                except OSError:
                    try:
                        os.unlink(stamp_abs)
                    except OSError:
                        pass
            raise

        return {
            "output": out_abs,
            "size": len(nsf_bytes),
            "load_addr": layout["prg_origin"],
            "init_addr": layout["prg_origin"],
            "play_addr": layout["prg_origin"] + 3,
            "init_target": init_target,
            "play_target": play_target,
            "dmc_origin": layout["dmc_origin"],
        }
    finally:
        shutil.rmtree(stage_dir, ignore_errors=True)


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="Link and package an NTSC NSF v1 file")
    ap.add_argument("--link-script", default="link.s", help="Project link.s path")
    ap.add_argument("--output", required=True, help="Destination .nsf file path")
    ap.add_argument("--stamp", default=None, help="Optional Make flag/metadata stamp path")
    ap.add_argument("--xlnk", default=None, help="Linker command (defaults to NSF_XLNK or xlnk)")
    ap.add_argument("--registry-stamp", help="Use the project artist and stamp the registry checksum")
    ap.add_argument("--objects", nargs="+", required=True, help="Ordered audio object files")
    args = ap.parse_args(argv)

    title = os.environ.get("NSF_TITLE")
    artist = os.environ.get("NSF_ARTIST", "")
    copyright_str = os.environ.get("NSF_COPYRIGHT", "")
    ntsc_period_raw = os.environ.get("NSF_NTSC_PERIOD")
    xlnk_cmd = args.xlnk if args.xlnk is not None else os.environ.get("NSF_XLNK", "xlnk")
    xasm_cmd = os.environ.get("NSF_XASM", "")

    try:
        build_nsf(
            link_script=args.link_script,
            output_path=args.output,
            objects=args.objects,
            title=title,
            artist=artist,
            copyright_str=copyright_str,
            xlnk_cmd=xlnk_cmd,
            stamp_path=args.stamp,
            xasm_cmd=xasm_cmd,
            ntsc_period_raw=ntsc_period_raw,
            registry_stamp=args.registry_stamp,
        )
    except Exception as exc:
        print(f"build_nsf: error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
