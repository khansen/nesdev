"""Build NES planar tiles and the three static nametables."""

# Keep the default independent of the build clock.
DEFAULT_EDITION_DATE = "2026-12-21"

# Fallback for extra printable ASCII characters, five columns each.
ROWS = [
    "0000000000 00005f0000 0007000700 147f147f14 242a7f2a12 2313086462 3649552250 0000030000",
    "001c224100 0041221c00 14083e0814 08083e0808 0040300000 0808080808 0000600000 2010080402",
    "3e5149453e 00427f4000 6251494946 2241494936 1814127f10 2745454539 3e49494932 0161190503",
    "3649494936 264949493e 0000360000 0040360000 0814224100 1414141414 0041221408 0201590906",
    "3e415d551e 7e0909097e 7f49494936 3e41414122 7f4141221c 7f49494941 7f09090901 3e4149497a",
    "7f0808087f 00417f4100 204040403f 7f08142241 7f40404040 7f020c027f 7f0408107f 3e4141413e",
    "7f09090906 3e4151215e 7f09192946 2649494932 01017f0101 3f4040403f 1f2040201f 7f2018207f",
    "6314081463 0304780403 6151494543 007f414100 0204081020 0041417f00 0402010204 4040404040",
    "0001020400",
]


# From gb-compilation/src/ui/font.bin, merging the Game Boy planes
# into an ink mask so that each NES palette can select its own color.
GB_CHARS = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ:*!-%'"
GB_FONT = bytes.fromhex("""
0000000000000000 384cc6c6c6643800 1838181818187e00 7cc60e3c78e0fe00
7e0c183c06c67c00 1c3c6cccfe0c0c00 fcc0fc0606c67c00 3c60c0fcc6c67c00
fec60c1830303000 78c4e47886867c00 7cc6c67e060c7800 386cc6c6fec6c600
fcc6c6fcc6c6fc00 3c66c0c0c0663c00 f8ccc6c6c6ccf800 fec0c0fcc0c0fe00
fec0c0fcc0c0c000 3e60c0cec6663e00 c6c6c6fec6c6c600 3c18181818183c00
1e060606c6c67c00 c6ccd8f0d8ccc600 6060606060607e00 c6eefefed6c6c600
c6e6f6fedecec600 7cc6c6c6c6c67c00 fcc6c6fcc0c0c000 7cc6c6c6decc7a00
fcc6c6fcd8ccc600 78ccc07c06c67c00 7e18181818181800 c6c6c6c6c6c67c00
c6c6c6ee7c381000 c6c6d6fefeeec600 c6ee7c387ceec600 6666663c18181800
fe0e1c3870e0fe00 000c0c00000c0c00 c0f0fcfefcf0c000 1c1c1c1c18001818
0000007e7e000000 c2c4081020468600 001c0c1c18000000
""")


# Alternate ink for headings, with the same letterforms as the normal font.
CREDIT_LABEL = {ord(ch): i for i, ch in enumerate(dict.fromkeys("ORIGINALARTISTS"), 7)}


def chr_rom():
    pixels = bytearray(8192)
    strokes = bytes.fromhex(" ".join(ROWS))
    strokes += strokes[33*5:59*5] + bytes.fromhex("0814364100 00007f0000 0041361408 0804081008")
    for tile in range(32, 127):
        x = (tile - 32) * 5
        for row in range(7):
            pixels[tile * 16 + row] = sum(
                ((col >> row) & 1) << (6 - i) for i, col in enumerate(strokes[x:x+5]))

    def tile(index, lo, hi=bytes(8)):
        pixels[16*index:16*index+16] = bytes(lo) + bytes(hi)

    for i, ch in enumerate(GB_CHARS):
        for c in (ch, ch.lower()):
            tile(ord(c), GB_FONT[8*i:8*i+8])
    for c, rows in zip("()+,.", ["0c18303030180c00", "30180c0c0c183000",
                                 "0018187e18180000", "0000000018183000", "0000000000181800"]):
        tile(ord(c), bytes.fromhex(rows))

    # Navigation, mute, thin divider, empty and full meter segments.
    tile(1, bytes(8), [64, 96, 112, 120, 112, 96, 64, 0])
    tile(2, bytes(8), [198, 108, 56, 56, 108, 198, 0, 0])
    tile(3, [0, 0, 0, 126, 0, 0, 0, 0], [0, 0, 0, 126, 0, 0, 0, 0])
    tile(4, [0, 0, 0, 0, 0, 0, 126, 0], [0, 0, 0, 0, 0, 0, 126, 0])
    tile(5, [126] * 7 + [0])
    tile(6, bytes(8), [126] * 7 + [0])

    for ch, index in CREDIT_LABEL.items():
        tile(index, bytes(8), pixels[16*ch:16*ch+8])

    # MIXCART in tiles 128..247. Each cell is a 3x3 pixel block.
    wordmark = (
        "###.....### ### ###...### ..###### ..####.. ######.. #########",
        "####...#### ### ###...### .####### .######. #######. #########",
        "#####.##### ### .###.###. ######## ######## ######## #########",
        "########### ### .#######. ###..... ###..### ###..### ...###...",
        "########### ### ..#####.. ###..... ###..### ###..### ...###...",
        "###.###.### ### ...###... ###..... ######## ######## ...###...",
        "###..#..### ### ...###... ###..... ######## #######. ...###...",
        "###.....### ### ..#####.. ###..... ######## ######.. ...###...",
        "###.....### ### .#######. ###..... ###..### ###.###. ...###...",
        "###.....### ### .###.###. ######## ###..### ###..### ...###...",
        "###.....### ### ###...### .####### ###..### ###..### ...###...",
        "###.....### ### ###...### ..###### ###..### ###..### ...###...",
    )

    assert len(wordmark) == 12 and all(len(row) == 62 for row in wordmark)

    def logo(x, y):
        # Center the 186x36 lettering in a 192x40 tile area.
        x, y = x - 3, y - 2
        if 0 <= x < 186 and 0 <= y < 36 and wordmark[y//3][x//3] == "#":
            return 1 if y < 18 else 2
        return 0

    for i in range(120):
        y, x = divmod(i, 24)
        rows = [[logo(x*8+u, y*8+v) for u in range(8)] for v in range(8)]
        tile(128+i, *[[sum(((b >> plane) & 1) << (7-u) for u, b in enumerate(row))
                       for row in rows] for plane in (0, 1)])
    return bytes(pixels)


def screens(edition_date=DEFAULT_EDITION_DATE):
    """Three consecutive 1 KiB nametables, including their attribute tables."""
    def put(x, y, text):
        data = text.encode("ascii") if isinstance(text, str) else bytes(text)
        assert 0 <= x and x+len(data) <= 32 and 0 <= y < 30
        buf[32*y+x:32*y+x+len(data)] = data

    def ink(first, last, palette):
        for y in range(first, last, 2):
            for i in range(8):
                buf[960 + (y//4)*8+i] |= (palette * 5) << (4 if y & 2 else 0)

    root = buf = bytearray(1024)
    ink(4, 10, 1)
    ink(12, 14, 2)
    ink(26, 28, 3)
    for y in range(5):
        start = 128 + y * 24
        put(4, 5+y, range(start, start + 24))
    put(11, 12, edition_date)
    for i, text in enumerate(("ALBUM", "SHUFFLE", "SINGLES")):
        put(13, 16+3*i, text)
    put(9, 26, "MADE IN NORWAY")

    singles = buf = bytearray(1024)
    ink(2, 4, 1)
    put(2, 2, "SINGLES")
    for y in range(0, 12, 2):
        ink(6+2*y, 8+2*y, 3)

    play = buf = bytearray(1024)
    ink(2, 4, 1)
    ink(6, 8, 3)
    ink(8, 18, 2)
    ink(18, 20, 1)
    put(2, 2, "PLAY")
    put(2, 6, [3] * 28)
    for i, name in enumerate(("UP  PULSE 1", "DN  PULSE 2", "LT  TRI", "RT  NOISE", "SEL DMC")):
        put(2, 8+2*i, name)
    put(3, 18, "B -     MASTER VOL     + A")

    # At $9C00. The blank last row clears the fifth name during pause.
    pause = buf = bytearray(6 * 32)
    for y, label in enumerate(("RESUME", "RESTART", "PREV SONG", "NEXT SONG", "QUIT")):
        put(12, y, label)
    return bytes(root + singles + play + pause)


def credit_rows(song):
    """Center artist names as whole units within the 28 overscan-safe columns."""
    artists = song["credits"]
    if not artists or any(not name.strip() or not name.isascii() or not name.isprintable()
                          or len(name) > 28 for name in artists):
        raise ValueError(f"{song['slug']}: invalid artist name or wider than 28 columns")
    lines = []
    for name in artists:
        if len(artists) > 5 and lines and len(lines[-1]) + 2 + len(name) <= 28:
            lines[-1] += ", " + name
        else:
            lines.append(name)
    if len(lines) > 5:
        raise ValueError(f"{song['slug']}: original credits exceed five rows")
    label = "ORIGINAL ARTIST" if len(artists) == 1 else "ORIGINAL ARTISTS"
    # The panel starts on screen row 21, two blank rows below MASTER VOL.
    rows = {0: label}
    positions = {1: (2,), 2: (2, 4), 3: (2, 3, 4), 4: (1, 2, 3, 4), 5: (1, 2, 3, 4, 5)}
    rows.update(zip(positions[len(lines)], lines))
    return rows


def credit_data(selections):
    """PPU $1000 holds a table of big-endian PPU addresses, then tile runs."""
    data = bytearray(2 * len(selections))
    for i, song in enumerate(selections):
        data[2*i:2*i+2] = (0x1000 + len(data)).to_bytes(2, "big")
        rows = credit_rows(song)
        for row, line in rows.items():
            # Offset within the panel, byte count, and literal tile IDs.
            data.extend((row * 32 + (32 - len(line)) // 2, len(line)))
            if row == 0:
                line = line.translate(CREDIT_LABEL)
            data.extend(line.encode("ascii"))
        data.append(0)  # No run starts at column 0.
        if len(data) > 4096:
            raise ValueError("credits exceed the second CHR pattern table")
    return data
