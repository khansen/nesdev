"""Link the MMC3 player's two fixed windows and verify a complete iNES file."""

from __future__ import annotations

from pathlib import Path
import shutil
import subprocess
import tempfile

import readback
from font import DEFAULT_EDITION_DATE, chr_rom, credit_data, screens
from packing import CATALOG, PAGE, PRG_SIZE, SWITCHABLE
from standalone import ROOT, xorobj2

HERE = Path(__file__).resolve().parent
LIB = ROOT / "lib/nes"
ROM = "Mixcart.nes"
# Mapper 4, vertical mirroring, 32 * 16 KiB PRG, 1 * 8 KiB CHR.
INES = b"NES\x1a\x20\x01\x41" + bytes(9)
FIXED = SWITCHABLE * PAGE


def link(menu, gap, patterns, edition_date):
    """Link one CPU address space. Discard the two switchable windows."""
    with tempfile.TemporaryDirectory(prefix="mmc3-") as temp:
        work = Path(temp)
        shutil.copyfile(HERE / "link.s", work / "link.s")
        (work / "patterns.bin").write_bytes(patterns)
        (work / "menu.bin").write_bytes(menu)
        templates = screens(edition_date)
        (work / "screens.bin").write_bytes(templates)
        for kind, options in xorobj2.parse_link_script(work / "link.s"):
            if kind != "link":
                continue
            obj = options["file"]
            name = Path(obj).with_suffix(".asm")
            flags = []
            if obj == "player.o":
                source = HERE / name
                if gap:
                    flags.append(f"-DAUTO_GAP_FRAMES={gap}")
            elif obj in ("tablecall.o", "bitmasktable.o", "vectors.o"):
                source = LIB / "common" / name
            else:
                source = LIB / "sound" / name
            subprocess.run(["xasm", "--debug", "-I" + str(LIB), "-I" + str(HERE),
                            "-DNO_SFX", "-DSOUND_HEADER_ONLY", "-DSOUND_BANKED_PATTERNS",
                            *flags, str(source), "-o", obj], cwd=work, check=True)
        subprocess.run(["xlnk", "link.s"], cwd=work, check=True)
        if xorobj2.decode_xorobj2(work / "player.o")["ram"]:
            raise ValueError("cartridge state must live outside the engine RAM pools")
        info = xorobj2.resolve_project(work)
        data = (work / "fixed.bin").read_bytes()
    spans = info["obj_spans"]
    lo, hi = spans["player.o"]
    end = max(b for name, (a, b) in spans.items() if name not in ("player.o", "vectors.o"))
    if len(data) != 4 * PAGE or end > 0x9000 or lo != CATALOG + len(menu) or hi > 0xFFFA:
        raise ValueError("fixed bank overflow or unexpected placement")
    if data[:len(patterns)] != patterns:
        raise ValueError("bank 62 pattern placement mismatch")
    if data[-PAGE:-PAGE+len(menu)] != menu or spans["vectors.o"] != (0xFFFA, 0x10000):
        raise ValueError("catalog or vector placement mismatch")
    for name, address in info["vectors"].items():
        if not lo <= address < hi or address != info["syms"][name]:
            raise ValueError(f"invalid {name} vector")
    if len(templates) > 4096 or data[4096:4096+len(templates)] != templates:
        raise ValueError("screen templates exceed bank 62 or are misplaced")
    info["free"] = [0xA000 - end - len(templates), 0xFFFA - hi]
    return data[:PAGE] + data[-PAGE:], info


def build(image, report, gap=0, edition_date=DEFAULT_EDITION_DATE):
    if len(report["selections"]) > 99:
        raise ValueError("display supports up to 99 entries")
    tiles = bytearray(chr_rom())
    for song in report["selections"]:
        if len(song["title"]) > 26:
            raise ValueError(f"{song['slug']}: Singles title exceeds 26 columns")
        for char in song["title"] + "".join(song["credits"]):
            start = ord(char) * 16
            if not 32 <= ord(char) <= 126 or (char != " " and not any(tiles[start:start+16])):
                raise ValueError(f"{song['slug']}: missing font glyph {char!r}")
    credits = credit_data(report["selections"])
    tiles[4096:4096+len(credits)] = credits
    used = report["banks"][63]["used"]
    prefix = image[FIXED:FIXED + report["banks"][62]["used"]]
    fixed, info = link(image[63*PAGE:63*PAGE+used], gap, prefix, edition_date)
    info["credit_bytes"] = len(credits)
    return INES + image[:FIXED] + fixed + tiles, info


def verify(rom, expected, songs, report):
    """Recheck the catalog and data through the final cartridge's physical pages."""
    if len(rom) != len(INES) + PRG_SIZE + PAGE or not rom.startswith(INES):
        raise ValueError("invalid mapper 4 cartridge")
    prg = rom[len(INES):-PAGE]
    n = report["banks"][63]["used"]
    start = FIXED + report["banks"][62]["used"]
    image = prg[:start] + bytes(63*PAGE-start) + prg[63*PAGE:63*PAGE+n] + bytes(PAGE-n)
    if readback.verify(image, songs) != report:
        raise ValueError("cartridge data disagrees with the catalog")
    if rom != expected:
        raise ValueError("fixed code, vectors or CHR disagree with the player build")
