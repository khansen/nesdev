"""Place complete, unchanged streams and relocate the standalone music data."""

from __future__ import annotations

import hashlib
import random
import struct

from standalone import HEADER, WORD

PAGE = 8192
SWITCHABLE = 62
PRG_SIZE = 64 * PAGE
R6 = 0xC000
R7 = 0xA000
CATALOG = 0xE000
# R6, header 1, header 2, end orders, title, first-pass ticks, visualizer
ENTRY = struct.Struct("<BHHBBHHB")


def aligned(size):
    return (size + 63) & ~63


def resident_size(song):
    return 4 * len(song.samples) + sum(
        len(p.resident) + len(p.patterns) + HEADER.size for p in song.parts)


def group_songs(songs):
    """Prefer a page with the same kit, then the smallest remaining gap."""
    sizes = {s.slug: resident_size(s) for s in songs}
    kits = {s.slug: {r.payload for r in s.samples} for s in songs}
    padded = {b: aligned(len(b)) for kit in kits.values() for b in kit}

    def cost(kit):
        return sum(padded[b] for b in kit)

    sizes_alone = {k: sizes[k] + cost(kit) for k, kit in kits.items()}
    for slug, size in sizes_alone.items():
        if size > PAGE:
            raise ValueError(f"{slug}: needs {size} bytes in one R6 bank, limit {PAGE}")

    # Start with descending size, then vary the order reproducibly. Retain
    # alternative groupings in case the cheapest one fragments pattern space.
    rng = random.Random(0)
    choices = {}
    for trial in range(501 if len(songs) > 1 else 1):
        weights = {s.slug: sizes_alone[s.slug] * (rng.uniform(1, 1.27) if trial else 1)
                   for s in songs}
        groups, seen, used = [], [], []
        for song in sorted(songs, key=lambda s: -weights[s.slug]):
            k = song.slug
            candidates = []
            for bank, kit in enumerate(seen):
                if used[bank] + sizes[k] > PAGE:
                    continue
                extra = cost(kits[k] - kit)
                gap = PAGE - used[bank] - sizes[k] - extra
                if gap >= 0:
                    candidates.append((extra, gap, bank))
            if not candidates:
                groups.append([song])
                seen.append(kits[k].copy())
                used.append(sizes_alone[k])
            else:
                _, gap, bank = min(candidates)
                groups[bank].append(song)
                seen[bank].update(kits[k])
                used[bank] = PAGE - gap
        choices.setdefault(tuple(used), groups)
    for sizes, groups in sorted(choices.items(), key=lambda item: sum(item[0])):
        yield groups, list(sizes)


def placement(songs):
    # Catalog order must have no influence on either placement or sharing.
    songs = sorted(songs, key=lambda s: s.slug)
    patterns = dict.fromkeys(stream for s in songs for p in s.parts for stream in p.patterns)
    for stream in patterns:
        if not 0 < len(stream) <= PAGE:
            raise ValueError(f"pattern of {len(stream)} bytes cannot fit one {PAGE}-byte R7 bank")
    pattern_size = sum(map(len, patterns))
    for groups, used in group_songs(songs):
        needed = sum(used) + pattern_size
        if needed > SWITCHABLE * PAGE:
            raise ValueError(f"catalog overflow: best R6 placement uses {sum(used)} bytes "
                             f"plus {pattern_size} pattern bytes, limit {SWITCHABLE * PAGE}")
        if len(groups) > SWITCHABLE:
            continue
        for order in (patterns, sorted(patterns, key=len, reverse=True)):
            ends = used + [0] * (SWITCHABLE - len(used))
            locations = {}
            for stream in order:
                bank = next((i for i, pos in enumerate(ends) if pos + len(stream) <= PAGE), None)
                if bank is None:
                    break
                locations[stream] = (bank, ends[bank])
                ends[bank] += len(stream)
            else:
                return groups, locations
    raise ValueError(f"cannot fit complete streams into {SWITCHABLE} banks of {PAGE} bytes")


def relocate(part, base, table, count, locations):
    """Compact the object in R6, replacing only its linked address words."""
    data = bytearray(part.resident)
    banks = bytearray(len(part.patterns))
    for pos, target in part.fixups.items():
        if part.table <= pos < part.body:
            index = (pos - part.table) // 2
            bank, offset = locations[part.patterns[index]]
            banks[index] = bank
            address = R7 + offset
        else:
            address = base + part.compact(target)
        WORD.pack_into(data, part.compact(pos), address)
    body = base + part.compact(part.body)
    header = HEADER.pack(body, table, base + len(data), part.flags, count)
    return data + banks + header


def pack(songs):
    if not 1 <= len(songs) <= 255:
        raise ValueError("catalog must have 1 to 255 selections")
    groups, locations = placement(songs)
    image = bytearray(PRG_SIZE)
    entries = {}
    for bank, group in enumerate(groups):
        page = bytearray()
        addresses = {}
        streams = {r.payload for s in group for r in s.samples}
        for payload in sorted(streams, key=lambda b: (hashlib.sha256(b).digest(), b)):
            addresses[payload] = len(page) // 64
            page.extend(payload.ljust(aligned(len(payload)), b"\0"))
        for song in group:
            table = R6 + len(page) if song.samples else 0
            for record in song.samples:
                rate, dac, _, length = record.regs
                page.extend((rate, dac, addresses[record.payload], length))
            pointers = [0, 0]
            for i, part in enumerate(song.parts):
                page.extend(relocate(part, R6 + len(page), table, len(song.samples), locations))
                pointers[i] = R6 + len(page) - HEADER.size
            entries[song.slug] = (bank, *pointers, *song.end_orders)
        if len(page) > PAGE:
            raise ValueError(f"R6 bank {bank} overflows by {len(page) - PAGE} bytes")
        image[bank * PAGE:bank * PAGE + len(page)] = page

    for stream, (bank, offset) in locations.items():
        start = bank * PAGE + offset
        image[start:start + len(stream)] = stream

    catalog = bytearray(1 + ENTRY.size * len(songs))
    catalog[0] = len(songs)
    for i, song in enumerate(songs):
        title = song.title.encode("ascii") + b"\0"
        if len(catalog) + len(title) > PAGE - 6:
            raise ValueError(f"{song.slug}: catalog exceeds fixed bank before vectors")
        ENTRY.pack_into(catalog, 1 + ENTRY.size * i, *entries[song.slug],
                        CATALOG + len(catalog), song.ticks, song.visualizer)
        catalog.extend(title)
    image[63 * PAGE:63 * PAGE + len(catalog)] = catalog
    return bytes(image)
