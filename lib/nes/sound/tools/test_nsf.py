#!/usr/bin/env python3
"""Automated build, header, layout, dependency, cleanup, and FCEUX playback
regression tests for `make nsf` across all nine NES music projects."""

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
import verify_sound
import xorobj2

EXPECTED_PROJECTS: Dict[str, dict] = {
    "bob-omb-battlefield": {
        "rom": "BobOmbBattlefield.nes",
        "nsf": "BobOmbBattlefield.nsf",
        "title": "Bob-Omb Battlefield",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": 0xFB00,
    },
    "dire-dire-docks": {
        "rom": "DireDireDocks.nes",
        "nsf": "DireDireDocks.nsf",
        "title": "Dire, Dire Docks",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": 0xF600,
    },
    "is-it-scary": {
        "rom": "IsItScary.nes",
        "nsf": "IsItScary.nsf",
        "title": "Is It Scary",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": 0xFB00,
    },
    "live-and-learn": {
        "rom": "LiveAndLearn.nes",
        "nsf": "LiveAndLearn.nsf",
        "title": "Live and Learn",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": None,
    },
    "mega-jean-trooper": {
        "rom": "MegaJeanTrooper.nes",
        "nsf": "MegaJeanTrooper.nsf",
        "title": "Mega Jean Trooper",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": None,
    },
    "merry-xmas-everybody": {
        "rom": "MerryXmasEverybody.nes",
        "nsf": "MerryXmasEverybody.nsf",
        "title": "Merry Xmas Everybody",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": 0xFB00,
    },
    "there-must-be-an-angel": {
        "rom": "ThereMustBeAnAngel.nes",
        "nsf": "ThereMustBeAnAngel.nsf",
        "title": "There Must Be an Angel",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": None,
    },
    "welcome-to-paradise": {
        "rom": "WelcomeToParadise.nes",
        "nsf": "WelcomeToParadise.nsf",
        "title": "Welcome to Paradise",
        "load_addr": 0xC000,
        "nsf_bytes": 16512,
        "dmc_base": None,
    },
    "wishmaster": {
        "rom": "Wishmaster.nes",
        "nsf": "Wishmaster.nsf",
        "title": "Wishmaster",
        "load_addr": 0x8000,
        "nsf_bytes": 32896,
        "dmc_base": 0xF500,
    },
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
    expected_artist: str = "Kent Hansen",
    expected_copyright: str = "",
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
    _assert_zero_padded_ascii(hdr["title_raw"], title, "title", proj)
    _assert_zero_padded_ascii(hdr["artist_raw"], expected_artist, "artist", proj)
    _assert_zero_padded_ascii(hdr["copyright_raw"], expected_copyright, "copyright", proj)

    if hdr["ntsc_period"] != 16639:
        raise RuntimeError(f"{proj}: NTSC period {hdr['ntsc_period']} != 16639")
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
    if rom_dir is not None:
        rom_info = xorobj2.resolve_project(rom_dir)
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

    return {
        "project": proj,
        "nsf": os.path.basename(nsf_path),
        "bytes": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "load_addr": f"${exp_load:04X}",
        "init_target": f"${init_target:04X}",
        "play_target": f"${play_target:04X}",
        "title": hdr["title"],
        "artist": hdr["artist"],
        "copyright": hdr["copyright"],
        "dmc": dmc_report,
    }


def run_build_and_header_tests(root: str, projects: List[str]) -> dict:
    """Comprehensive NSF build, header, layout, metadata, dependency,
    reproducibility, failure-safety, and cleanup tests."""
    report: Dict[str, object] = {"projects": {}}

    # 1) Fresh NSF-only builds in the working tree (first!), verifying is-it-scary
    #    needs no packchr/packnam, then build ROMs and validate every header & DMC span.
    for proj in projects:
        pdir = os.path.join(root, "music", proj)
        spec = EXPECTED_PROJECTS[proj]
        _run(["make", "clean-build"], cwd=pdir, check=True)

        env = os.environ.copy()
        if proj == "is-it-scary":
            # Guard with failing packchr/packnam shims so any accidental invocation fails loudly.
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
                    raise RuntimeError(f"is-it-scary make nsf created unrelated artifact: {forbidden}")
        else:
            _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", "nsf"], cwd=pdir, check=True)

        nsf_path = os.path.join(pdir, spec["nsf"])
        first_sha = verify_sound.sha256_file(nsf_path)

        # No-op query against the real NSF file target must exit 0.
        rq = _run(["make", "-q", "-o", "song.inc", "-o", "song2.inc", spec["nsf"]], cwd=pdir)
        if rq.returncode != 0:
            raise RuntimeError(f"{proj}: make -q {spec['nsf']} returned {rq.returncode} after fresh build")

        # Build the ROM (must leave NSF untouched and up-to-date) and verify headers + DMC span.
        _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc"], cwd=pdir, check=True)
        info = verify_nsf_binary(proj, nsf_path, rom_dir=pdir)
        if info["sha256"] != first_sha:
            raise RuntimeError(f"{proj}: building ROM unexpectedly altered {spec['nsf']}")
        rq_after_rom = _run(["make", "-q", "-o", "song.inc", "-o", "song2.inc", spec["nsf"]], cwd=pdir)
        if rq_after_rom.returncode != 0:
            raise RuntimeError(f"{proj}: {spec['nsf']} became stale after ROM build")

        # Deterministic rebuild check: clean-build + rebuild must produce byte-identical NSF.
        _run(["make", "clean-build"], cwd=pdir, check=True)
        _run(["make", "-j4", "-o", "song.inc", "-o", "song2.inc", spec["rom"], spec["nsf"]], cwd=pdir, check=True)
        mixed_sha = verify_sound.sha256_file(nsf_path)
        if mixed_sha != first_sha:
            raise RuntimeError(
                f"{proj}: mixed parallel rebuild NSF hash {mixed_sha} != fresh NSF hash {first_sha}"
            )
        report["projects"][proj] = info
    report["fresh_mixed_and_reproducible"] = "ok"

    # 2) Disposable sandbox tests for dry-run/query safety, same-second flags,
    #    missing output recovery, metadata overrides & validation, NSF-only
    #    isolation from ROM, failed rebuild preservation, DMC sample dependency,
    #    song-switch.inc dependency, link.s validation, and cleanup safety.
    with tempfile.TemporaryDirectory(prefix="nsf_hygiene_") as td:
        # --- 2a. bob-omb-battlefield sandbox (has external DMC including Kirby_$FE80.dmc!) ---
        _, bdir = _copy_project_sandbox(root, td, "bob-omb-battlefield")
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
        if clean_alt_bytes == orig_nsf_bytes:
            raise RuntimeError("Alternate flag NSF unexpectedly matched default NSF!")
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
        # Restore back to default
        _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
        if open(nsf_b, "rb").read() != orig_nsf_bytes:
            raise RuntimeError("Final restore after partial flag change failed!")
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

        # Common header dependency: modifying src/common/ptr.h (included by tablecall.asm)
        # MUST trigger incremental NSF rebuild matching a clean NSF build!
        ptr_h_path = os.path.join(bdir, "src", "common", "ptr.h")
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
                raise RuntimeError("Modifying src/common/ptr.h did not mark NSF out of date!")
            _run(["make", "-j4", "-o", "song.inc", "nsf"], cwd=bdir, check=True)
            inc_ptr_bytes = open(nsf_b, "rb").read()
            if inc_ptr_bytes == orig_nsf_bytes:
                raise RuntimeError("Modifying src/common/ptr.h did not change incremental NSF output!")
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
            raise RuntimeError("Restoring src/common/ptr.h did not restore original NSF bytes!")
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


def capture_nsf_playback(
    nsf_path: str,
    target_plays: int,
    fceux_path: str,
    timeout: int = 180,
) -> dict:
    """Run an actual NSF file in NTSC FCEUX and capture ordered APU writes per PLAY call."""
    nsf_bytes = open(nsf_path, "rb").read()
    hdr = build_nsf.parse_nsf_header(nsf_bytes)
    play_addr = hdr["play_addr"]
    max_frames = target_plays + 600

    with tempfile.TemporaryDirectory(prefix="nsf_fceux_") as td:
        out_csv = os.path.join(td, "nsf_ticks.csv")
        meta_json = os.path.join(td, "meta.json")
        lua = f"""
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
  cur_writes[#cur_writes + 1] = string.format("%04X=%02X", addr, val)
end
memory.registerwrite(0x4000, 0x18, on_apu_write)

memory.registerexec(play_addr, 1, function()
  if done then return end
  plays_this_frame = plays_this_frame + 1
  if play_count >= 1 then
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

        return {
            "meta": meta,
            "ticks": ticks,
            "play_writes_sha256": compute_play_writes_sha256(ticks),
        }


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


def run_playback_tests(
    root: str,
    rom_capture_dir: str,
    projects: List[str],
    fceux_path: str,
    workers: int = 2,
    run_negative_controls: bool = False,
) -> dict:
    """Compare all built NSFs tick-by-tick against a validated ROM capture."""
    # Pre-validate the ROM capture against disk before trusting it.
    with open(os.path.join(rom_capture_dir, "summary.json"), "r", encoding="utf-8") as f:
        rom_summary = json.load(f)
    for proj in projects:
        if proj not in rom_summary["projects"]:
            raise RuntimeError(f"Missing project {proj} in ROM capture {rom_capture_dir}")
        verify_sound.validate_capture_entry(
            rom_capture_dir, rom_summary["projects"][proj], "rom-reference", require_wav=False
        )

    def _check_one(proj: str) -> Tuple[str, dict, dict]:
        spec = EXPECTED_PROJECTS[proj]
        nsf_path = os.path.join(root, "music", proj, spec["nsf"])
        if not os.path.isfile(nsf_path):
            raise RuntimeError(f"Missing built NSF file: {nsf_path} (run make nsf first)")
        rom_data = load_rom_playback_ticks(rom_capture_dir, proj)
        cap = capture_nsf_playback(nsf_path, rom_data["play_calls"], fceux_path)
        res = compare_nsf_vs_rom_ticks(proj, rom_data, cap["ticks"])
        res["nsf_sha256"] = verify_sound.sha256_file(nsf_path)
        res["meta"] = cap["meta"]
        return proj, res, rom_data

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
                # Capture past the part 1 -> part 2 transition (e.g. first_pass + 64 ticks)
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

    pp = sub.add_parser("test-playback", help="Compare built NSFs tick-by-tick against a validated ROM capture")
    pp.add_argument("--root", default=".", help="Repository root")
    pp.add_argument("--rom-capture", required=True, help="Validated ROM capture directory")
    pp.add_argument("--projects", default=None, help="Comma-separated project subset")
    pp.add_argument("--workers", type=int, default=2, help="Parallel FCEUX worker count")
    pp.add_argument("--negative-controls", action="store_true", help="Also verify negative-control detection")
    pp.add_argument("--json-out", default=None, help="Optional JSON report path")

    args = ap.parse_args(argv)
    projects = args.projects.split(",") if args.projects else list(verify_sound.PROJECTS)

    if args.cmd == "test-build":
        report = run_build_and_header_tests(os.path.abspath(args.root), projects)
        for proj in projects:
            info = report["projects"][proj]
            dmc_s = f"DMC={info['dmc']['base']}({info['dmc']['bytes']}B)" if info["dmc"] else "no DMC"
            print(
                f"NSF BUILD OK {proj:24s} {info['nsf']:24s} {info['bytes']:6d}B "
                f"{info['load_addr']} {dmc_s:17s} sha={info['sha256'][:12]}"
            )
        print("ALL NSF BUILD, HEADER, METADATA, DEPENDENCY, AND CLEANUP TESTS PASSED!")
    else:
        report = run_playback_tests(
            os.path.abspath(args.root),
            os.path.abspath(args.rom_capture),
            projects,
            args.fceux,
            workers=args.workers,
            run_negative_controls=args.negative_controls,
        )
        for proj in projects:
            r = report["projects"][proj]
            print(
                f"NSF PLAY  OK {proj:24s} plays={r['play_calls']:6d} "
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
