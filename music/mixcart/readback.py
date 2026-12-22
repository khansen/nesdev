"""Walk the emitted catalog like a cartridge, without a placement or allocation map."""

from __future__ import annotations

import hashlib

from packing import CATALOG, ENGINE_PREFIX, ENTRY, MENU_LIMIT, PAGE, PRG_SIZE, R6, R7, SWITCHABLE
from standalone import HEADER, WORD


class Reader:
    def __init__(self, image):
        if len(image) != PRG_SIZE:
            raise ValueError(f"expected {PRG_SIZE} PRG bytes, got {len(image)}")
        self.image = image
        self.ranges = [{} for _ in range(64)]
        self.shared = {}

    def read(self, bank, window, address, size, kind, owner):
        offset = address - window
        if not 0 <= offset < offset + size <= PAGE:
            raise ValueError(f"{owner}: {kind} at ${address:04X} crosses window")
        start = bank * PAGE + offset
        data = self.image[start:start + size]
        page = self.ranges[bank]
        if kind in ("pattern", "sample"):
            # DMC sharing is local to a stable R6 bank. Patterns are global.
            key = (kind, bank if kind == "sample" else None, data)
            if self.shared.setdefault(key, start) != start:
                raise ValueError(f"{owner}: duplicate {kind} payload")
            existing = page.get(offset)
            if existing and existing["kind"] == kind:
                # The DMC may stop at different lengths from a common start.
                # check_kit verifies each programmed range independently.
                if kind == "sample" or existing["size"] == size:
                    existing["size"] = max(existing["size"], size)
                    existing["owners"].append(owner)
                    return data
        if offset in page:
            raise ValueError(f"{owner}: overlapping {kind} in bank {bank}")
        page[offset] = dict(offset=offset, size=size, kind=kind, owners=[owner])
        return data

    def check_kit(self, song, bank, ptr):
        hashes = []
        if not song.samples:
            if ptr:
                raise ValueError(f"{song.slug}: unexpected sample table")
            return hashes
        table = self.read(bank, R6, ptr, 4 * len(song.samples), "dmc_table", song.slug)
        for i, source in enumerate(song.samples):
            owner = f"{song.slug}/sample{i}"
            regs = table[4*i:4*i+4]
            if regs[:2] != source.regs[:2] or regs[3] != source.regs[3]:
                raise ValueError(f"{owner}: changed rate, DAC or length")
            start = R6 + 64 * regs[2]
            size = 16 * regs[3] + 1
            data = self.read(bank, R6, start, size, "sample", owner)
            # Hash the whole hardware interval, including the byte that may
            # never be fetched when an earlier note interrupts the reader.
            digest = hashlib.sha256(data).digest()
            if digest != hashlib.sha256(source.payload).digest() or data != source.payload:
                raise ValueError(f"{owner}: changed DMC bytes")
            hashes.append(digest)
        return hashes

    def check_part(self, part, owner, bank, ptr, count):
        header = self.read(bank, R6, ptr, HEADER.size, "header", owner)
        body, kit, banks, flags, n = HEADER.unpack(header)
        if (flags, n) != (part.flags, count):
            raise ValueError(f"{owner}: incorrect timing or sample count")
        number = len(part.patterns)
        pages = self.read(bank, R6, banks, number, "pattern_banks", owner)
        # The standalone song body follows its address table. Its resident
        # prefix starts as many bytes before that table as before pattern 0.
        table = body - 2 * number
        base = table - part.first
        size = part.first + len(part.original) - part.table
        data = self.read(bank, R6, base, size, "resident", owner)
        streams = bytearray()
        for i, page in enumerate(pages):
            address = WORD.unpack_from(data, part.first + i * 2)[0]
            if page >= SWITCHABLE:
                end = address - R7 + len(part.patterns[i])
                if page > 63 or end > (ENGINE_PREFIX if page == 62 else MENU_LIMIT):
                    raise ValueError(f"{owner}: pattern {i} outside fixed-bank data")
            stream = self.read(page, R7, address, len(part.patterns[i]), "pattern", f"{owner}/{i}")
            if stream != part.patterns[i]:
                raise ValueError(f"{owner}: pattern {i} has changed")
            streams.extend(stream)

        # Reinsert the streams and undo every linked word, including pointers
        # to instruments that follow the orders in the standalone object.
        restored = bytearray(data[:part.first]) + streams + data[part.first:]
        for pos, target in part.fixups.items():
            if not part.table <= pos < part.body:
                address = WORD.unpack_from(restored, pos)[0]
                relative = address - base
                if not 0 <= relative < size:
                    raise ValueError(f"{owner}: pointer outside resident data at {pos}")
                original = relative if address < table else relative + len(streams)
                if original != target:
                    raise ValueError(f"{owner}: wrong pointer at {pos}")
            WORD.pack_into(restored, pos, part.origin + target)
        if restored != part.original:
            raise ValueError(f"{owner}: reconstructed object differs")
        return kit

    def check_catalog(self, songs):
        count = self.read(63, CATALOG, CATALOG, 1, "count", "catalog")[0]
        if count != len(songs):
            raise ValueError("catalog count mismatch")
        selections = []
        for index, song in enumerate(songs):
            addr = CATALOG + 1 + index * ENTRY.size
            record = self.read(63, CATALOG, addr, ENTRY.size, "entry", song.slug)
            bank, first, second, end1, end2, name, ticks, vis = ENTRY.unpack(record)
            if bank >= SWITCHABLE or bool(second) != (len(song.parts) == 2):
                raise ValueError(f"{song.slug}: invalid R6 bank or second header")
            if (end1, end2) != song.end_orders or (ticks, vis) != (song.ticks, song.visualizer):
                raise ValueError(f"{song.slug}: incorrect catalog metadata")
            title = song.title.encode("ascii") + b"\0"
            if self.read(63, CATALOG, name, len(title), "title", song.slug) != title:
                raise ValueError(f"{song.slug}: incorrect title")
            pointers = [first, second][:len(song.parts)]
            kits = {self.check_part(p, f"{song.slug}/part{i}", bank, ptr, len(song.samples))
                    for i, (p, ptr) in enumerate(zip(song.parts, pointers), 1)}
            if len(kits) != 1:
                raise ValueError(f"{song.slug}: parts disagree about DMC table")
            kit = kits.pop()
            self.check_kit(song, bank, kit)
            selections.append(dict(index=index, slug=song.slug, title=song.title, bank=bank,
                                   headers=pointers, end_orders=song.end_orders, ticks=ticks,
                                   visualizer=vis, dmc_table=kit, dmc_records=len(song.samples),
                                   nsf_sha256=song.nsf_sha256, credits=list(song.credits)))
        return selections

    def bank_report(self, bank):
        items = []
        pos = 0
        page = self.image[bank * PAGE:(bank + 1) * PAGE]
        for offset, entry in sorted(self.ranges[bank].items()):
            if offset != pos:
                raise ValueError(f"bank {bank} has an overlap or gap at offset {offset}")
            items.append(entry)
            pos += entry["size"]
            if entry["kind"] == "sample" and pos % 64:
                pad = 64 - pos % 64
                if any(page[pos:pos + pad]):
                    raise ValueError(f"bank {bank} contains nonzero sample padding")
                items.append(dict(offset=pos, size=pad, kind="padding"))
                pos += pad
        if bank == 63 and pos > PAGE - 6:
            raise ValueError("catalog overlaps vectors")
        if any(page[pos:]):
            raise ValueError(f"bank {bank} contains unowned bytes")
        return dict(bank=bank, used=pos, free=PAGE - pos, ranges=items)


def verify(image, songs):
    reader = Reader(image)
    entries = reader.check_catalog(songs)
    banks = [reader.bank_report(i) for i in range(64)]
    ranges = [r for page in banks[:SWITCHABLE] for r in page["ranges"]]
    parts = [p for song in songs for p in song.parts]
    patterns = [r for r in ranges if r["kind"] == "pattern"]
    fixed = [r for page in banks[SWITCHABLE:] for r in page["ranges"] if r["kind"] == "pattern"]
    patterns.extend(fixed)
    samples = [r for r in ranges if r["kind"] == "sample"]
    totals = dict(selections=len(songs), parts=len(parts), ticks=sum(s.ticks for s in songs),
                  song_bytes=sum(len(p.original) for p in parts),
                  fixups=sum(len(p.fixups) for p in parts),
                  patterns=sum(len(p.patterns) for p in parts), unique_patterns=len(patterns),
                  pattern_bytes=sum(r["size"] for r in patterns),
                  dmc_records=sum(len(s.samples) for s in songs),
                  unique_samples=len({r.payload for s in songs for r in s.samples}),
                  sample_copies=len(samples), sample_bytes=sum(r["size"] for r in samples),
                  padding=sum(r["size"] for r in ranges if r["kind"] == "padding"),
                  resident_bytes=sum(r["size"] for r in ranges if r["kind"] != "pattern"),
                  free=sum(b["free"] for b in banks[:SWITCHABLE]))
    if fixed:
        totals["fixed_pattern_bytes"] = sum(r["size"] for r in fixed)
    return dict(sha256=hashlib.sha256(image).hexdigest(), totals=totals, selections=entries, banks=banks)
