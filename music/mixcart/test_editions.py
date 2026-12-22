#!/usr/bin/env python3
"""Build alternate manifests in isolation and boot each in NTSC FCEUX."""

import json
import subprocess
import sys
import unittest

from test_pack import PILOT, Sandbox, projects


class Editions(Sandbox):
    def test_subsets(self):
        slugs = sorted(projects.ALL_PROJECTS)
        pilot = PILOT.split()
        no_dmc = [s for s in slugs if projects.get_project(s).get("dmc_base") is None]
        # Include timing-only fifth tracks outside the default playlist.
        self.assertIn("my-baby-just-cares-for-wii", no_dmc)
        editions = [
            pilot, pilot[::-1], pilot, ["wishmaster"], ["help"],
            ["deadlock", "satellite-one"], ["deadlock"], no_dmc,
            projects.NSF_ONLY_PROJECTS, slugs[:12], slugs[:13],
            # Controls pause and resume the last song. Exercise all five artist rows.
            ["help", "fort-boyard-mashup"],
        ]
        with self.sandbox(*sorted(set().union(*editions))) as (root, make):
            original = None
            for group in editions:
                with self.subTest(songs=group):
                    print("Testing", *group, flush=True)
                    # Exercise the actual Album countdown without needing
                    # another full-length pass for every permutation.
                    limits = [f"TICKS_{s}={i+1}" for i, s in enumerate(group)]
                    # Exercise single-song wrap and shuffled/ordered transitions
                    # at both ends of the supported automatic wait range.
                    gap = 1 if group == ["help"] else 255 if group == ["deadlock", "satellite-one"] else 0
                    files = make(" ".join(group), *limits, f"AUTO_GAP_FRAMES={gap}")
                    if group == pilot:
                        if original is None:
                            original = files
                        self.assertEqual(files, original)
                    entries = json.loads(files[1])["selections"]
                    self.assertEqual([e["slug"] for e in entries], group)
                    if group == no_dmc:
                        self.assertTrue(all(e["dmc_records"] == 0 for e in entries))
                    self.assertEqual([e["ticks"] for e in entries], list(range(1, len(group)+1)))
                    subprocess.run([sys.executable, "-B", "test_cartridge.py", "--projects", "all",
                                    "--limit", "64", "--album"],
                                   cwd=root / "music/mixcart", check=True)

    def test_omission(self):
        with self.sandbox("help", "deadlock", "wishmaster") as (root, make):
            make("help deadlock wishmaster")
            (root / "music/wishmaster/Makefile").write_text("$(error broken input)\n")
            make("help deadlock", "TICKS_help=1", "TICKS_deadlock=2", "AUTO_GAP_FRAMES=30",
                 "EDITION_DATE=2028-02-29", "verify-diff",
                 expect=("PASS Album: 2 selections, 3 active ticks and wrap",))
            make("help deadlock wishmaster", error="wishmaster")


if __name__ == "__main__":
    unittest.main(verbosity=2)
