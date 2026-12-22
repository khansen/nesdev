#!/usr/bin/env python3
"""Catalog, relocation and build tests. Only temporary trees are written."""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import replace
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import cartridge
import font
import pack
import packing
import standalone
from packing import PAGE, PRG_SIZE
from readback import Reader, verify
from standalone import ROOT, check_envelope, check_orders, check_stream, load, projects

PILOT = "wishmaster deadlock live-and-learn help"


def default_selection():
    """Read the curated album, which may omit registered projects."""
    env = os.environ.copy()
    for key in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES", "SONGS"):
        env.pop(key, None)
    return subprocess.check_output(
        ["make", "-s", "--no-print-directory", "-f", "-"],
        input="include songs.mk\nlist:\n\t@echo $(SONGS)\n",
        cwd=ROOT / "music/mixcart", env=env, text=True,
    ).split()


class Catalog(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lookup = {s.slug: s for s in load(sorted(projects.ALL_PROJECTS))}
        cls.songs = [cls.lookup[slug] for slug in default_selection()]
        cls.image = packing.pack(cls.songs)
        cls.report = verify(cls.image, cls.songs)

    def test_all(self):
        self.assertEqual(len(self.image), PRG_SIZE)
        totals = self.report["totals"]
        self.assertEqual((totals["selections"], totals["parts"], totals["ticks"]),
                         (62, 64, 760800))
        self.assertEqual((totals["patterns"], totals["unique_patterns"], totals["fixups"]),
                         (5219, 4963, 6186))
        self.assertEqual((totals["dmc_records"], totals["unique_samples"]), (699, 70))
        self.assertEqual(totals["resident_bytes"] + totals["pattern_bytes"] + totals["free"],
                         62 * PAGE + totals["fixed_pattern_bytes"])
        self.assertEqual(self.lookup["wishmaster"].end_orders, (45, 39))
        self.assertEqual(self.lookup["mega-jean-trooper"].end_orders, (42, 34))
        self.assertEqual(self.lookup["inferiority-complex"].ticks, 12880)
        self.assertEqual(self.lookup["melting-pot-of-songs"].ticks, 8960)
        self.assertEqual(self.lookup["save-your-tears"].ticks, 14336)
        self.assertEqual(self.lookup["eight-bit-or-not"].ticks, 7636)
        self.assertEqual(self.lookup["moon-magic"].ticks, 3648)
        self.assertEqual(self.lookup["my-baby-just-cares-for-wii"].ticks, 11200)
        self.assertEqual(self.lookup["open-plains"].ticks, 6144)
        print("Full selection", self.report["sha256"], totals, flush=True)

    def test_cartridge(self):
        # This fixture skips the title overrides. Use short titles for the list.
        songs = [replace(song, title=f"Track {i}") for i, song in enumerate(self.songs)]
        image = packing.pack(songs)
        report = verify(image, songs)
        rom, info = cartridge.build(image, report)
        cartridge.verify(rom, rom, songs, report)
        self.assertEqual(rom[:7], b"NES\x1a\x20\x01\x41")
        self.assertEqual(len(rom), 16 + PRG_SIZE + PAGE)
        for pos in (6, 16, 16+62*PAGE, 16+63*PAGE, 16+PRG_SIZE-4, -1):
            with self.subTest(offset=pos):
                changed = bytearray(rom)
                changed[pos] ^= 1
                self.assertRaises(ValueError, cartridge.verify, bytes(changed), rom, songs, report)
        self.assertTrue(all(n >= 0 for n in info["free"]))

    def test_fixed_bank_patterns(self):
        # The 61-song edition uses both pages before prefix sharing kicks in.
        # Corrupt a pattern in each page, including the one after the menu.
        songs = [replace(song, title=f"Track {i}") for i, song in enumerate(self.songs)
                 if song.slug != "double-dragon-ii-vs-f1"]
        image = packing.pack(songs)
        report = verify(image, songs)
        rom, _ = cartridge.build(image, report)
        for bank in (62, 63):
            with self.subTest(bank=bank):
                ranges = report["banks"][bank]["ranges"]
                first = next(r for r in ranges if r["kind"] == "pattern")
                offset = bank * PAGE + first["offset"]
                bad = bytearray(rom)
                bad[len(cartridge.INES) + offset] ^= 1
                # Pass the damaged ROM as both arguments to exercise readback
                # independently of the final full-image comparison.
                with self.assertRaisesRegex(ValueError, "pattern .* has changed"):
                    cartridge.verify(bytes(bad), bytes(bad), songs, report)
        self.assertTrue(all(e["bank"] < 62 for e in report["selections"]))

        smaller = [s for s in songs if s.slug != "moon-magic"]
        report = verify(packing.pack(smaller), smaller)
        self.assertNotIn("fixed_pattern_bytes", report["totals"])
        self.assertEqual(report["banks"][62]["used"], 0)
        self.assertFalse(any(r["kind"] == "pattern" for r in report["banks"][63]["ranges"]))

    def test_credits(self):
        # Include the three songs outside the full cartridge and exercise
        # every credit at a different index from the default Album.
        songs = [dict(slug=s.slug, credits=s.credits) for s in reversed(self.lookup.values())]
        data = font.credit_data(songs)
        self.assertLessEqual(len(data), 4096)
        self.assertEqual(self.lookup["eight-bit-or-not"].credits, ("Michael Jackson", "Koji Kondo"))
        self.assertEqual(self.lookup["double-dragon-ii-vs-f1"].credits, ("Kazunaka Yamane", "Hans Zimmer"))
        self.assertEqual(self.lookup["welcome-to-paradise"].credits, ("Green Day", "Hirokazu Tanaka"))
        self.assertEqual(projects.nsf_artist(projects.get_project("melting-pot-of-songs")),
                         "Lady Gaga/Terashima/Muraoka")
        pos = len(songs) * 2
        for i, song in enumerate(songs):
            self.assertEqual(int.from_bytes(data[2*i:2*i+2], "big"), 0x1000 + pos)
            lines = []
            while data[pos]:
                y, x = divmod(data[pos], 32)
                n = data[pos+1]
                self.assertTrue(0 <= y <= 4 and 2 <= x and x + n <= 30)
                self.assertEqual(x, (32-n)//2)
                if not lines:
                    self.assertEqual(y, 0, song["slug"])
                    heading = "ORIGINAL ARTIST" if len(song["credits"]) == 1 else "ORIGINAL ARTISTS"
                    self.assertEqual(data[pos+2:pos+2+n], heading.translate(font.CREDIT_LABEL).encode("ascii"))
                lines.append(data[pos+2:pos+2+n].decode("ascii"))
                pos += 2 + n
            pos += 1
            if len(song["credits"]) <= 4:
                self.assertEqual(lines[1:], list(song["credits"]), song["slug"])
            else:
                self.assertEqual(", ".join(lines[1:]), ", ".join(song["credits"]), song["slug"])
        self.assertEqual(pos, len(data))
        self.assertEqual(projects.nsf_artist({"credits": ["X"*31]}), "X"*31)
        with self.assertRaisesRegex(ValueError, "1-31"):
            projects.nsf_artist({"title": "Test", "credits": ["X"*32]})
        for invalid in ([], [""], ["X"*29], ["X"*28]*5, ["Å"]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                font.credit_data([dict(slug="bad", credits=invalid)])
        with self.assertRaisesRegex(ValueError, "second CHR"):
            font.credit_data([dict(slug="large", credits=["X"*28]*4)] * 60)

    def test_title_tiles(self):
        tiles = cartridge.chr_rom()
        self.assertEqual(len(tiles), 8192)
        for ch in range(33, 127):
            self.assertTrue(any(tiles[ch*16:ch*16+16]), chr(ch))
        with patch.object(cartridge, "chr_rom", return_value=bytes(8192)):
            self.assertRaisesRegex(ValueError, "missing font glyph",
                                   cartridge.build, self.image, self.report)

    def test_editions(self):
        no_samples = [s for s in self.lookup.values() if not s.samples]
        nsf = [self.lookup[k] for k in projects.NSF_ONLY_PROJECTS]
        for group in [no_samples, nsf, self.songs[:12], self.songs[:13],
                      [self.lookup["wishmaster"]], [self.lookup["help"]]]:
            with self.subTest(count=len(group), first=group[0].slug):
                report = verify(packing.pack(group), group)
                self.assertEqual([s["slug"] for s in report["selections"]], [s.slug for s in group])
                self.assertEqual(report["totals"]["dmc_records"], sum(len(s.samples) for s in group))
        self.assertEqual({s.slug for s in no_samples},
                         {slug for slug, spec in projects.PROJECT_SPECS.items()
                          if spec["dmc_base"] is None})
        self.assertEqual(len(nsf), 7)
        self.assertEqual(self.lookup["double-dragon-ii-vs-f1"].ticks, 3840)
        self.assertEqual(self.lookup["i-like-it-mega-man-style"].ticks, 5376)

    def test_pattern_sharing(self):
        entries = self.report["selections"]
        shared = next(r for b in self.report["banks"] for r in b["ranges"]
                      if r["kind"] == "pattern" and
                      len({owner.split("/")[0] for owner in r["owners"]}) > 1)
        slugs = {owner.split("/")[0] for owner in shared["owners"]}
        pair = [self.lookup[e["slug"]] for e in entries if e["slug"] in slugs][:2]
        before = verify(packing.pack(pair), pair)
        self.assertTrue(any(r["kind"] == "pattern" and
                            len({v.split("/")[0] for v in r["owners"]}) == 2
                            for b in before["banks"] for r in b["ranges"]))
        after = verify(packing.pack(pair[:1]), pair[:1])
        self.assertNotIn(pair[1].slug + "/", json.dumps(after))

    def test_shared_payload_survives_omission(self):
        group = [self.lookup[key] for key in ("deadlock", "satellite-one")]
        report = verify(packing.pack(group), group)
        self.assertLess(report["totals"]["sample_copies"], report["totals"]["dmc_records"])
        reduced = verify(packing.pack(group[:1]), group[:1])
        self.assertNotIn("satellite-one", json.dumps(reduced))
        self.assertEqual(reduced["totals"]["sample_copies"], 2)

    def test_sample_prefixes(self):
        # Two candidates have the same prefix. Choose deterministically, and
        # never share a near match or a substring at a nonzero offset.
        short = bytes(17)
        long = short + bytes(16)
        other = short + b"a" * 16
        different = bytes(16) + b"b"
        shifted = b"x" * 16 + short
        expected = {short: long, long: long, other: other,
                    shifted: shifted, different: different}
        self.assertEqual(packing.sample_hosts(expected), expected)
        self.assertEqual(packing.sample_hosts(reversed(expected)), expected)

    def test_all_sample_tails(self):
        # A short fetch can end inside another sample. Exercise every distinct
        # programmed end, including those not at the end of a stored block.
        tested = set()
        for entry in self.report["selections"]:
            slug, bank = entry["slug"], entry["bank"]
            song = self.lookup[slug]
            table = bank * PAGE + entry["dmc_table"] - packing.R6
            for i, source in enumerate(song.samples):
                start = bank * PAGE + 64 * self.image[table + 4*i + 2]
                last = start + len(source.payload) - 1
                if (start, last) in tested:
                    continue
                image = bytearray(self.image)
                image[last] ^= 1
                with self.subTest(slug=slug, sample=i, last=last):
                    with self.assertRaisesRegex(ValueError, "changed DMC bytes"):
                        Reader(bytes(image)).check_kit(song, bank, entry["dmc_table"])
                tested.add((start, last))
        starts = {start for start, last in tested}
        self.assertEqual(len(starts), self.report["totals"]["sample_copies"])
        self.assertGreater(len(tested), len(starts))

    def test_every_range_and_pointer_is_checked(self):
        locations = {}
        for bank in self.report["banks"]:
            for r in bank["ranges"]:
                start = bank["bank"] * PAGE + r["offset"]
                locations.setdefault(r["kind"], (start, r["size"]))
        for kind in ("entry", "count", "title", "pattern", "pattern_banks", "header",
                     "resident", "dmc_table", "sample", "padding"):
            with self.subTest(kind=kind):
                begin, size = locations[kind]
                image = bytearray(self.image)
                image[begin + size - 1] ^= 1
                with self.assertRaises(ValueError):
                    verify(bytes(image), self.songs)
        self.assertRaises(ValueError, verify, self.image[:-1], self.songs)
        image = bytearray(self.image)
        image[-1] = 1
        self.assertRaises(ValueError, verify, bytes(image), self.songs)

    def test_crossing_and_invalid_addresses(self):
        songs = [self.lookup["wishmaster"]]
        original = packing.pack(songs)
        ranges = verify(original, songs)["banks"][0]["ranges"]
        pos = {r["kind"]: r["offset"] for r in ranges}
        for at, data in [(pos["dmc_table"] + 2, b"\x80"),
                         (pos["pattern_banks"], b"\x3e"),
                         (pos["header"] + 4, b"\xff\xdf"),
                         (pos["resident"], b"\x00\xa0"),
                         (pos["resident"] + songs[0].parts[1].first, b"\xff\xbf")]:
            with self.subTest(offset=at):
                changed = bytearray(original)
                changed[at:at+len(data)] = data
                self.assertRaises(ValueError, verify, bytes(changed), songs)

    def test_bad_inputs(self):
        for invalid in [[], ["../help"], ["unknown"], ["help", "help"]]:
            self.assertRaises(ValueError, load, invalid)
        self.assertRaises(ValueError, check_stream, b"\x01\x01\xf2", False, 1, 0)
        self.assertRaises(ValueError, check_stream, b"\x01\x01\xb1\xf3", False, 1, 0)
        self.assertRaises(ValueError, check_stream, b"\x01\x01\x03", True, 1, 3)
        self.assertRaises(ValueError, check_orders, b"\x01\xff", [(0, 0)], [b""], 0, 0)
        self.assertRaises(ValueError, check_envelope, b"\x00\xff\x02")
        song = self.lookup["help"]
        part = song.parts[0]
        large = replace(part, patterns=(bytes(PAGE + 1),))
        with self.assertRaisesRegex(ValueError, "R7 bank"):
            packing.pack([replace(song, parts=(large,))])
        with self.assertRaisesRegex(ValueError, "R6 bank"):
            packing.pack([replace(song, samples=(self.lookup["deadlock"].samples[0],) * 2048)])
        with self.assertRaisesRegex(ValueError, "catalog overflow"):
            patterns = tuple(bytes([i]) * PAGE for i in range(63))
            packing.pack([replace(song, parts=(replace(part, patterns=patterns),))])


class Sandbox(unittest.TestCase):
    @contextmanager
    def sandbox(self, *slugs):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            shutil.copytree(ROOT / "lib", root / "lib")
            for name in ["mixcart", *slugs]:
                shutil.copytree(ROOT / "music" / name, root / "music" / name,
                                ignore=shutil.ignore_patterns("build", "__pycache__", "*.nsf", "*.o"))
            directory = root / "music/mixcart"
            output = directory / "build"

            def files():
                return tuple((output / n).read_bytes() for n in (pack.IMAGE, pack.REPORT, cartridge.ROM))

            def make(slugs, *args, error=None, expect=()):
                env = os.environ.copy()
                for key in ("MAKEFLAGS", "MFLAGS", "MAKELEVEL", "MAKEOVERRIDES",
                            "EDITION_DATE", "MIXCART_SETTINGS"):
                    env.pop(key, None)
                before = files() if error else None
                cmd = ["make", "SONGS=" + slugs, *args]
                run = subprocess.run(cmd, cwd=directory, env=env, text=True, capture_output=True)
                if error:
                    self.assertNotEqual(run.returncode, 0, cmd)
                    self.assertIn(error, run.stderr)
                    self.assertEqual(files(), before)
                else:
                    self.assertEqual(run.returncode, 0, run.stdout[-500:] + run.stderr)
                    for text in expect:
                        self.assertIn(text, run.stdout)
                return files()

            yield root, make


class Builds(Sandbox):
    def test_reports(self):
        with self.sandbox(*PILOT.split()) as (_, make):
            full = make(PILOT, "size-report", expect=("Bank 62 free", "Engine allocations", "Credits:"))
            listing = make("help deadlock", "credits", "TITLE_help=Live",
                           expect=(" 1  Live  /  The Beatles, Koji Kondo, Kinuyo Yamashita\n"
                                   " 2  Deadlock  /  Elwood",))
            self.assertEqual(listing, full)
            self.assertEqual(make(PILOT, "duration-report",
                                  expect=("Full passes 50543 ticks", "automatic 50113 ticks")), full)
            make("deadlock", "TICKS_deadlock=42", "duration-report",
                 expect=("deadlock (override)", "Full passes 9728 ticks", "automatic 42 ticks"))

    def test_automatic_durations(self):
        # Pin the silence removed beyond the usual 60-tick margin. A change
        # to a first-pass length needs a fresh check of that song's ending.
        shortened = {
            "a-day-in-the-life": 85,
            "candy-shop": 42,
            "castlevania-the-adventure": 100,
            "commando-rambo-combo": 164,
            "countdown-to-extinction": 180,
            "eh-eh": 70,
            "eight-bit-or-not": 152,
            "everybodys-changing": 121,
            "fort-boyard-mashup": 526,
            "froeken-franzen": 390,
            "game-of-thrones-mashup": 527,
            "harder-better-faster-stronger": 100,
            "help": 133,
            "i-want-to-break-free": 40,
            "inferiority-complex": 140,
            "is-it-scary": 88,
            "last-christmas": 53,
            "legend-of-the-black-shawarma": 373,
            "levva-livet": 265,
            "libertango": 262,
            "live-and-learn": 57,
            "melting-pot-of-songs-2": 388,
            "mr-brownstone": 176,
            "pyt": 254,
            "ripe-seeds-praying-hands": 327,
            "road-to-confrontation": 136,
            "smooth-criminal": 225,
            "super-castlevania-iv-stage-2": 172,
            "super-mario-land-world-1": 39,
            "sweet-child-o-mine": 341,
            "the-name-of-the-game": 413,
            "the-ocean": 223,
            "the-swing-of-things": 162,
            "the-way-you-make-me-feel": 133,
            "there-must-be-an-angel": 142,
            "trojan-mashup": 97,
            "wanna-be-startin-somethin": 84,
        }
        slugs = default_selection()
        with self.sandbox(*slugs) as (_, make):
            report = json.loads(make(" ".join(slugs))[1])
        clocks = {}
        for entry in report["selections"]:
            slug = entry["slug"]
            with self.subTest(song=slug):
                full = standalone.duration(slug, projects.get_project(slug), clocks)
                self.assertEqual(full - 60 - entry["ticks"], shortened.get(slug, 0))
        self.assertEqual(report["totals"]["ticks"], 749900)

    def test_playlist_settings(self):
        with self.sandbox("dire-dire-docks", "eh-eh") as (root, make):
            settings = root / "overrides.mk"
            settings.write_text("EDITION_DATE := 2027-01-15\nAUTO_GAP_FRAMES := 30\n"
                                "TICKS_dire-dire-docks := 14160\nTITLE_eh-eh := Short title\n")
            option = f"MIXCART_SETTINGS={settings}"
            songs = "eh-eh dire-dire-docks"
            files = make(songs, option, "duration-report")
            report = json.loads(files[1])
            self.assertEqual(report["edition_date"], "2027-01-15")
            self.assertEqual(report["auto_gap_frames"], 30)
            first, second = report["selections"]
            self.assertEqual(first["title"], "Short title")
            self.assertEqual(second["ticks"], 14160)
            self.assertEqual(make(songs, option, "verify"), files)
            custom = make(songs, option, "TICKS_dire-dire-docks=100")
            self.assertEqual(json.loads(custom[1])["selections"][1]["ticks"], 100)
            settings.unlink()
            make(songs, option, error="overrides.mk")

    def test_edition_date(self):
        with self.sandbox("help") as (_, make):
            original = make("help")
            # Root nametable at $9000, row 12, column 11.
            offset = 16 + 62*PAGE + 0x1000 + 12*32 + 11
            self.assertEqual(original[2][offset:offset+10], cartridge.DEFAULT_EDITION_DATE.encode())
            option = "EDITION_DATE=2028-02-29"
            dated = make("help", option)
            self.assertEqual(dated[0], original[0])
            self.assertEqual(json.loads(dated[1])["edition_date"], "2028-02-29")
            expected = bytearray(original[2])
            expected[offset:offset+10] = b"2028-02-29"
            self.assertEqual(dated[2], expected)
            self.assertEqual(make("help", "verify", option), dated)
            make("help", "verify", error="disagree")
            for value in ("", "2026-02-29", "2026-13-01", "2026-1-01", "20261221", "2026-W52-1"):
                make("help", f"EDITION_DATE={value}", error="EDITION_DATE")
            self.assertEqual(make("help"), original)

    def test_automatic_gap(self):
        with self.sandbox("help") as (_, make):
            original = make("help", "AUTO_GAP_FRAMES=0")
            self.assertEqual(json.loads(original[1])["auto_gap_frames"], 0)
            for gap in (1, 30, 255):
                option = f"AUTO_GAP_FRAMES={gap}"
                files = make("help", option)
                self.assertEqual(files[0], original[0])  # Same PRG catalog and song clocks
                self.assertNotEqual(files[2], original[2])
                self.assertEqual(json.loads(files[1])["auto_gap_frames"], gap)
                self.assertEqual(make("help", option, "verify"), files)
            for value in ("", "-1", "256", "1.5", "1x", "00", "01", "030"):
                make("help", f"AUTO_GAP_FRAMES={value}", error="AUTO_GAP_FRAMES")
            self.assertEqual(make("help", "AUTO_GAP_FRAMES=0"), original)

    def test_hyphenated_overrides(self):
        with self.sandbox("eh-eh") as (root, make):
            manifest = root / "music/mixcart/songs.mk"
            with manifest.open("a") as f:
                f.write("\nTITLE_eh-eh := From Songs Mk\nTICKS_eh-eh := 555\nVISUALIZER_eh-eh := 9\n")
            for shell in ("/bin/sh", "/bin/dash", "/bin/zsh"):
                if not Path(shell).exists():
                    continue
                with self.subTest(shell=shell):
                    # Force a shell even when Make could otherwise exec Python directly.
                    args = ["SHELL=" + shell, "PYTHON=true && python3"]
                    for overrides, expected in [
                        ([], ("From Songs Mk", 555, 9)),
                        (["TITLE_eh-eh=Eh, Eh's  (A=B & C)", "TICKS_eh-eh=42", "VISUALIZER_eh-eh=3"],
                         ("Eh, Eh's  (A=B & C)", 42, 3)),
                    ]:
                        result = make("eh-eh", *args, *overrides)
                        entry = json.loads(result[1])["selections"][0]
                        self.assertEqual((entry["title"], entry["ticks"], entry["visualizer"]), expected)
                        self.assertEqual(make("eh-eh", "verify", *args, *overrides), result)

    def test_override_names(self):
        with self.sandbox("help") as (root, make):
            before = make("help")
            # A registered, omitted song needs neither source files nor a catalog entry.
            self.assertEqual(make("help", "TITLE_eh-eh=Short"), before)
            for key in ("TICKS_deadlok", "TITLE_eh_eh", "VISUALIZER_no-such-project"):
                with self.subTest(key=key):
                    make("help", key + "=42", error=key + ": unknown project")
            with (root / "music/mixcart/songs.mk").open("a") as f:
                f.write("\nTITLE_deadlok := Typo\n")
            make("help", "verify", error="TITLE_deadlok: unknown project")

    def test_make(self):
        with self.sandbox(*PILOT.split()) as (root, make):
            directory = root / "music/mixcart"
            full = make(PILOT)
            manifest = json.loads(full[1])
            self.assertEqual(manifest["totals"]["ticks"], 50113)
            self.assertEqual(manifest["totals"]["dmc_records"], 44)
            self.assertEqual([s["slug"] for s in manifest["selections"]], PILOT.split())
            smaller = PILOT.replace("deadlock ", "")
            reduced = make(smaller)
            self.assertNotIn(b"deadlock", reduced[1])
            self.assertNotIn(b"Deadlock", reduced[0])
            subprocess.run(["make", "clean"], cwd=directory, check=True)
            self.assertEqual(make(smaller), reduced)
            reverse = make(" ".join(reversed(PILOT.split())))
            self.assertEqual(full[0][:63*PAGE], reverse[0][:63*PAGE])
            self.assertNotEqual(full[0], reverse[0])
            self.assertEqual(make(PILOT), full)
            self.assertEqual(make(PILOT, "verify"), full)
            changed = make("deadlock", "TITLE_deadlock=Demo", "TICKS_deadlock=42",
                           "VISUALIZER_deadlock=7")
            entry = json.loads(changed[1])["selections"][0]
            self.assertEqual((entry["title"], entry["ticks"], entry["visualizer"]), ("Demo", 42, 7))
            self.assertEqual(make(PILOT), full)
            make("", error="empty")
            make("help help", error="duplicate")
            make("not-a-song", error="unknown")
            make("help", "TICKS_help=65536", error="TICKS_help")
            make("help", "TICKS_help=0", error="TICKS_help")
            edge = make("help", "TITLE_help="+"x"*26, "TICKS_help=1")
            self.assertEqual(json.loads(edge[1])["selections"][0]["ticks"], 1)
            self.assertEqual(make(PILOT), full)
            make("help", "TITLE_help=" + "x"*8192, error="fixed bank")
            make("help", "TITLE_help=" + "x"*27, error="26 columns")
            rom = directory / "build" / cartridge.ROM
            rom.write_bytes(full[2][:-1])
            make(PILOT, "verify", error="invalid mapper 4")
            self.assertEqual(make(PILOT), full)
            (root / "music/deadlock/Makefile").write_text("$(error deliberately broken)\n")
            self.assertEqual(make(smaller), reduced)
            make(PILOT, error="deadlock")
            (root / "music/help/song.inc").write_bytes(b"; stale\n")
            make("help", error="song.inc")
            self.assertFalse(list((root / "music").glob("*/*.nsf")))
            self.assertFalse(list((root / "music").glob("*/*.o")))

    def test_publication_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)
            good = {pack.REPORT: b"map", pack.IMAGE: b"image", cartridge.ROM: b"good"}
            bad = {name: b"changed" for name in good}
            pack.publish(out, good)
            original = os.replace

            def fail_image(src, dst):
                if dst.name == cartridge.ROM:
                    raise OSError("late failure")
                original(src, dst)

            with patch("os.replace", fail_image):
                self.assertRaises(OSError, pack.publish, out, bad)
            self.assertEqual({f.name: f.read_bytes() for f in out.iterdir()}, good)


if __name__ == "__main__":
    unittest.main(verbosity=2)
