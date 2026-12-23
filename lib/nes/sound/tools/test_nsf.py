#!/usr/bin/env python3
"""Automated build, header, layout, dependency, cleanup, and FCEUX playback
regression tests for `make nsf` across all NES music projects."""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import gzip
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from typing import Dict, List, Optional, Tuple

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

import build_nsf
import projects as proj_reg
import verify_sound
import xorobj2

EXPECTED_PROJECTS: Dict[str, dict] = proj_reg.PROJECT_SPECS

# Independent checks for the bylines previously set in project Makefiles.
NSF_BYLINES = {
    "deadlock": "Elwood / arr. Kent Hansen",
    "inferiority-complex": "Elwood / arr. Kent Hansen",
    "satellite-one": "Purple Motion / arr. K.Hansen",
    "super-mario-land-ending": "Hip Tanaka / arr. Kent Hansen",
}

# Linked gaps before each pad in link.s. The last pad is always the vectors.
EXPECTED_ROM_GAPS = {
    "dire-dire-docks": [61, 67],
    "bob-omb-battlefield": [248, 61],
    "mega-jean-trooper": [49],
}


def _run(
    cmd: List[str],
    cwd: str,
    env: Optional[Dict[str, str]] = None,
    check: bool = False,
) -> subprocess.CompletedProcess:
    res = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    if check and res.returncode != 0:
        raise RuntimeError(
            f"Command failed (rc={res.returncode}) in {cwd}: {' '.join(cmd)}\n"
            f"STDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
        )
    return res


def _copy_project_sandbox(root: str, td: str, proj: str) -> Tuple[str, str]:
    sim_root = os.path.join(td, f"repo_{proj}")
    shutil.copytree(os.path.join(root, "lib"), os.path.join(sim_root, "lib"))
    shutil.copytree(os.path.join(root, "music", proj), os.path.join(sim_root, "music", proj))
    pdir = os.path.join(sim_root, "music", proj)
    _run(["make", "clean-build"], cwd=pdir, check=True)
    return sim_root, pdir


def _assert_zero_padded_ascii(raw: bytes, expected: str, field_name: str, proj: str) -> None:
    if len(raw) != 32:
        raise RuntimeError(f"{proj}: {field_name} length {len(raw)} != 32")
    exp_bytes = expected.encode("ascii")
    if len(exp_bytes) > 31:
        raise RuntimeError(f"{proj}: expected {field_name} exceeds 31 bytes")
    expected_raw = exp_bytes.ljust(32, b"\x00")
    if raw != expected_raw:
        raise RuntimeError(
            f"{proj}: {field_name} bytes mismatch: "
            f"got {raw!r}, expected {expected_raw!r}"
        )


def verify_nsf_binary(
    proj: str,
    nsf_path: str,
    rom_dir: Optional[str] = None,
    expected_title: Optional[str] = None,
    expected_artist: Optional[str] = None,
    expected_copyright: Optional[str] = None,
    expected_ntsc_period: Optional[int] = None,
) -> dict:
    spec = EXPECTED_PROJECTS[proj]
    data = open(nsf_path, "rb").read()
    if len(data) != spec["nsf_bytes"]:
        raise RuntimeError(
            f"{proj}: NSF size {len(data)} != expected {spec['nsf_bytes']}"
        )

    hdr = build_nsf.parse_nsf_header(data)
    if hdr["magic"] != b"NESM\x1a":
        raise RuntimeError(f"{proj}: bad NSF magic {hdr['magic']!r}")
    if hdr["version"] != 1 or hdr["total_songs"] != 1 or hdr["start_song"] != 1:
        raise RuntimeError(
            f"{proj}: bad version/tracks: v={hdr['version']} total={hdr['total_songs']} start={hdr['start_song']}"
        )
    exp_load = spec["load_addr"]
    if (
        hdr["load_addr"] != exp_load
        or hdr["init_addr"] != exp_load
        or hdr["play_addr"] != exp_load + 3
    ):
        raise RuntimeError(
            f"{proj}: bad entry addresses LOAD=${hdr['load_addr']:04X} "
            f"INIT=${hdr['init_addr']:04X} PLAY=${hdr['play_addr']:04X} "
            f"(expected ${exp_load:04X}/${exp_load:04X}/${exp_load + 3:04X})"
        )

    title = spec["title"] if expected_title is None else expected_title
    artist = proj_reg.nsf_artist(spec) if expected_artist is None else expected_artist
    copyright_s = spec.get("copyright", "") if expected_copyright is None else expected_copyright
    ntsc_period = (
        spec.get("ntsc_period", build_nsf.NSF_NTSC_PERIOD_US)
        if expected_ntsc_period is None
        else expected_ntsc_period
    )
    _assert_zero_padded_ascii(hdr["title_raw"], title, "title", proj)
    _assert_zero_padded_ascii(hdr["artist_raw"], artist, "artist", proj)
    _assert_zero_padded_ascii(hdr["copyright_raw"], copyright_s, "copyright", proj)

    if hdr["ntsc_period"] != ntsc_period:
        raise RuntimeError(f"{proj}: NTSC period {hdr['ntsc_period']} != {ntsc_period}")
    if hdr["banks"] != [0] * 8:
        raise RuntimeError(f"{proj}: non-zero bank registers {hdr['banks']}")
    if hdr["pal_period"] != 19997:
        raise RuntimeError(f"{proj}: PAL period {hdr['pal_period']} != 19997")
    if hdr["region"] != 0 or hdr["expansion"] != 0 or hdr["reserved"] != [0] * 4:
        raise RuntimeError(
            f"{proj}: non-zero flags region={hdr['region']} exp={hdr['expansion']} res={hdr['reserved']}"
        )

    prg = data[build_nsf.NSF_HEADER_SIZE :]
    if prg[0] != 0x4C or prg[3] != 0x4C:
        raise RuntimeError(f"{proj}: PRG does not start with two JMPs: {prg[:6].hex()}")
    init_target = prg[1] | (prg[2] << 8)
    play_target = prg[4] | (prg[5] << 8)
    if not (exp_load + 6 <= init_target < 0x10000 and exp_load + 6 <= play_target < 0x10000):
        raise RuntimeError(
            f"{proj}: JMP targets out of range: init=${init_target:04X} play=${play_target:04X}"
        )
    if init_target == play_target:
        raise RuntimeError(f"{proj}: INIT and PLAY JMPs share target ${init_target:04X}")

    dmc_report = None
    gaps = None
    if rom_dir is not None:
        if spec.get("rom"):
            rom_info = xorobj2.resolve_project(rom_dir)
            parts = xorobj2.check_song_headers(rom_info, rom_dir)
            if len(parts) != 1 + int(spec["two_song"]):
                raise RuntimeError(f"{proj}: incorrect part count")
            gaps = [pad["gap_bytes"] for pad in rom_info["pads"]]
            if proj in EXPECTED_ROM_GAPS and gaps != EXPECTED_ROM_GAPS[proj]:
                raise RuntimeError(f"{proj}: linked gaps changed from {EXPECTED_ROM_GAPS[proj]} to {gaps}")
            if spec["dmc_base"] is not None:
                if not rom_info["dmc"]:
                    raise RuntimeError(f"{proj}: expected DMC span in ROM at ${spec['dmc_base']:04X}")
                d_start = rom_info["dmc"]["start_pc"]
                d_size = rom_info["dmc"]["size"]
                if d_start != spec["dmc_base"]:
                    raise RuntimeError(
                        f"{proj}: DMC start ${d_start:04X} != expected ${spec['dmc_base']:04X}"
                    )
                nsf_slice = prg[d_start - exp_load : d_start - exp_load + d_size]
                nsf_dmc_sha = hashlib.sha256(nsf_slice).hexdigest()
                if nsf_dmc_sha != rom_info["dmc"]["sha256"]:
                    raise RuntimeError(
                        f"{proj}: NSF DMC span hash {nsf_dmc_sha} != ROM {rom_info['dmc']['sha256']}"
                    )
                dmc_report = {
                    "base": f"${d_start:04X}",
                    "bytes": d_size,
                    "sha256": nsf_dmc_sha,
                }
            elif rom_info["dmc"] is not None:
                raise RuntimeError(f"{proj}: unexpected DMC span in non-DMC project")
        elif spec["dmc_base"] is not None:
            dmc_info = xorobj2.resolve_nsf_dmc(rom_dir, prg, exp_load, spec["dmc_base"])
            dmc_report = {
                "base": f"${dmc_info['start_pc']:04X}",
                "bytes": dmc_info["size"],
                "sha256": dmc_info["sha256"],
            }

    return {
        "project": proj,
        "nsf": os.path.basename(nsf_path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "load_addr": f"${exp_load:04X}",
        "init_target": f"${init_target:04X}",
        "play_target": f"${play_target:04X}",
        "ntsc_period": hdr["ntsc_period"],
        "title": hdr["title"],
        "artist": hdr["artist"],
        "copyright": hdr["copyright"],
        "dmc": dmc_report,
        "rom_gaps": gaps,
    }


def _check_literal_speed_switch(original: bytes, alternate: bytes) -> None:
    """The single-part NSF fixtures must differ only in header byte 6."""
    diff = [i for i, (a, b) in enumerate(zip(original, alternate)) if a != b]
    if len(original) != len(alternate) or len(diff) != 1:
        raise RuntimeError("Expected one changed NSF timing byte")
    flag = diff[0]
    load = build_nsf.parse_nsf_header(original)["load_addr"]
    header = flag - 6
    # The null slot and one-based pointer precede the only header.
    address = load + header - build_nsf.NSF_HEADER_SIZE
    if (header < build_nsf.NSF_HEADER_SIZE + 4 or
            original[header - 4:header] != bytes(2) + address.to_bytes(2, "little") or
            original[flag] != 1 or alternate[flag] != 0):
        raise RuntimeError("Expected NO_SPEED_ADJUSTMENT to clear the header's extra tick")


def run_build_and_header_tests(root: str, projects: List[str]) -> dict:
    """Comprehensive NSF build, header, layout, metadata, dependency,
    reproducibility, failure-safety, and cleanup tests."""
    report: Dict[str, object] = {"projects": {}}

    # 1) Fresh NSF builds in the working tree:
    #    - For ROM+NSF projects: build `make nsf` first (verifying gfx tools never run),
    #      then build ROM and confirm NSF stays untouched and DMC spans match.
    #    - For NSF-only projects: plain `make` must default to building the NSF with no
    #      ROM produced, and both `make -q` and `make -q <nsf>` must exit 0.
    for proj in projects:
        pdir = os.path.join(root, "music", proj)
        spec = EXPECTED_PROJECTS[proj]
        _run(["make", "clean-build"], cwd=pdir, check=True)
        nsf_path = os.path.join(pdir, spec["nsf"])

        if spec.get("rom"):
            env = os.environ.copy()
            if spec.get("uses_gfx_tools"):
                with tempfile.TemporaryDirectory(prefix="no_gfx_") as fake_td:
                    for tool in ("packchr", "packnam"):
                        tp = os.path.join(fake_td, tool)
                        with open(tp, "w", encoding="utf-8") as f:
                            f.write(f"#!/bin/sh\necho '{tool} must not run during make nsf' >&2\nexit 99\n")
                        os.chmod(tp, 0o755)
                    env["PATH"] = fake_td + os.pathsep + env.get("PATH", "")
                    _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", "nsf"], cwd=pdir, env=env, check=True)
                for forbidden in ("packchr.chr", "packchr.nam", "packnam.dat", "main.o"):
                    if os.path.exists(os.path.join(pdir, forbidden)):
                        raise RuntimeError(f"{proj} make nsf created unrelated artifact: {forbidden}")
            else:
                _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", "nsf"], cwd=pdir, check=True)

            first_sha = verify_sound.sha256_file(nsf_path)

            rq = _run(["make", "-q", "-o", "song.inc", "-o", "song2.inc", spec["nsf"]], cwd=pdir)
            if rq.returncode != 0:
                raise RuntimeError(f"{proj}: make -q {spec['nsf']} returned {rq.returncode} after fresh build")

            _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc"], cwd=pdir, check=True)
            info = verify_nsf_binary(proj, nsf_path, rom_dir=pdir)
            if info["sha256"] != first_sha:
                raise RuntimeError(f"{proj}: building ROM unexpectedly altered {spec['nsf']}")
            rq_after_rom = _run(["make", "-q", "-o", "song.inc", "-o", "song2.inc", spec["nsf"]], cwd=pdir)
            if rq_after_rom.returncode != 0:
                raise RuntimeError(f"{proj}: {spec['nsf']} became stale after ROM build")

            _run(["make", "clean-build"], cwd=pdir, check=True)
            _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", spec["rom"], spec["nsf"]], cwd=pdir, check=True)
            mixed_sha = verify_sound.sha256_file(nsf_path)
            if mixed_sha != first_sha:
                raise RuntimeError(
                    f"{proj}: mixed parallel rebuild NSF hash {mixed_sha} != fresh NSF hash {first_sha}"
                )
        else:
            # NSF-only project: plain `make` builds the standalone NSF with no .nes output.
            _run(["make", "-j4", "-o", "song.inc"], cwd=pdir, check=True)
            nes_files = [fn for fn in os.listdir(pdir) if fn.endswith(".nes")]
            if nes_files:
                raise RuntimeError(f"{proj}: NSF-only project produced unexpected ROM(s): {nes_files}")
            first_sha = verify_sound.sha256_file(nsf_path)
            if _run(["make", "-q", "-o", "song.inc"], cwd=pdir).returncode != 0:
                raise RuntimeError(f"{proj}: plain `make -q` reported stale after fresh NSF-only build")
            if _run(["make", "-q", "-o", "song.inc", spec["nsf"]], cwd=pdir).returncode != 0:
                raise RuntimeError(f"{proj}: `make -q {spec['nsf']}` reported stale after fresh NSF-only build")
            info = verify_nsf_binary(proj, nsf_path, rom_dir=pdir,
                                     expected_artist=NSF_BYLINES.get(proj))
            _run(["make", "clean-build"], cwd=pdir, check=True)
            _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=pdir, check=True)
            rebuilt_sha = verify_sound.sha256_file(nsf_path)
            if rebuilt_sha != first_sha:
                raise RuntimeError(
                    f"{proj}: `make nsf` hash {rebuilt_sha} != plain `make` hash {first_sha}"
                )
        report["projects"][proj] = info
    report["fresh_mixed_and_reproducible"] = "ok"

    # 2) Disposable sandbox tests for dry-run/query safety, same-second flags,
    #    missing output recovery, metadata overrides & validation, NSF-only
    #    isolation from ROM, failed rebuild preservation, DMC sample dependency,
    #    song-switch.inc dependency, link.s validation, and cleanup safety.
    with tempfile.TemporaryDirectory(prefix="nsf_hygiene_") as td:
        # --- 2a. bob-omb-battlefield sandbox (has external DMC including Kirby_$FE80.dmc!) ---
        sim_root_b, bdir = _copy_project_sandbox(root, td, "bob-omb-battlefield")
        spec_b = EXPECTED_PROJECTS["bob-omb-battlefield"]
        nsf_b = os.path.join(bdir, spec_b["nsf"])
        rom_b = os.path.join(bdir, spec_b["rom"])

        # Build ONLY plain default ROM first and confirm NSF helper/target does not run!
        _run(["make", "-j4", "-o", "song.inc"], cwd=bdir, check=True)
        for not_built in (spec_b["nsf"], "nsf.o", ".nsf.o.flags", f".{spec_b['nsf']}.flags"):
            if os.path.exists(os.path.join(bdir, not_built)):
                raise RuntimeError(f"Plain `make` unexpectedly created NSF artifact: {not_built}")
        if _run(["make", "-q", "-o", "song.inc"], cwd=bdir).returncode != 0:
            raise RuntimeError("Plain `make -q` reported stale ROM when NSF was not built!")

        # Build NSF alongside ROM
        _run(["make", "-j4", "-o", "song.inc", spec_b["rom"], spec_b["nsf"]], cwd=bdir, check=True)
        orig_nsf_bytes = open(nsf_b, "rb").read()
        orig_rom_sha = verify_sound.sha256_file(rom_b)
        orig_rom_mtime = os.stat(rom_b).st_mtime_ns

        # Dry-run (-n) and query (-q) with changed metadata AND changed flags MUST NOT modify files!
        snap_before = verify_sound._snapshot_dir(bdir)
        for make_args in (
            ["NSF_TITLE=Other Title"],
            ["EXTRA_AFLAGS=-DNO_SPEED_ADJUSTMENT"],
        ):
            r_n = _run(["make", "-n", "-o", "song.inc", spec_b["nsf"]] + make_args, cwd=bdir)
            if r_n.returncode != 0:
                raise RuntimeError(f"make -n failed with {make_args}: {r_n.stderr}")
            r_q = _run(["make", "-q", "-o", "song.inc", spec_b["nsf"]] + make_args, cwd=bdir)
            if r_q.returncode != 1:
                raise RuntimeError(f"make -q expected 1 with {make_args}, got {r_q.returncode}")
            if verify_sound._snapshot_dir(bdir) != snap_before:
                raise RuntimeError(f"make -n/-q modified files with {make_args}!")
        report["dry_run_and_query_nondestructive"] = "ok"

        # Artist data lives outside the project. Changing only the registry
        # must refresh just the NSF header, even in a mixed ROM/NSF build.
        registry = os.path.join(sim_root_b, "lib", "nes", "sound", "tools", "projects.json")
        with open(registry, encoding="utf-8") as f:
            db = json.load(f)
        if orig_nsf_bytes[46:78] != b"Koji Kondo / arr. Kent Hansen".ljust(32, b"\0"):
            raise RuntimeError("missing Koji Kondo credit")
        query = ["make", "-q", "-o", "song.inc", spec_b["nsf"]]
        for name, expected in (("Test Band", "Test Band / arr. Kent Hansen"),
                               ("Koji Kondo", "Koji Kondo / arr. Kent Hansen")):
            _run(query, cwd=bdir, check=True)
            db["projects"]["bob-omb-battlefield"]["credits"] = [name]
            with open(registry, "w", encoding="utf-8") as f:
                json.dump(db, f)
            # Reproduce Make 3.81's same-second timestamp tie on every platform.
            # Keep the NSF newer than its objects so only the byline can invalidate it.
            stamp = os.stat(nsf_b).st_mtime_ns
            os.utime(registry, ns=(stamp, stamp))
            if _run(query, cwd=bdir).returncode != 1:
                raise RuntimeError("same-timestamp artist edit did not invalidate the NSF")
            _run(["make", "-o", "song.inc", spec_b["rom"], "nsf"], cwd=bdir, check=True)
            changed = open(nsf_b, "rb").read()
            if changed != orig_nsf_bytes[:46] + expected.encode().ljust(32, b"\0") + orig_nsf_bytes[78:]:
                raise RuntimeError("registry-only edit did not isolate the NSF artist field")
        _run(["make", "-o", "song.inc", "nsf", "NSF_ARTIST="], cwd=bdir, check=True)
        if open(nsf_b, "rb").read()[46:78] != bytes(32):
            raise RuntimeError("explicit blank artist override ignored")
        _run(["make", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes or os.stat(rom_b).st_mtime_ns != orig_rom_mtime:
            raise RuntimeError("default credit recovery failed or updated ROM")
        report["artist_credits"] = "ok"

        # NSF-only metadata override (spaces, commas, apostrophes + artist/copyright)
        # MUST update NSF and MUST NOT force a ROM rebuild!
        tricky_title = "Don't Stop, Part 1"
        _run(
            [
                "make", "-o", "song.inc", "nsf",
                f"NSF_TITLE={tricky_title}",
                "NSF_ARTIST=Test Arranger",
                "NSF_COPYRIGHT=2026 Example",
            ],
            cwd=bdir,
            check=True,
        )
        verify_nsf_binary(
            "bob-omb-battlefield",
            nsf_b,
            expected_title=tricky_title,
            expected_artist="Test Arranger",
            expected_copyright="2026 Example",
        )
        if verify_sound.sha256_file(rom_b) != orig_rom_sha or os.stat(rom_b).st_mtime_ns != orig_rom_mtime:
            raise RuntimeError("NSF metadata override unexpectedly touched ROM!")
        rq_rom = _run(
            ["make", "-q", "-o", "song.inc", f"NSF_TITLE={tricky_title}", "NSF_ARTIST=Test Arranger"],
            cwd=bdir,
        )
        if rq_rom.returncode != 0:
            raise RuntimeError(f"NSF-only option change marked ROM stale (make -q rc={rq_rom.returncode})!")

        # 31-byte title accepted; 32-byte, blank, control char, non-ASCII, overlong artist/copyright rejected
        # while preserving the last good NSF!
        title_31 = "A" * 31
        _run(["make", "-o", "song.inc", "nsf", f"NSF_TITLE={title_31}"], cwd=bdir, check=True)
        verify_nsf_binary("bob-omb-battlefield", nsf_b, expected_title=title_31)
        last_good_bytes = open(nsf_b, "rb").read()

        invalid_meta_cases = [
            (["NSF_TITLE=" + ("A" * 32)], "NSF_TITLE"),
            (["NSF_TITLE="], "NSF_TITLE"),
            (["NSF_TITLE=   "], "NSF_TITLE"),
            (["NSF_TITLE=Bad\x07Title"], "NSF_TITLE"),
            (["NSF_TITLE=Caf\u00e9"], "NSF_TITLE"),
            (["NSF_ARTIST=" + ("B" * 32)], "NSF_ARTIST"),
            (["NSF_COPYRIGHT=" + ("C" * 32)], "NSF_COPYRIGHT"),
            (["NSF_NTSC_PERIOD="], "NSF_NTSC_PERIOD"),
            (["NSF_NTSC_PERIOD=0"], "NSF_NTSC_PERIOD"),
            (["NSF_NTSC_PERIOD=-1"], "NSF_NTSC_PERIOD"),
            (["NSF_NTSC_PERIOD=8333"], "NSF_NTSC_PERIOD"),
            (["NSF_NTSC_PERIOD=19997"], "NSF_NTSC_PERIOD"),
            (["NSF_NTSC_PERIOD=65536"], "NSF_NTSC_PERIOD"),
            (["NSF_NTSC_PERIOD=abc"], "NSF_NTSC_PERIOD"),
        ]
        for bad_args, expected_field in invalid_meta_cases:
            res_bad = _run(["make", "-o", "song.inc", "nsf"] + bad_args, cwd=bdir)
            if res_bad.returncode == 0:
                raise RuntimeError(f"Invalid metadata unexpectedly succeeded: {bad_args}")
            if expected_field not in (res_bad.stderr + res_bad.stdout):
                raise RuntimeError(
                    f"Diagnostic for {bad_args} did not name {expected_field}: {res_bad.stderr}"
                )
            if open(nsf_b, "rb").read() != last_good_bytes:
                raise RuntimeError(f"Failed metadata build {bad_args} corrupted previous NSF!")
            leftovers = [f for f in os.listdir(bdir) if f.startswith(".nsf_stage_")]
            if leftovers:
                raise RuntimeError(f"Leftover staging dir after {bad_args}: {leftovers}")

        # Valid optional NSF_NTSC_PERIOD override (16666 us) updates header + stamp without touching ROM.
        _run(["make", "-o", "song.inc", "nsf", "NSF_NTSC_PERIOD=16666"], cwd=bdir, check=True)
        verify_nsf_binary("bob-omb-battlefield", nsf_b, expected_ntsc_period=16666)
        if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"], "NSF_NTSC_PERIOD=16666"], cwd=bdir).returncode != 0:
            raise RuntimeError("NSF_NTSC_PERIOD=16666 build was not up-to-date on make -q!")
        if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"]], cwd=bdir).returncode != 1:
            raise RuntimeError("Switching NSF_NTSC_PERIOD back to default did not invalidate NSF stamp!")
        if verify_sound.sha256_file(rom_b) != orig_rom_sha or os.stat(rom_b).st_mtime_ns != orig_rom_mtime:
            raise RuntimeError("NSF_NTSC_PERIOD override unexpectedly touched ROM!")
        report["metadata_validation_and_isolation"] = "ok"

        # Restore default NSF and verify exact bytes return
        _run(["make", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Restoring default metadata did not reproduce original NSF!")

        # Verify _assert_zero_padded_ascii mismatch diagnostic raises RuntimeError (not TypeError).
        try:
            _assert_zero_padded_ascii(b"Wrong" + b"\x00" * 27, "Right", "title", "self-test")
            raise AssertionError("_assert_zero_padded_ascii did not reject mismatched bytes!")
        except RuntimeError as exc:
            assert "bytes mismatch" in str(exc), f"Unexpected mismatch error: {exc}"

        # Failed linker build must preserve previous good NSF and stamp, and retry must succeed!
        res_fail = _run(
            ["make", "-o", "song.inc", "nsf", "XLNK=false", "NSF_TITLE=Should Not Publish"],
            cwd=bdir,
        )
        if res_fail.returncode == 0:
            raise RuntimeError("Simulated failing XLNK=false unexpectedly succeeded!")
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Failed link corrupted previous good NSF!")
        if [f for f in os.listdir(bdir) if f.startswith(".nsf_stage_")]:
            raise RuntimeError("Leftover staging directory after failed XLNK!")
        # Retry with default settings must still report up-to-date (old stamp preserved!)
        if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"]], cwd=bdir).returncode != 0:
            raise RuntimeError("Failed build invalidated previous good NSF stamp!")
        # Retry with the new title (and working linker) must build the new title!
        _run(["make", "-o", "song.inc", "nsf", "NSF_TITLE=Recovered Title"], cwd=bdir, check=True)
        verify_nsf_binary("bob-omb-battlefield", nsf_b, expected_title="Recovered Title")
        _run(["make", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        report["failed_build_preserves_nsf"] = "ok"

        # Late publication failures (through real Make with .DELETE_ON_ERROR active):
        #   (a) failing stamp publish (different second and same second)
        #   (b) failing final NSF publish after stamp publish (verifying stamp rollback)
        #   (c) failing final NSF publish when no prior stamp existed (verifying stamp removal)
        stamp_b = os.path.join(bdir, f".{spec_b['nsf']}.flags")
        orig_stamp_bytes = open(stamp_b, "rb").read()
        fail_driver = os.path.join(td, "fail_publish_driver.py")
        with open(fail_driver, "w", encoding="utf-8") as f:
            f.write(
                "import os, runpy, sys\n"
                "suffix = os.environ['NSF_FAIL_REPLACE_SUFFIX']\n"
                "orig = os.replace\n"
                "def wrapped(src, dst):\n"
                "    if dst.endswith(suffix):\n"
                "        raise PermissionError('simulated late publish failure: ' + dst)\n"
                "    return orig(src, dst)\n"
                "os.replace = wrapped\n"
                "sys.argv = sys.argv[1:]\n"
                "runpy.run_path(sys.argv[0], run_name='__main__')\n"
            )
        fail_wrapper = os.path.join(td, "fail_publish_python.sh")
        with open(fail_wrapper, "w", encoding="utf-8") as f:
            f.write(f"#!/bin/sh\nexec {sys.executable!r} {fail_driver!r} \"$@\"\n")
        os.chmod(fail_wrapper, 0o755)

        time.sleep(1.1)  # Ensure later second so touching nsf_b would trigger Make's .DELETE_ON_ERROR
        for label, suffix, bad_title in (
            ("stamp_publish_diff_sec", f".{spec_b['nsf']}.flags", "Late Fail Stamp 1"),
            ("stamp_publish_same_sec", f".{spec_b['nsf']}.flags", "Late Fail Stamp 2"),
            ("nsf_publish_rollback", spec_b["nsf"], "Late Fail NSF Rollback"),
        ):
            env_f = os.environ.copy()
            env_f["NSF_FAIL_REPLACE_SUFFIX"] = suffix
            res_lp = _run(
                [
                    "make", "-o", "song.inc", "nsf",
                    f"NSF_TITLE={bad_title}",
                    f"NSF_PYTHON={fail_wrapper}",
                ],
                cwd=bdir,
                env=env_f,
            )
            if res_lp.returncode == 0:
                raise RuntimeError(f"Late publish failure ({label}) unexpectedly succeeded!")
            if not os.path.isfile(nsf_b) or open(nsf_b, "rb").read() != orig_nsf_bytes:
                raise RuntimeError(f"Late publish failure ({label}) deleted or corrupted previous NSF!")
            if not os.path.isfile(stamp_b) or open(stamp_b, "rb").read() != orig_stamp_bytes:
                raise RuntimeError(f"Late publish failure ({label}) left mismatched stamp!")
            if [f for f in os.listdir(bdir) if f.startswith(".nsf_stage_")]:
                raise RuntimeError(f"Leftover staging dir after late publish failure ({label})!")
            if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"]], cwd=bdir).returncode != 0:
                raise RuntimeError(f"After {label}, default NSF should still be up-to-date!")
            if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"], f"NSF_TITLE={bad_title}"], cwd=bdir).returncode != 1:
                raise RuntimeError(f"After {label}, failed title {bad_title!r} wrongly reported up-to-date!")

        # Case (c): no prior NSF/stamp -> failed final NSF publish must remove the newly published stamp
        os.unlink(nsf_b)
        os.unlink(stamp_b)
        env_c = os.environ.copy()
        env_c["NSF_FAIL_REPLACE_SUFFIX"] = spec_b["nsf"]
        res_clean_fail = _run(
            ["make", "-o", "song.inc", "nsf", f"NSF_PYTHON={fail_wrapper}"],
            cwd=bdir,
            env=env_c,
        )
        if res_clean_fail.returncode == 0:
            raise RuntimeError("Late NSF publish failure from clean state unexpectedly succeeded!")
        if os.path.exists(nsf_b) or os.path.exists(stamp_b):
            raise RuntimeError("Late NSF publish failure from clean state left NSF or orphan stamp behind!")
        _run(["make", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Clean rebuild after late publish failure did not match original NSF!")
        report["late_publish_failures_safe"] = "ok"

        # Missing NSF file recovery (even while .flags stamp exists)
        os.unlink(nsf_b)
        if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"]], cwd=bdir).returncode != 1:
            raise RuntimeError("make -q reported up-to-date after deleting NSF output!")
        _run(["make", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Rebuilt NSF after deletion did not match original bytes!")
        report["missing_output_recovery"] = "ok"

        # Same-second flag switch, partial nsf.o flag build, and restore
        alt_arg = "EXTRA_AFLAGS=-DNO_SPEED_ADJUSTMENT"
        _run(["make", "clean-build"], cwd=bdir, check=True)
        _run(["make", "-j4", "-o", "song.inc", "nsf", alt_arg], cwd=bdir, check=True)
        clean_alt_bytes = open(nsf_b, "rb").read()
        _check_literal_speed_switch(orig_nsf_bytes, clean_alt_bytes)
        # Same-second restore to default
        _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Same-second NSF flag restore failed!")
        # Partial build of nsf.o with alt flag, then full nsf build in same second
        _run(["make", "-o", "song.inc", "nsf.o", alt_arg], cwd=bdir, check=True)
        if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"], alt_arg], cwd=bdir).returncode != 1:
            raise RuntimeError("After partial nsf.o flag change, make -q reported NSF up-to-date!")
        _run(["make", "-j4", "-o", "song.inc", "nsf", alt_arg], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != clean_alt_bytes:
            raise RuntimeError("NSF build after partial nsf.o flag change retained stale objects!")
        # Force a late failure while restoring the default header. The retry
        # must relink even though all objects already have default flags.
        failed = _run(["make", "-o", "song.inc", "nsf", "XLNK=false"], cwd=bdir)
        if failed.returncode == 0 or open(nsf_b, "rb").read() != clean_alt_bytes:
            raise RuntimeError("Failed timing switch did not preserve the previous NSF")
        _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Retry after failed timing switch did not restore default NSF")
        report["same_second_and_partial_flags"] = "ok"

        # External DMC sample dependency (specifically Kirby_$FE80.dmc with literal $!)
        kirby_path = os.path.join(bdir, "Kirby_$FE80.dmc")
        kirby_orig = open(kirby_path, "rb").read()
        kirby_mod = bytes([kirby_orig[0] ^ 0xFF]) + kirby_orig[1:]
        time.sleep(1.1)
        with open(kirby_path, "wb") as f:
            f.write(kirby_mod)
        if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"]], cwd=bdir).returncode != 1:
            raise RuntimeError("Modifying Kirby_$FE80.dmc did not mark BobOmbBattlefield.nsf out of date!")
        _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() == orig_nsf_bytes:
            raise RuntimeError("Rebuilding after modifying Kirby_$FE80.dmc did not update NSF bytes!")
        # Restore Kirby_$FE80.dmc and rebuild
        time.sleep(1.1)
        with open(kirby_path, "wb") as f:
            f.write(kirby_orig)
        _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Restoring Kirby_$FE80.dmc did not restore original NSF bytes!")
        report["external_dmc_sample_dependency"] = "ok"

        # Common header dependency: modifying lib/nes/common/ptr.h (included by tablecall.asm)
        # MUST trigger incremental NSF rebuild matching a clean NSF build!
        ptr_h_path = os.path.join(sim_root_b, "lib", "nes", "common", "ptr.h")
        ptr_h_orig = open(ptr_h_path, "r", encoding="utf-8").read()
        ptr_h_swapped = ptr_h_orig.replace(
            "lo  .byte   ; low byte\nhi  .byte   ; high byte",
            "hi  .byte   ; high byte\nlo  .byte   ; low byte",
        )
        assert ptr_h_swapped != ptr_h_orig, "Failed to mutate ptr.h layout for dependency test"
        try:
            time.sleep(1.1)
            open(ptr_h_path, "w", encoding="utf-8").write(ptr_h_swapped)
            if _run(["make", "-q", "-o", "song.inc", spec_b["nsf"]], cwd=bdir).returncode != 1:
                raise RuntimeError("Modifying lib/nes/common/ptr.h did not mark NSF out of date!")
            _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
            inc_ptr_bytes = open(nsf_b, "rb").read()
            if inc_ptr_bytes == orig_nsf_bytes:
                raise RuntimeError("Modifying lib/nes/common/ptr.h did not change incremental NSF output!")
            _run(["make", "clean-build"], cwd=bdir, check=True)
            _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
            clean_ptr_bytes = open(nsf_b, "rb").read()
            if inc_ptr_bytes != clean_ptr_bytes:
                raise RuntimeError(
                    "Incremental NSF build after ptr.h change diverged from clean NSF build!"
                )
        finally:
            time.sleep(1.1)
            open(ptr_h_path, "w", encoding="utf-8").write(ptr_h_orig)
            _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Restoring lib/nes/common/ptr.h did not restore original NSF bytes!")
        report["ptr_h_incremental_matches_clean"] = "ok"

        # Unsupported link.s layouts (missing DMC pad, multiple PRG banks) must fail cleanly!
        link_p = os.path.join(bdir, "link.s")
        link_orig = open(link_p, "r", encoding="utf-8").read()
        try:
            # Missing DMC pad before link{file=dmcdata.o}
            time.sleep(1.1)
            no_pad = link_orig.replace("pad{origin=$FB00}\n", "")
            open(link_p, "w", encoding="utf-8").write(no_pad)
            res_np = _run(["make", "-o", "song.inc", "nsf"], cwd=bdir)
            if res_np.returncode == 0:
                raise RuntimeError("Missing DMC pad in link.s was not rejected!")
            if open(nsf_b, "rb").read() != orig_nsf_bytes:
                raise RuntimeError("Rejected link.s corrupted previous good NSF!")
            # Two mapped PRG banks
            two_banks = link_orig.replace(
                "bank{size=$1000}\n", "bank{size=$4000,origin=$8000}\n", 1
            )
            open(link_p, "w", encoding="utf-8").write(two_banks)
            res_tb = _run(["make", "-o", "song.inc", "nsf"], cwd=bdir)
            if res_tb.returncode == 0:
                raise RuntimeError("Multi-bank PRG link.s was not rejected!")
        finally:
            open(link_p, "w", encoding="utf-8").write(link_orig)
        report["unsupported_link_script_rejected"] = "ok"

        # Cleanup safety: clean-build preserves tracked song.inc & unrelated hidden files while removing NSF outputs/stamps
        _run(["make", "-j4", "-o", "song.inc", spec_b["rom"], spec_b["nsf"]], cwd=bdir, check=True)
        inc_before = verify_sound.sha256_file(os.path.join(bdir, "song.inc"))
        sentinel_a = os.path.join(bdir, ".local.flags")
        sentinel_b = os.path.join(bdir, ".other.flags.tmp")
        open(sentinel_a, "wb").write(b"keep-a\n")
        open(sentinel_b, "wb").write(b"keep-b\n")
        _run(["make", "clean-build"], cwd=bdir, check=True)
        for gone in (spec_b["nsf"], "nsf.o", ".nsf.o.flags", f".{spec_b['nsf']}.flags", spec_b["rom"]):
            if os.path.exists(os.path.join(bdir, gone)):
                raise RuntimeError(f"make clean-build left behind {gone}!")
        if verify_sound.sha256_file(os.path.join(bdir, "song.inc")) != inc_before:
            raise RuntimeError("make clean-build modified or removed song.inc!")
        if open(sentinel_a, "rb").read() != b"keep-a\n" or open(sentinel_b, "rb").read() != b"keep-b\n":
            raise RuntimeError("make clean-build deleted unrelated hidden files!")
        # Full `make clean` must also remove NSF artifacts cleanly
        _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        _run(["make", "clean"], cwd=bdir, check=True)
        for gone in (spec_b["nsf"], "nsf.o", ".nsf.o.flags", f".{spec_b['nsf']}.flags"):
            if os.path.exists(os.path.join(bdir, gone)):
                raise RuntimeError(f"make clean left behind {gone}!")
        report["cleanup_safety"] = "ok"

        # --- 2b. wishmaster sandbox: song-switch.inc dependency + mismatched threshold error ---
        w_root, wdir = _copy_project_sandbox(root, td, "wishmaster")
        spec_w = EXPECTED_PROJECTS["wishmaster"]
        _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", spec_w["rom"], spec_w["nsf"]], cwd=wdir, check=True)
        sw_inc = os.path.join(w_root, "lib", "nes", "sound", "song-switch.inc")
        old_main_mt = os.stat(os.path.join(wdir, "main.o")).st_mtime_ns
        old_nsf_mt = os.stat(os.path.join(wdir, "nsf.o")).st_mtime_ns
        time.sleep(1.1)
        os.utime(sw_inc, None)
        if _run(["make", "-q", "-o", "song.inc", "-o", "song2.inc", spec_w["nsf"]], cwd=wdir).returncode != 1:
            raise RuntimeError("Touching song-switch.inc did not invalidate Wishmaster.nsf!")
        _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", spec_w["rom"], spec_w["nsf"]], cwd=wdir, check=True)
        if os.stat(os.path.join(wdir, "main.o")).st_mtime_ns <= old_main_mt:
            raise RuntimeError("Touching song-switch.inc did not rebuild main.o!")
        if os.stat(os.path.join(wdir, "nsf.o")).st_mtime_ns <= old_nsf_mt:
            raise RuntimeError("Touching song-switch.inc did not rebuild nsf.o!")

        # Single-sided SONG1_END_ORDER without SONG2_END_ORDER (and vice versa) must fail assembly!
        for bad_define in ("-DSONG1_END_ORDER=45", "-DSONG2_END_ORDER=39"):
            res_one = _run(
                [
                    "xasm", "--debug",
                    f"-I{os.path.join(w_root, 'lib', 'nes')}",
                    "-I.", "-I./src",
                    bad_define,
                    os.path.join(w_root, "lib", "nes", "sound", "nsf.asm"),
                    "-o", os.path.join(td, "bad_nsf.o"),
                ],
                cwd=wdir,
            )
            if res_one.returncode == 0:
                raise RuntimeError(f"nsf.asm assembled with only {bad_define}!")
        report["song_switch_dependency_and_guard"] = "ok"

        # Both links depend on the same project-local songtable.o. Simulate a
        # newer shared source, then change just the table's part count.
        wmake = ["make", "-o", "song.inc", "-o", "song2.inc"]
        images = [spec_w["rom"], spec_w["nsf"]]
        table_src = "../../lib/nes/sound/songtable.asm"
        for target in ["songtable.o", *images]:
            if _run(wmake + ["-q", target], cwd=wdir).returncode != 0:
                raise RuntimeError(f"{target} stale before the song table dependency test")
            if _run(wmake + ["-q", "-W", table_src, target], cwd=wdir).returncode != 1:
                raise RuntimeError(f"{target} did not depend on {table_src}")

        # An incomplete selector set is now invalid at link time. Compile the
        # one-part object in isolation, then require a normal build to repair it.
        table_obj = os.path.join(wdir, "songtable.o")
        before = verify_sound.sha256_file(table_obj)
        original = [verify_sound.sha256_file(os.path.join(wdir, name)) for name in images]
        _run(wmake + ["SONGTABLE_FLAGS=-DSONGTABLE_HAS_DMC", "songtable.o"], cwd=wdir, check=True)
        if verify_sound.sha256_file(table_obj) == before:
            raise RuntimeError("Removing the second part did not change the song table")
        for target in ["songtable.o", *images]:
            if _run(wmake + ["-q", target], cwd=wdir).returncode != 1:
                raise RuntimeError(f"Partial song table rebuild left {target} falsely up-to-date")
        _run(wmake + ["-j4", *images], cwd=wdir, check=True)
        if [verify_sound.sha256_file(os.path.join(wdir, name)) for name in images] != original:
            raise RuntimeError("Restoring the two-part table did not restore both Wishmaster images")
        # An incomplete two-part table must be rejected even if it links.
        bad_table = _run(wmake + ["SONGTABLE_FLAGS=-DSONGTABLE_HAS_DMC", spec_w["nsf"]], cwd=wdir)
        if bad_table.returncode == 0 or "part count" not in bad_table.stderr:
            raise RuntimeError(f"Missing second header was not rejected: {bad_table.stderr}")
        if verify_sound.sha256_file(os.path.join(wdir, spec_w["nsf"])) != original[1]:
            raise RuntimeError("Invalid song table overwrote the last good NSF")
        report["shared_songtable_dependency_and_flags"] = "ok"

        # --- 2c. NSF-only sandbox hygiene (if any NSF-only project is present in selected projects) ---
        nsf_only_cand = next((p for p in projects if proj_reg.is_nsf_only(p)), None)
        if nsf_only_cand is not None:
            _, ndir = _copy_project_sandbox(root, td, nsf_only_cand)
            spec_n = EXPECTED_PROJECTS[nsf_only_cand]
            nsf_n = os.path.join(ndir, spec_n["nsf"])
            _run(["make", "-j4", "-o", "song.inc"], cwd=ndir, check=True)
            orig_n_bytes = open(nsf_n, "rb").read()
            if _run(["make", "-q", "-o", "song.inc"], cwd=ndir).returncode != 0:
                raise RuntimeError(f"{nsf_only_cand}: plain `make -q` not up-to-date!")

            # Dry-run & query with changed flags / period must be non-destructive
            snap_n = verify_sound._snapshot_dir(ndir)
            period = spec_n.get("ntsc_period", build_nsf.NSF_NTSC_PERIOD_US)
            other_period = 16666 if period == 16639 else 16639
            for margs in (["EXTRA_AFLAGS=-DNO_SPEED_ADJUSTMENT"], [f"NSF_NTSC_PERIOD={other_period}"]):
                if _run(["make", "-n", "-o", "song.inc"] + margs, cwd=ndir).returncode != 0:
                    raise RuntimeError(f"{nsf_only_cand}: make -n failed for {margs}")
                if _run(["make", "-q", "-o", "song.inc"] + margs, cwd=ndir).returncode != 1:
                    raise RuntimeError(f"{nsf_only_cand}: make -q expected 1 for {margs}")
                if verify_sound._snapshot_dir(ndir) != snap_n:
                    raise RuntimeError(f"{nsf_only_cand}: make -n/-q modified files for {margs}")

            # Same-second flag switch, partial build, and restore
            alt_n = "EXTRA_AFLAGS=-DNO_SPEED_ADJUSTMENT"
            _run(["make", "-j4", "-o", "song.inc", alt_n], cwd=ndir, check=True)
            alt_n_bytes = open(nsf_n, "rb").read()
            _check_literal_speed_switch(orig_n_bytes, alt_n_bytes)
            _run(["make", "-o", "song.inc", "nsf.o"], cwd=ndir, check=True)
            if _run(["make", "-q", "-o", "song.inc"], cwd=ndir).returncode != 1:
                raise RuntimeError(f"{nsf_only_cand}: partial nsf.o rebuild left NSF falsely up-to-date!")
            _run(["make", "-j4", "-o", "song.inc"], cwd=ndir, check=True)
            if open(nsf_n, "rb").read() != orig_n_bytes:
                raise RuntimeError(f"{nsf_only_cand}: restore after partial build failed!")

            # Cleanup preserves song.inc and unrelated hidden files
            inc_n_before = verify_sound.sha256_file(os.path.join(ndir, "song.inc"))
            sa = os.path.join(ndir, ".local.flags")
            sb = os.path.join(ndir, ".other.flags.tmp")
            open(sa, "wb").write(b"keep-a\n")
            open(sb, "wb").write(b"keep-b\n")
            _run(["make", "clean-build"], cwd=ndir, check=True)
            for gone in (spec_n["nsf"], "nsf.o", ".nsf.o.flags", f".{spec_n['nsf']}.flags"):
                if os.path.exists(os.path.join(ndir, gone)):
                    raise RuntimeError(f"{nsf_only_cand}: clean-build left behind {gone}!")
            if verify_sound.sha256_file(os.path.join(ndir, "song.inc")) != inc_n_before:
                raise RuntimeError(f"{nsf_only_cand}: clean-build touched song.inc!")
            if open(sa, "rb").read() != b"keep-a\n" or open(sb, "rb").read() != b"keep-b\n":
                raise RuntimeError(f"{nsf_only_cand}: clean-build removed unrelated hidden files!")
            _run(["make", "-j4", "-o", "song.inc"], cwd=ndir, check=True)
            _run(["make", "clean"], cwd=ndir, check=True)
            if os.path.exists(nsf_n) or os.path.exists(os.path.join(ndir, "song.inc")):
                raise RuntimeError(f"{nsf_only_cand}: make clean left behind NSF or song.inc!")
            report["nsf_only_hygiene"] = {"project": nsf_only_cand, "status": "ok"}

    return report


def load_rom_playback_ticks(rom_capture_dir: str, project: str) -> dict:
    """Load the normalized ordered APU writes for ROM frames [passes[0].first_frame .. frames]."""
    with open(os.path.join(rom_capture_dir, "summary.json"), "r", encoding="utf-8") as f:
        summary = json.load(f)
    if project not in summary["projects"]:
        raise RuntimeError(f"Project {project} missing from ROM capture {rom_capture_dir}")
    ent = summary["projects"][project]
    first_frame = int(ent["passes"][0]["first_frame"])
    last_frame = int(ent["frames"])
    trace_p = os.path.join(rom_capture_dir, ent["trace_rel"])

    ticks: List[List[str]] = []
    with gzip.open(trace_p, "rt", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            fr = int(row["frame"])
            if first_frame <= fr <= last_frame:
                ws_str = row["ordered_writes"]
                stripped: List[str] = []
                if ws_str:
                    for tok in ws_str.split():
                        stripped.append(tok.split("@", 1)[0])
                ticks.append(stripped)

    expected_n = last_frame - first_frame + 1
    if len(ticks) != expected_n:
        raise RuntimeError(
            f"{project}: ROM trace yielded {len(ticks)} frames for [{first_frame}..{last_frame}] "
            f"(expected {expected_n})"
        )
    return {
        "project": project,
        "first_frame": first_frame,
        "last_frame": last_frame,
        "play_calls": expected_n,
        "passes": ent["passes"],
        "ticks": ticks,
    }


def compute_play_writes_sha256(ticks: List[List[str]]) -> str:
    h = hashlib.sha256()
    for ws in ticks:
        h.update((" ".join(ws) + "\n").encode("ascii"))
    return h.hexdigest()


def player_trace_lua(symbols: Dict[str, int], output: str) -> str:
    """Optional common observations for the standalone and banked players."""
    return f"""
local trace = assert(io.open({output!r}, "wb"))
local origin, offsets
memory.registerexec({symbols['update_sound']}, 1, function()
  origin = debugger.getcyclescount()
  offsets = {{}}
end)
local function trace_write()
  local elapsed = debugger.getcyclescount() - origin
  offsets[#offsets+1] = string.char(elapsed%256, math.floor(elapsed/256))
end
local function trace_tick()
  -- Keep the part, five groove positions and all five track records.
  -- Exclude only the relocated pattern pointer at bytes 5 and 6.
  trace:write(string.char(memory.readbyte({symbols['current_song']})),
              memory.readbyterange({symbols['tick_bias_pos']},5))
  local tracks = memory.readbyterange({symbols['tracks']},65)
  for i=0,52,13 do
    trace:write(tracks:sub(i+1,i+5), tracks:sub(i+8,i+13))
  end
  trace:write(string.char(#offsets), table.concat(offsets))
end
"""


def capture_nsf_playback(
    nsf_path: str,
    target_plays: int,
    fceux_path: str,
    timeout: int = 180,
    player_symbols: Optional[Dict[str, int]] = None,
) -> dict:
    """Run an actual NSF file in NTSC FCEUX and capture ordered APU writes per PLAY call."""
    nsf_bytes = open(nsf_path, "rb").read()
    hdr = build_nsf.parse_nsf_header(nsf_bytes)
    play_addr = hdr["play_addr"]
    max_frames = target_plays + 600

    with tempfile.TemporaryDirectory(prefix="nsf_fceux_") as td:
        out_csv = os.path.join(td, "nsf_ticks.csv")
        meta_json = os.path.join(td, "meta.json")
        player_path = os.path.join(td, "player.bin")
        lua = f"""
{player_trace_lua(player_symbols, player_path) if player_symbols else ''}
local play_addr = {play_addr}
local target_plays = {target_plays}
local max_frames = {max_frames}

local out = assert(io.open({out_csv!r}, "w"))
out:write("play,writes\\n")

local active = false
local done = false
local play_count = 0
local ticks_written = 0
local cur_writes = {{}}
local plays_this_frame = 0
local first_play_frame = 0

local function on_apu_write(addr, size, val)
  if not active then return end
  if addr == 0x4014 or addr == 0x4016 then return end
  {'trace_write()' if player_symbols else ''}
  cur_writes[#cur_writes + 1] = string.format("%04X=%02X", addr, val)
end
memory.registerwrite(0x4000, 0x18, on_apu_write)

memory.registerexec(play_addr, 1, function()
  if done then return end
  plays_this_frame = plays_this_frame + 1
  if play_count >= 1 then
    {'trace_tick()' if player_symbols else ''}
    out:write(string.format("%d,%s\\n", play_count, table.concat(cur_writes, " ")))
    ticks_written = ticks_written + 1
    cur_writes = {{}}
  end
  play_count = play_count + 1
  if play_count > target_plays then
    active = false
    done = true
    return
  end
  active = true
end)

emu.speedmode("maximum")
local active_frames = 0
local zero_play_frames = 0
local multi_play_frames = 0
local total_frames = 0

for frame = 1, max_frames do
  total_frames = frame
  plays_this_frame = 0
  emu.frameadvance()
  if play_count >= 1 then
    if first_play_frame == 0 then
      first_play_frame = frame
    end
    active_frames = active_frames + 1
    if plays_this_frame == 0 then
      zero_play_frames = zero_play_frames + 1
    elseif plays_this_frame > 1 then
      multi_play_frames = multi_play_frames + 1
    end
  end
  if done then break end
end

active = false
out:close()
{'trace:close()' if player_symbols else ''}

local mf = assert(io.open({meta_json!r}, "w"))
mf:write(string.format(
  '{{"completed":%s,"play_count":%d,"ticks_written":%d,"total_frames":%d,"first_play_frame":%d,"active_frames":%d,"zero_play_frames":%d,"multi_play_frames":%d}}\\n',
  done and "true" or "false",
  play_count,
  ticks_written,
  total_frames,
  first_play_frame,
  active_frames,
  zero_play_frames,
  multi_play_frames
))
mf:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, nsf_path, lua, timeout=timeout)

        with open(meta_json, "r", encoding="utf-8") as f:
            meta = json.load(f)

        ticks: List[List[str]] = []
        with open(out_csv, "r", encoding="utf-8") as f:
            for idx, row in enumerate(csv.DictReader(f), 1):
                pnum = int(row["play"])
                if pnum != idx:
                    raise RuntimeError(f"Non-contiguous NSF PLAY index {pnum} at row {idx}")
                ws = row["writes"].split() if row["writes"] else []
                ticks.append(ws)

        if not meta["completed"]:
            raise RuntimeError(
                f"NSF playback did not reach PLAY {target_plays + 1} within {max_frames} frames: {meta}"
            )
        if meta["ticks_written"] != target_plays or len(ticks) != target_plays:
            raise RuntimeError(
                f"NSF captured {len(ticks)} ticks (meta={meta['ticks_written']}), expected {target_plays}"
            )
        if meta["zero_play_frames"] != 0 or meta["multi_play_frames"] != 0:
            raise RuntimeError(
                f"NSF violated one-PLAY-per-active-frame invariant: {meta}"
            )

        result = {
            "meta": meta,
            "ticks": ticks,
            "play_writes_sha256": compute_play_writes_sha256(ticks),
        }
        if player_symbols:
            with open(player_path, "rb") as stream:
                result["player_trace"] = stream.read()
        return result


def compare_nsf_vs_rom_ticks(
    project: str,
    rom_data: dict,
    nsf_ticks: List[List[str]],
) -> dict:
    """Strict tick-by-tick comparison of ordered APU writes and DMC starts."""
    rom_ticks: List[List[str]] = rom_data["ticks"]
    first_frame: int = rom_data["first_frame"]
    expected_n = len(rom_ticks)

    if len(nsf_ticks) != expected_n:
        raise RuntimeError(
            f"{project}: tick count mismatch (NSF={len(nsf_ticks)} != ROM={expected_n}, "
            f"ROM frames {first_frame}..{rom_data['last_frame']})"
        )

    dmc_starts_rom: List[Tuple[int, int]] = []
    dmc_starts_nsf: List[Tuple[int, int]] = []

    for idx in range(expected_n):
        play_idx = idx + 1
        rom_frame = first_frame + idx
        rw = rom_ticks[idx]
        nw = nsf_ticks[idx]

        r_dmc = sum(1 for tok in rw if tok == "4015=1F")
        n_dmc = sum(1 for tok in nw if tok == "4015=1F")
        if r_dmc:
            dmc_starts_rom.append((play_idx, r_dmc))
        if n_dmc:
            dmc_starts_nsf.append((play_idx, n_dmc))

        if rw != nw:
            first_diff = None
            max_len = max(len(rw), len(nw))
            for wi in range(max_len):
                rv = rw[wi] if wi < len(rw) else "<missing>"
                nv = nw[wi] if wi < len(nw) else "<missing>"
                if rv != nv:
                    first_diff = f"write[{wi}]: ROM={rv} vs NSF={nv}"
                    break
            raise RuntimeError(
                f"{project}: ordered APU write mismatch at PLAY {play_idx} "
                f"(ROM frame {rom_frame}): {first_diff} "
                f"(ROM len={len(rw)}, NSF len={len(nw)})"
            )

    if dmc_starts_rom != dmc_starts_nsf:
        raise RuntimeError(
            f"{project}: DMC start positions mismatch (ROM={len(dmc_starts_rom)}, NSF={len(dmc_starts_nsf)})"
        )

    passes = rom_data["passes"]
    if len(passes) == 2:
        p1_end = int(passes[0]["last_frame"])
        p2_start = int(passes[1]["first_frame"])
        p2_end = int(passes[1]["last_frame"])
        if not (first_frame <= p1_end < p2_start <= p2_end < rom_data["last_frame"]):
            raise RuntimeError(
                f"{project}: two-song capture does not span both transitions and return tail: {passes}"
            )

    total_dmc = sum(c for _, c in dmc_starts_nsf)
    return {
        "project": project,
        "first_rom_frame": first_frame,
        "last_rom_frame": rom_data["last_frame"],
        "play_calls": expected_n,
        "passes": len(rom_data["passes"]),
        "dmc_starts": total_dmc,
        "diff_ticks": 0,
        "play_writes_sha256": compute_play_writes_sha256(nsf_ticks),
    }


def extract_nsf_dmc_events(nsf_bytes: bytes, ticks: List[List[str]]) -> Tuple[List[dict], str]:
    """Decode every DMC trigger (4015=1F) and hash its exact nominal PRG payload."""
    hdr = build_nsf.parse_nsf_header(nsf_bytes)
    prg = nsf_bytes[build_nsf.NSF_HEADER_SIZE :]
    prg_size = len(prg)
    dmc_regs = {0x4010: 0, 0x4011: 0, 0x4012: 0, 0x4013: 0}
    events: List[dict] = []
    for play_idx, ws in enumerate(ticks, 1):
        for tok in ws:
            a_s, v_s = tok.split("=", 1)
            addr = int(a_s, 16)
            val = int(v_s, 16)
            if addr in dmc_regs:
                dmc_regs[addr] = val
            elif addr == 0x4015 and val == 0x1F:
                sample_cpu = 0xC000 + dmc_regs[0x4012] * 64
                sample_len = dmc_regs[0x4013] * 16 + 1
                ref_bytes = bytearray()
                cur = sample_cpu
                for _ in range(sample_len):
                    if prg_size == 0x4000:
                        b = prg[(cur - 0xC000) & 0x3FFF]
                    else:
                        b = prg[(cur - 0x8000) & 0x7FFF]
                    ref_bytes.append(b)
                    cur = 0x8000 if cur == 0xFFFF else cur + 1
                events.append({
                    "play": play_idx,
                    "rate": dmc_regs[0x4010],
                    "dac": dmc_regs[0x4011],
                    "addr_reg": dmc_regs[0x4012],
                    "len_reg": dmc_regs[0x4013],
                    "cpu_addr": sample_cpu,
                    "byte_len": sample_len,
                    "bytes_sha256": hashlib.sha256(ref_bytes).hexdigest(),
                })
    digest = hashlib.sha256(json.dumps(events, sort_keys=True).encode("ascii")).hexdigest()
    return events, digest


def verify_nsf_repeat_init(
    project: str,
    nsf_path: str,
    cold_ticks: List[List[str]],
    fceux_path: str,
    play_before_init: int = 1500,
    check_plays: int = 300,
    timeout: int = 120,
) -> dict:
    """Play deep into an NSF, trigger repeat INIT, and verify playback restarts cleanly."""
    nsf_bytes = open(nsf_path, "rb").read()
    hdr = build_nsf.parse_nsf_header(nsf_bytes)
    init_addr = hdr["init_addr"]
    play_addr = hdr["play_addr"]
    check_n = min(check_plays, len(cold_ticks))
    max_frames = play_before_init + check_n + 600

    with tempfile.TemporaryDirectory(prefix="nsf_reinit_") as td:
        out_csv = os.path.join(td, "reinit_ticks.csv")
        meta_json = os.path.join(td, "reinit_meta.json")
        lua = f"""
local init_addr = {init_addr}
local play_addr = {play_addr}
local play_before_init = {play_before_init}
local check_n = {check_n}
local max_frames = {max_frames}

local out = assert(io.open({out_csv!r}, "w"))
out:write("play,writes\\n")

local init_hits = 0
local total_plays = 0
local reinit_play = 0
local reinit_written = 0
local recording = false
local done = false
local cur_writes = {{}}

local function on_apu_write(addr, size, val)
  if not recording then return end
  if addr == 0x4014 or addr == 0x4016 then return end
  cur_writes[#cur_writes + 1] = string.format("%04X=%02X", addr, val)
end
memory.registerwrite(0x4000, 0x18, on_apu_write)

memory.registerexec(init_addr, 1, function()
  init_hits = init_hits + 1
  if init_hits == 2 then
    reinit_play = 0
    cur_writes = {{}}
  end
end)

memory.registerexec(play_addr, 1, function()
  if done then return end
  total_plays = total_plays + 1
  if init_hits >= 2 then
    if reinit_play >= 1 then
      out:write(string.format("%d,%s\\n", reinit_play, table.concat(cur_writes, " ")))
      reinit_written = reinit_written + 1
      cur_writes = {{}}
    end
    reinit_play = reinit_play + 1
    if reinit_play > check_n then
      recording = false
      done = true
      return
    end
    recording = true
  end
end)

emu.speedmode("maximum")
local pressed = false
local press_frames = 0
for frame = 1, max_frames do
  if not pressed and total_plays >= play_before_init then
    pressed = true
    press_frames = 2
  end
  if press_frames > 0 then
    joypad.set(1, {{start=true}})
    press_frames = press_frames - 1
  else
    joypad.set(1, {{}})
  end
  emu.frameadvance()
  if done then break end
end

recording = false
out:close()

local mf = assert(io.open({meta_json!r}, "w"))
mf:write(string.format(
  '{{"completed":%s,"init_hits":%d,"total_plays":%d,"reinit_written":%d}}\\n',
  done and "true" or "false", init_hits, total_plays, reinit_written
))
mf:close()
emu.exit()
"""
        verify_sound.run_fceux(fceux_path, nsf_path, lua, timeout=timeout)
        with open(meta_json, "r", encoding="utf-8") as f:
            meta = json.load(f)
        if not meta["completed"] or meta["init_hits"] < 2 or meta["reinit_written"] != check_n:
            raise RuntimeError(f"{project}: repeat INIT test did not complete: {meta}")
        re_ticks: List[List[str]] = []
        with open(out_csv, "r", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                re_ticks.append(row["writes"].split() if row["writes"] else [])

    for idx in range(check_n):
        if re_ticks[idx] != cold_ticks[idx]:
            # Distinguish silent pre-note duty/period residual vs actual audible mismatch
            raise RuntimeError(
                f"{project}: repeat INIT mismatch at PLAY {idx + 1} after {play_before_init} plays: "
                f"cold={cold_ticks[idx][:8]} vs reinit={re_ticks[idx][:8]}"
            )
    return {
        "play_before_init": play_before_init,
        "checked_plays": check_n,
        "init_hits": meta["init_hits"],
        "exact_match": True,
    }


STANDALONE_REF_FIELDS = (
    "play_calls",
    "dmc_starts",
    "play_writes_sha256",
    "dmc_events_sha256",
)


def load_nsf_reference(
    nsf_ref_path: str,
    nsf_only_projs: List[str],
    require_exact_keys: bool = False,
) -> dict:
    """Load and validate an approved standalone NSF playback reference JSON."""
    if not os.path.isfile(nsf_ref_path):
        raise RuntimeError(f"Missing standalone NSF playback reference: {nsf_ref_path}")
    with open(nsf_ref_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise RuntimeError(f"Invalid standalone NSF reference format in {nsf_ref_path}: expected JSON object")
    for proj in nsf_only_projs:
        if proj not in data or not isinstance(data[proj], dict):
            raise RuntimeError(
                f"Missing standalone NSF reference entry for {proj} in {nsf_ref_path}"
            )
        for fld in STANDALONE_REF_FIELDS:
            if fld not in data[proj]:
                raise RuntimeError(
                    f"Incomplete standalone NSF reference entry for {proj} in {nsf_ref_path}: missing {fld}"
                )
    if require_exact_keys:
        extra = sorted(set(data.keys()) - set(proj_reg.NSF_ONLY_PROJECTS))
        if extra:
            raise RuntimeError(
                f"Unexpected standalone NSF reference entries in {nsf_ref_path}: {', '.join(extra)}"
            )
    return data


def validate_nsf_ref_write_projects(out_path: str, projects: List[str]) -> List[str]:
    """Ensure --write-nsf-ref covers the full standalone NSF project set."""
    selected = sorted(p for p in projects if proj_reg.is_nsf_only(p))
    expected = sorted(proj_reg.NSF_ONLY_PROJECTS)
    if not selected:
        raise RuntimeError(
            f"Cannot write standalone NSF reference {out_path}: "
            "no standalone NSF-only projects selected"
        )
    missing = sorted(set(expected) - set(selected))
    if missing:
        raise RuntimeError(
            f"Refusing to write incomplete standalone NSF reference {out_path}: "
            f"missing standalone projects {', '.join(missing)}"
        )
    return selected


def write_nsf_reference(
    out_path: str,
    projects: List[str],
    project_results: Dict[str, dict],
) -> None:
    """Atomically write a complete standalone NSF playback reference JSON."""
    selected = validate_nsf_ref_write_projects(out_path, projects)
    standalone_entries: Dict[str, dict] = {}
    for proj in selected:
        if proj not in project_results or not isinstance(project_results[proj], dict):
            raise RuntimeError(
                f"Cannot write standalone NSF reference {out_path}: missing capture result for {proj}"
            )
        entry = {}
        for fld in STANDALONE_REF_FIELDS:
            if fld not in project_results[proj]:
                raise RuntimeError(
                    f"Cannot write standalone NSF reference {out_path}: "
                    f"{proj} result missing field {fld}"
                )
            entry[fld] = project_results[proj][fld]
        standalone_entries[proj] = entry

    out_ref = os.path.abspath(out_path)
    parent = os.path.dirname(out_ref)
    os.makedirs(parent, exist_ok=True)
    payload = json.dumps(standalone_entries, indent=2, sort_keys=True) + "\n"
    fd, tmp_path = tempfile.mkstemp(prefix=".nsf-ref-", suffix=".tmp", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_path, out_ref)
    except BaseException:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
        raise


def validate_standalone_against_ref(proj: str, res: dict, nsf_ref: dict) -> None:
    """Compare one standalone NSF capture result against its approved reference."""
    if proj not in nsf_ref or not isinstance(nsf_ref[proj], dict):
        raise RuntimeError(f"Missing standalone NSF reference entry for {proj}")
    exp = nsf_ref[proj]
    for fld in STANDALONE_REF_FIELDS:
        if fld not in exp:
            raise RuntimeError(f"{proj}: standalone NSF reference missing field {fld}")
        if res[fld] != exp[fld]:
            raise RuntimeError(
                f"{proj}: standalone NSF {fld} mismatch: got {res[fld]!r} != expected {exp[fld]!r}"
            )


def run_playback_tests(
    root: str,
    rom_capture_dir: Optional[str],
    projects: List[str],
    fceux_path: str,
    workers: int = 2,
    run_negative_controls: bool = False,
    nsf_ref_path: Optional[str] = None,
    allow_missing_nsf_ref: bool = False,
) -> dict:
    """Compare built NSFs tick-by-tick against a validated ROM capture (for ROM+NSF
    projects) and validate standalone NSF playback, DMC payloads, repeat INIT, and
    approved standalone references (for NSF-only projects)."""
    rom_projs = [p for p in projects if proj_reg.has_rom(p)]
    nsf_only_projs = [p for p in projects if proj_reg.is_nsf_only(p)]

    if rom_projs:
        if not rom_capture_dir:
            raise RuntimeError(
                f"--rom-capture is required for ROM+NSF projects: {', '.join(rom_projs)}"
            )
        with open(os.path.join(rom_capture_dir, "summary.json"), "r", encoding="utf-8") as f:
            rom_summary = json.load(f)
        for proj in rom_projs:
            if proj not in rom_summary["projects"]:
                raise RuntimeError(f"Missing project {proj} in ROM capture {rom_capture_dir}")
            verify_sound.validate_capture_entry(
                rom_capture_dir, rom_summary["projects"][proj], "rom-reference", require_wav=False
            )

    nsf_ref: Optional[dict] = None
    if not allow_missing_nsf_ref:
        if nsf_ref_path is not None:
            full_standalone = set(nsf_only_projs) == set(proj_reg.NSF_ONLY_PROJECTS)
            nsf_ref = load_nsf_reference(
                nsf_ref_path, nsf_only_projs, require_exact_keys=full_standalone
            )
        elif nsf_only_projs:
            raise RuntimeError(
                "Standalone NSF reference is required for NSF-only projects "
                f"({', '.join(nsf_only_projs)}); pass --nsf-ref or --no-nsf-ref"
            )

    def _check_one(proj: str) -> Tuple[str, dict, dict]:
        spec = EXPECTED_PROJECTS[proj]
        nsf_path = os.path.join(root, "music", proj, spec["nsf"])
        if not os.path.isfile(nsf_path):
            raise RuntimeError(f"Missing built NSF file: {nsf_path} (run make nsf first)")
        if proj_reg.has_rom(proj):
            assert rom_capture_dir is not None
            rom_data = load_rom_playback_ticks(rom_capture_dir, proj)
            cap = capture_nsf_playback(nsf_path, rom_data["play_calls"], fceux_path)
            res = compare_nsf_vs_rom_ticks(proj, rom_data, cap["ticks"])
            res["nsf_sha256"] = verify_sound.sha256_file(nsf_path)
            res["meta"] = cap["meta"]
            return proj, res, rom_data
        else:
            target_plays = int(spec["nsf_only_target_plays"])
            cap = capture_nsf_playback(nsf_path, target_plays, fceux_path)
            nsf_bytes = open(nsf_path, "rb").read()
            dmc_events, dmc_digest = extract_nsf_dmc_events(nsf_bytes, cap["ticks"])
            reinit = verify_nsf_repeat_init(proj, nsf_path, cap["ticks"], fceux_path)
            res = {
                "project": proj,
                "standalone": True,
                "play_calls": target_plays,
                "passes": 1,
                "dmc_starts": len(dmc_events),
                "dmc_events_sha256": dmc_digest,
                "diff_ticks": 0,
                "play_writes_sha256": cap["play_writes_sha256"],
                "nsf_sha256": verify_sound.sha256_file(nsf_path),
                "repeat_init": reinit,
                "meta": cap["meta"],
            }
            if nsf_ref is not None:
                validate_standalone_against_ref(proj, res, nsf_ref)
            synthetic_ref = {
                "project": proj,
                "first_frame": 1,
                "last_frame": target_plays,
                "play_calls": target_plays,
                "passes": [{"song_id": 1, "first_frame": 1, "last_frame": target_plays, "frames": target_plays, "dmc_starts": len(dmc_events)}],
                "ticks": cap["ticks"],
            }
            return proj, res, synthetic_ref

    results: Dict[str, dict] = {}
    rom_cache: Dict[str, dict] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, workers)) as ex:
        futs = [ex.submit(_check_one, p) for p in projects]
        for fut in concurrent.futures.as_completed(futs):
            proj, res, rom_data = fut.result()
            results[proj] = res
            rom_cache[proj] = rom_data

    ordered_results = {p: results[p] for p in projects}
    total_plays = sum(r["play_calls"] for r in ordered_results.values())
    total_dmc = sum(r["dmc_starts"] for r in ordered_results.values())
    out: Dict[str, object] = {
        "projects": ordered_results,
        "total_play_calls": total_plays,
        "total_dmc_starts": total_dmc,
        "total_diff_ticks": 0,
    }

    if run_negative_controls:
        neg: Dict[str, dict] = {}
        # 1) Shifted tick (using disposable tick list from the first requested project)
        shift_proj = projects[0]
        shift_ticks = [list(t) for t in rom_cache[shift_proj]["ticks"]]
        shifted = [[]] + shift_ticks[:-1]
        try:
            compare_nsf_vs_rom_ticks(shift_proj, rom_cache[shift_proj], shifted)
            raise AssertionError("Shifted tick negative control was not detected!")
        except RuntimeError as exc:
            msg = str(exc)
            assert shift_proj in msg and "PLAY" in msg and "ROM frame" in msg, f"Incomplete error: {msg}"
            neg["shifted_tick"] = {"detected": True, "project": shift_proj, "diagnostic": msg}

        # 2) Dropped DMC sample start: select a project whose captured trace actually
        #    contains a 4015=1F start, or explicitly skip if the subset has none.
        dmc_proj = next(
            (p for p in projects if any("4015=1F" in ws for ws in rom_cache[p]["ticks"])),
            None,
        )
        if dmc_proj is not None:
            dropped = [list(t) for t in rom_cache[dmc_proj]["ticks"]]
            removed_play = None
            for idx, ws in enumerate(dropped):
                if "4015=1F" in ws:
                    ws.remove("4015=1F")
                    removed_play = idx + 1
                    break
            assert removed_play is not None
            try:
                compare_nsf_vs_rom_ticks(dmc_proj, rom_cache[dmc_proj], dropped)
                raise AssertionError("Dropped DMC sample start was not detected!")
            except RuntimeError as exc:
                msg = str(exc)
                assert f"PLAY {removed_play}" in msg and "4015=1F" in msg, f"Unexpected error: {msg}"
                neg["dropped_dmc_start"] = {
                    "detected": True,
                    "project": dmc_proj,
                    "play_index": removed_play,
                    "diagnostic": msg,
                }
        else:
            neg["dropped_dmc_start"] = {
                "skipped": True,
                "reason": "no DMC starts in selected project subset",
            }

        # 3) Disabled second part: build a real disposable NSF for mega-jean-trooper
        #    (or wishmaster) without SONG1_END_ORDER/SONG2_END_ORDER and run it in FCEUX!
        two_proj = "mega-jean-trooper" if "mega-jean-trooper" in rom_cache else (
            "wishmaster" if "wishmaster" in rom_cache else None
        )
        if two_proj is not None:
            with tempfile.TemporaryDirectory(prefix="nsf_neg_part2_") as td:
                _, sdir = _copy_project_sandbox(root, td, two_proj)
                mk_p = os.path.join(sdir, "Makefile")
                mk_txt = open(mk_p, "r", encoding="utf-8").read()
                if two_proj == "mega-jean-trooper":
                    mk_mod = mk_txt.replace(" -DSONG1_END_ORDER=42 -DSONG2_END_ORDER=34", "")
                else:
                    mk_mod = mk_txt.replace(" -DSONG1_END_ORDER=45 -DSONG2_END_ORDER=39", "")
                assert mk_mod != mk_txt, f"Failed to strip transition flags from {two_proj}/Makefile"
                open(mk_p, "w", encoding="utf-8").write(mk_mod)
                _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", "nsf"], cwd=sdir, check=True)
                broken_nsf = os.path.join(sdir, EXPECTED_PROJECTS[two_proj]["nsf"])
                p1_frames = int(rom_cache[two_proj]["passes"][0]["frames"])
                probe_n = min(rom_cache[two_proj]["play_calls"], p1_frames + 64)
                broken_cap = capture_nsf_playback(broken_nsf, probe_n, fceux_path)
                sliced_rom = dict(rom_cache[two_proj])
                sliced_rom["ticks"] = rom_cache[two_proj]["ticks"][:probe_n]
                sliced_rom["last_frame"] = rom_cache[two_proj]["first_frame"] + probe_n - 1
                try:
                    compare_nsf_vs_rom_ticks(two_proj, sliced_rom, broken_cap["ticks"])
                    raise AssertionError(f"Disabled part 2 in {two_proj} was not detected!")
                except RuntimeError as exc:
                    msg = str(exc)
                    assert two_proj in msg and "PLAY" in msg and "ROM frame" in msg, f"Incomplete error: {msg}"
                    neg["disabled_second_part"] = {
                        "detected": True,
                        "project": two_proj,
                        "expected_switch_after_play": p1_frames,
                        "diagnostic": msg,
                    }
        else:
            neg["disabled_second_part"] = {
                "skipped": True,
                "reason": "no two-song project in selected project subset",
            }

        # 4) Standalone NSF reference validation negative controls: missing file,
        #    missing project entry, and changed digest.
        if nsf_only_projs:
            sp = nsf_only_projs[0]
            with tempfile.TemporaryDirectory(prefix="nsf_neg_ref_") as td:
                missing_file = os.path.join(td, "does-not-exist.json")
                try:
                    load_nsf_reference(missing_file, nsf_only_projs)
                    raise AssertionError("Missing standalone NSF reference file was not detected!")
                except RuntimeError as exc:
                    msg = str(exc)
                    assert "Missing standalone NSF playback reference" in msg, f"Unexpected error: {msg}"
                    neg["nsf_ref_missing_file"] = {"detected": True, "diagnostic": msg}

                partial_ref = {
                    p: {fld: ordered_results[p][fld] for fld in STANDALONE_REF_FIELDS}
                    for p in nsf_only_projs
                    if p != sp
                }
                partial_path = os.path.join(td, "partial.json")
                with open(partial_path, "w", encoding="utf-8") as f:
                    json.dump(partial_ref, f)
                try:
                    load_nsf_reference(partial_path, nsf_only_projs)
                    raise AssertionError(f"Missing standalone entry {sp} was not detected!")
                except RuntimeError as exc:
                    msg = str(exc)
                    assert sp in msg and "Missing standalone NSF reference entry" in msg, f"Unexpected error: {msg}"
                    neg["nsf_ref_missing_project"] = {"detected": True, "project": sp, "diagnostic": msg}

                mutated_ref = {
                    p: {fld: ordered_results[p][fld] for fld in STANDALONE_REF_FIELDS}
                    for p in nsf_only_projs
                }
                orig_hash = str(mutated_ref[sp]["play_writes_sha256"])
                mutated_ref[sp]["play_writes_sha256"] = ("0" if orig_hash[0] != "0" else "1") + orig_hash[1:]
                try:
                    validate_standalone_against_ref(sp, ordered_results[sp], mutated_ref)
                    raise AssertionError(f"Changed standalone digest for {sp} was not detected!")
                except RuntimeError as exc:
                    msg = str(exc)
                    assert sp in msg and "play_writes_sha256 mismatch" in msg, f"Unexpected error: {msg}"
                    neg["nsf_ref_changed_digest"] = {"detected": True, "project": sp, "diagnostic": msg}

                # 5) Standalone reference write protection: reject empty (ROM-only)
                #    and partial-subset writes without altering an existing file.
                orig_ref_path = os.path.join(td, "existing-nsf-playback.json")
                sentinel_bytes = (json.dumps(mutated_ref, indent=2, sort_keys=True) + "\n").encode("utf-8")
                with open(orig_ref_path, "wb") as f:
                    f.write(sentinel_bytes)

                rom_only_sample = [proj_reg.ROM_PROJECTS[0]]
                try:
                    write_nsf_reference(orig_ref_path, rom_only_sample, ordered_results)
                    raise AssertionError("Empty standalone --write-nsf-ref was not rejected!")
                except RuntimeError as exc:
                    msg = str(exc)
                    assert "no standalone NSF-only projects selected" in msg, f"Unexpected error: {msg}"
                    assert open(orig_ref_path, "rb").read() == sentinel_bytes
                    assert not [n for n in os.listdir(td) if n.startswith(".nsf-ref-")]
                    neg["nsf_ref_write_empty_safe"] = {"detected": True, "diagnostic": msg}

                if len(proj_reg.NSF_ONLY_PROJECTS) > 1:
                    try:
                        write_nsf_reference(orig_ref_path, [sp], ordered_results)
                        raise AssertionError("Subset --write-nsf-ref was not rejected!")
                    except RuntimeError as exc:
                        msg = str(exc)
                        assert "Refusing to write incomplete standalone NSF reference" in msg, f"Unexpected error: {msg}"
                        assert open(orig_ref_path, "rb").read() == sentinel_bytes
                        assert not [n for n in os.listdir(td) if n.startswith(".nsf-ref-")]
                        neg["nsf_ref_write_subset_safe"] = {"detected": True, "project": sp, "diagnostic": msg}
        else:
            for key in (
                "nsf_ref_missing_file",
                "nsf_ref_missing_project",
                "nsf_ref_changed_digest",
                "nsf_ref_write_empty_safe",
                "nsf_ref_write_subset_safe",
            ):
                neg[key] = {
                    "skipped": True,
                    "reason": "no standalone NSF-only project in selected project subset",
                }

        out["negative_controls"] = neg

    return out


def main(argv: Optional[List[str]] = None) -> int:
    ap = argparse.ArgumentParser(description="NSF build, header, and FCEUX playback regression suite")
    ap.add_argument("--fceux", default=verify_sound.DEFAULT_FCEUX, help="Path to FCEUX binary")
    sub = ap.add_subparsers(dest="cmd", required=True)

    pb = sub.add_parser("test-build", help="Run NSF build, header, metadata, dependency, and cleanup tests")
    pb.add_argument("--root", default=".", help="Repository root")
    pb.add_argument("--projects", default=None, help="Comma-separated project subset")
    pb.add_argument("--json-out", default=None, help="Optional JSON report path")

    pp = sub.add_parser("test-playback", help="Compare built NSFs tick-by-tick against a validated ROM capture and standalone NSF references")
    pp.add_argument("--root", default=".", help="Repository root")
    pp.add_argument("--rom-capture", default=None, help="Validated ROM capture directory (required when ROM+NSF projects are selected)")
    pp.add_argument("--nsf-ref", default=None, help="Approved standalone NSF playback JSON reference (defaults to lib/nes/sound/tests/nsf-playback.json when standalone projects are selected)")
    pp.add_argument("--no-nsf-ref", action="store_true", help="Skip standalone NSF reference comparison (for initial reference capture only)")
    pp.add_argument("--write-nsf-ref", default=None, help="Write compact standalone NSF reference JSON from captured standalone projects")
    pp.add_argument("--projects", default=None, help="Comma-separated project subset")
    pp.add_argument("--workers", type=int, default=2, help="Parallel FCEUX worker count")
    pp.add_argument("--negative-controls", action="store_true", help="Also verify negative-control detection")
    pp.add_argument("--json-out", default=None, help="Optional JSON report path")

    args = ap.parse_args(argv)
    projects = args.projects.split(",") if args.projects else list(proj_reg.ALL_PROJECTS)
    for p in projects:
        if p not in EXPECTED_PROJECTS:
            raise RuntimeError(f"Unknown project {p!r}")

    if args.cmd == "test-build":
        report = run_build_and_header_tests(os.path.abspath(args.root), projects)
        for proj in projects:
            info = report["projects"][proj]
            dmc_s = f"DMC={info['dmc']['base']}({info['dmc']['bytes']}B)" if info["dmc"] else "no DMC"
            print(
                f"NSF BUILD OK {proj:28s} {info['nsf']:28s} {info['bytes']:6d}B "
                f"{info['load_addr']} p={info['ntsc_period']} {dmc_s:17s} sha={info['sha256'][:12]}"
            )
        print("ALL NSF BUILD, HEADER, METADATA, DEPENDENCY, AND CLEANUP TESTS PASSED!")
    else:
        if args.nsf_ref and args.no_nsf_ref:
            raise RuntimeError("Cannot combine --nsf-ref and --no-nsf-ref")
        if args.write_nsf_ref:
            validate_nsf_ref_write_projects(os.path.abspath(args.write_nsf_ref), projects)
        abs_root = os.path.abspath(args.root)
        default_nsf_ref = os.path.join(
            abs_root, "lib", "nes", "sound", "tests", "nsf-playback.json"
        )
        has_standalone = any(proj_reg.is_nsf_only(p) for p in projects)
        if args.no_nsf_ref:
            nsf_ref_path = None
        elif args.nsf_ref:
            nsf_ref_path = os.path.abspath(args.nsf_ref)
        elif has_standalone:
            nsf_ref_path = default_nsf_ref
        else:
            nsf_ref_path = None
        report = run_playback_tests(
            abs_root,
            os.path.abspath(args.rom_capture) if args.rom_capture else None,
            projects,
            args.fceux,
            workers=args.workers,
            run_negative_controls=args.negative_controls,
            nsf_ref_path=nsf_ref_path,
            allow_missing_nsf_ref=bool(args.no_nsf_ref),
        )
        if args.write_nsf_ref:
            write_nsf_reference(args.write_nsf_ref, projects, report["projects"])
        for proj in projects:
            r = report["projects"][proj]
            tag = "STANDALONE" if r.get("standalone") else "NSF PLAY  "
            print(
                f"{tag} OK {proj:28s} plays={r['play_calls']:6d} "
                f"passes={r['passes']} dmc={r['dmc_starts']:4d} "
                f"diffs={r['diff_ticks']} digest={r['play_writes_sha256'][:12]}"
            )
        print(
            f"TOTAL: {report['total_play_calls']} PLAY calls, "
            f"{report['total_dmc_starts']} DMC starts, "
            f"{report['total_diff_ticks']} differing ticks"
        )
        if "negative_controls" in report:
            for k, v in report["negative_controls"].items():
                if v.get("skipped"):
                    print(f"NEG CTRL SKIP {k:23s}: {v['reason']}")
                else:
                    print(f"NEG CTRL  OK {k:24s}: {v['diagnostic']}")
        print("ALL NSF PLAYBACK REGRESSION TESTS PASSED!")

    if args.json_out:
        os.makedirs(os.path.dirname(os.path.abspath(args.json_out)), exist_ok=True)
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
