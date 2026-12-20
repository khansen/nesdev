#!/usr/bin/env python3
"""Parse XORcyst 2.1.0 XOROBJ2 object files and link.s scripts to resolve
exact RAM and ROM symbol addresses, object spans, pad gaps, vectors, and
DMC sample tables directly from linked build outputs."""

from __future__ import annotations

import hashlib
import os
import re
import struct
from typing import Dict, List, Optional, Tuple

# Standard NMOS 6502 instruction byte lengths.
OP_LEN: Dict[int, int] = {}
for _op in (
    0x00, 0x08, 0x0A, 0x18, 0x28, 0x2A, 0x38, 0x40, 0x48, 0x4A, 0x58, 0x60,
    0x68, 0x6A, 0x78, 0x88, 0x8A, 0x98, 0x9A, 0xA8, 0xAA, 0xB8, 0xBA, 0xC8,
    0xCA, 0xD8, 0xE8, 0xEA, 0xF8,
):
    OP_LEN[_op] = 1
for _op in (
    0x01, 0x05, 0x06, 0x09, 0x10, 0x11, 0x15, 0x16, 0x21, 0x24, 0x25, 0x26,
    0x29, 0x30, 0x31, 0x35, 0x36, 0x41, 0x45, 0x46, 0x49, 0x50, 0x51, 0x55,
    0x56, 0x61, 0x65, 0x66, 0x69, 0x70, 0x71, 0x75, 0x76, 0x81, 0x84, 0x85,
    0x86, 0x90, 0x91, 0x94, 0x95, 0x96, 0xA0, 0xA1, 0xA2, 0xA4, 0xA5, 0xA6,
    0xA9, 0xB0, 0xB1, 0xB4, 0xB5, 0xB6, 0xC0, 0xC1, 0xC4, 0xC5, 0xC6, 0xC9,
    0xD0, 0xD1, 0xD5, 0xD6, 0xE0, 0xE1, 0xE4, 0xE5, 0xE6, 0xE9, 0xF0, 0xF1,
    0xF5, 0xF6,
):
    OP_LEN[_op] = 2
for _op in (
    0x0D, 0x0E, 0x19, 0x1D, 0x1E, 0x20, 0x2C, 0x2D, 0x2E, 0x39, 0x3D, 0x3E,
    0x4C, 0x4D, 0x4E, 0x59, 0x5D, 0x5E, 0x6C, 0x6D, 0x6E, 0x79, 0x7D, 0x7E,
    0x8C, 0x8D, 0x8E, 0x99, 0x9D, 0xAC, 0xAD, 0xAE, 0xB9, 0xBC, 0xBD, 0xBE,
    0xCC, 0xCD, 0xCE, 0xD9, 0xDD, 0xDE, 0xEC, 0xED, 0xEE, 0xF9, 0xFD, 0xFE,
):
    OP_LEN[_op] = 3

TABLE_WIDTHS = (2, 3, 5, 6, 6, 9, 5, 6, 7, 5)


def decode_xorobj2(path: str) -> dict:
    with open(path, "rb") as f:
        data = f.read()
    if len(data) < 92 or data[:8] != b"XOROBJ2\n":
        raise ValueError(f"Not a valid XOROBJ2 file: {path}")
    total = struct.unpack_from("<I", data, 8)[0]
    if total != len(data):
        raise ValueError(f"XOROBJ2 length mismatch in {path}: {total} != {len(data)}")
    tables = []
    for t in range(10):
        off, cnt = struct.unpack_from("<II", data, 12 + t * 8)
        w = TABLE_WIDTHS[t]
        if t == 0:
            blobs = []
            for i in range(cnt):
                boff, bsz = struct.unpack_from("<II", data, off + i * 8)
                blobs.append(data[boff : boff + bsz])
            tables.append(blobs)
        else:
            recs = [
                struct.unpack_from(f"<{w}I", data, off + i * w * 4)
                for i in range(cnt)
            ]
            tables.append(recs)
    return {
        "blobs": tables[0],
        "files": tables[1],
        "locations": tables[2],
        "definitions": tables[3],
        "expressions": tables[4],
        "extents": tables[5],
        "anchors": tables[6],
        "fixups": tables[7],
        "fragments": tables[8],
        "ram": tables[9],
    }


def _eval_extent(obj: dict, eid: int) -> int:
    r = obj["extents"][eid]
    k = r[0]
    if k == 1:
        return r[1]
    if k == 3:
        return _eval_extent(obj, r[1]) + _eval_extent(obj, r[2])
    if k == 4:
        return _eval_extent(obj, r[1]) * _eval_extent(obj, r[2])
    raise ValueError(f"Unsupported XOROBJ2 extent kind {k}: {r}")


def _ram_sort(a: List[dict], lo: int, hi: int) -> None:
    """Match XORcyst ir/layout.c ram_sort exact permutation."""
    while hi > lo + 1:
        i = lo
        pivot = a[hi - 1]
        for j in range(lo, hi - 1):
            if a[j]["key"] >= pivot["key"]:
                a[i], a[j] = a[j], a[i]
                i += 1
        a[hi - 1] = a[i]
        a[i] = pivot
        if i - lo < hi - i - 1:
            _ram_sort(a, lo, i)
            lo = i + 1
        else:
            _ram_sort(a, i + 1, hi)
            hi = i


def parse_link_script(path: str) -> List[Tuple[str, Dict[str, str]]]:
    cmds: List[Tuple[str, Dict[str, str]]] = []
    with open(path, "r", encoding="utf-8") as f:
        for raw in f:
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            m = re.match(r"(\w+)\{([^}]*)\}", line)
            if not m:
                raise ValueError(f"Unrecognized link.s directive in {path}: {line}")
            kv: Dict[str, str] = {}
            for part in m.group(2).split(","):
                part = part.strip()
                if not part:
                    continue
                k, v = part.split("=", 1)
                kv[k.strip()] = v.strip()
            cmds.append((m.group(1), kv))
    return cmds


def _parse_num(s: str) -> int:
    return int(s[1:], 16) if s.startswith("$") else int(s, 0)


def get_linked_rom_name(project_dir: str) -> str:
    cmds = parse_link_script(os.path.join(project_dir, "link.s"))
    for kind, kv in cmds:
        if kind == "output":
            return kv["file"]
    raise ValueError(f"No output{{file=...}} directive in {project_dir}/link.s")


# Host-side interpretation of song-header.h, checked against the actual linked
# table and each referenced object. The DMC count is never a project setting.
SONG_HEADER = struct.Struct("<HHHBB")


def check_song_headers(info: dict, project_dir: str) -> List[dict]:
    """Check the standalone table and headers in a linked ROM or staged NSF PRG."""
    syms = info["syms"]
    spans = info["obj_spans"]
    bodies = [syms["song_song"]]
    if "song2.o" in spans:
        bodies.append(syms["song2_song"])
    if info["sym_sizes"]["active_song"] != SONG_HEADER.size or syms["active_song"] + SONG_HEADER.size > 256:
        raise ValueError("active_song must fit in zero page and match the serialized header")

    table, end = spans["songtable.o"]
    first = table + 2 * (1 + len(bodies))
    if syms["song_table"] != table or end != first + len(bodies) * SONG_HEADER.size:
        raise ValueError("incorrect song table span or part count")
    with open(info["rom_path"], "rb") as f:
        f.seek(info["obj_file_offsets"]["songtable.o"][0])
        data = f.read(end - table)
    if len(data) != end - table or data[:2] != b"\0\0":
        raise ValueError("truncated song table or missing null slot")

    dmc = count = 0
    if "dmcdata.o" in spans:
        lo, hi = spans["dmcdata.o"]
        dmc = syms["dmc_sample_table"]
        limit = syms["dmc_sample_table_end"]
        count, remainder = divmod(limit - dmc, 4)
        if not lo <= dmc < limit <= hi or not 1 <= count <= 64 or remainder:
            raise ValueError("invalid linked DMC table span")
    elif "dmc_sample_table" in syms:
        raise ValueError("unexpected placeholder DMC table")

    # Compare the emitted flags with the player build, independently of the
    # assembler defines used to build songtable.o.
    with open(os.path.join(project_dir, ".sequencer.o.flags"), encoding="utf-8") as f:
        flags = {arg.split("=", 1)[0] for arg in f.read().split()}
    if ("-DNO_DMC" in flags) != ("dmc.o" not in spans) or (count and "dmc.o" not in spans):
        raise ValueError("DMC driver, sample data and NO_DMC disagree")
    timing = int("-DNO_SPEED_ADJUSTMENT" not in flags) | (2 if "-DSOUND_TICK_BIAS" in flags else 0)
    if "track_index" in syms or "tick_bias_pos" in syms:
        if (info["stride"], info["mixer_size"]) != (13, 121):
            raise ValueError("runtime timing requires 13-byte track, tonal and envelope states")
        if info["sym_sizes"].get("track_index") != 1 or info["sym_sizes"].get("tick_bias_pos") != 5:
            raise ValueError("expected one track index and five independent groove positions")
    headers = []
    for i, body in enumerate(bodies):
        ptr = struct.unpack_from("<H", data, 2 * (i + 1))[0]
        if ptr != first + i * SONG_HEADER.size:
            raise ValueError(f"wrong header pointer for part {i + 1}: ${ptr:04X}")
        fields = SONG_HEADER.unpack_from(data, ptr - table)
        expected = (body, dmc, 0, timing, count)
        if fields != expected:
            raise ValueError(f"part {i + 1} header {fields} != {expected}")
        headers.append(dict(address=ptr, body=body, dmc=dmc, pattern_banks=0, flags=timing, dmc_count=count))
    return headers


def resolve_project(project_dir: str, link_script: str = "link.s") -> dict:
    """Resolve all symbols, RAM allocations, ROM spans, pad gaps, vectors,
    and helper probe locations for a built NES project."""
    link_path = os.path.join(project_dir, link_script)
    cmds = parse_link_script(link_path)

    ram_blocks: List[List[int]] = []
    initial_ram_blocks: List[Tuple[int, int]] = []
    rom_name: Optional[str] = None
    for kind, kv in cmds:
        if kind == "ram":
            s, e = _parse_num(kv["start"]), _parse_num(kv["end"])
            ram_blocks.append([s, e])
            initial_ram_blocks.append((s, e))
        elif kind == "output":
            rom_name = kv["file"]
    if not rom_name:
        raise ValueError(f"No output directive in {link_path}")

    rom_path = os.path.join(project_dir, rom_name)
    with open(rom_path, "rb") as f:
        rom = f.read()

    objs: Dict[str, dict] = {}
    ram_entries: List[dict] = []
    for kind, kv in cmds:
        if kind == "link":
            fn = kv["file"]
            obj = decode_xorobj2(os.path.join(project_dir, fn))
            objs[fn] = obj
            for ri, r in enumerate(obj["ram"]):
                sz = _eval_extent(obj, r[0])
                align, zp = r[1], r[2]
                key = (zp << 31) | ((align if align else 1) << 24) | (0x10000 - sz)
                ram_entries.append({
                    "file": fn,
                    "ram_idx": ri,
                    "size": sz,
                    "align": align,
                    "zp": zp,
                    "key": key,
                })

    _ram_sort(ram_entries, 0, len(ram_entries))
    ram_addrs: Dict[Tuple[str, int], int] = {}
    ram_sizes: Dict[Tuple[str, int], int] = {}
    for ent in ram_entries:
        placed = False
        j = 0
        while j < len(ram_blocks):
            start, end = ram_blocks[j]
            mask = (1 << ent["align"]) - 1 if ent["align"] else 0
            aligned = (start + mask) & ~mask
            if (ent["zp"] and start >= 256) or ent["size"] > end - start:
                j += 1
                continue
            if aligned != start:
                if aligned < end:
                    ram_blocks.insert(j + 1, [aligned, end])
                    ram_blocks[j][1] = aligned
                j += 1
                continue
            ram_blocks[j][0] = aligned + ent["size"]
            if ram_blocks[j][0] == end:
                ram_blocks.pop(j)
            ram_addrs[(ent["file"], ent["ram_idx"])] = aligned
            ram_sizes[(ent["file"], ent["ram_idx"])] = ent["size"]
            placed = True
            break
        if not placed:
            raise RuntimeError(f"RAM placement failed for {ent}")

    out_off = 0
    bank_start_off: Optional[int] = None
    bank_size: Optional[int] = None
    prg_banks: List[dict] = []
    pc: Optional[int] = None
    syms: Dict[str, int] = {}
    sym_sizes: Dict[str, int] = {}
    obj_syms: Dict[Tuple[str, str], int] = {}
    pads: List[dict] = []
    obj_spans: Dict[str, Tuple[int, int]] = {}
    obj_file_offsets: Dict[str, Tuple[int, int]] = {}

    for kind, kv in cmds:
        if kind == "copy":
            sz = os.path.getsize(os.path.join(project_dir, kv["file"]))
            out_off += sz
            if pc is not None:
                pc += sz
        elif kind == "bank":
            if bank_start_off is not None and bank_size is not None:
                out_off = bank_start_off + bank_size
            bank_start_off = out_off
            bank_size = _parse_num(kv["size"])
            origin = _parse_num(kv["origin"]) if "origin" in kv else None
            if origin is not None:
                prg_banks.append({
                    "file_offset": bank_start_off,
                    "size": bank_size,
                    "origin": origin,
                })
            pc = origin if origin is not None else 0
        elif kind == "pad":
            assert pc is not None
            target = _parse_num(kv["origin"])
            gap = target - pc
            if gap < 0:
                raise RuntimeError(f"Negative pad gap ${pc:04X} -> ${target:04X}")
            pads.append({
                "from_pc": pc,
                "to_pc": target,
                "gap_bytes": gap,
                "file_offset": out_off,
            })
            out_off += gap
            pc = target
        elif kind == "link":
            assert pc is not None
            fn = kv["file"]
            obj = objs[fn]
            start_pc = pc
            start_off = out_off
            frag_pcs: List[int] = []
            for fi, f in enumerate(obj["fragments"]):
                frag_pcs.append(pc)
                fk = f[0]
                if fk == 1:
                    sz = len(obj["blobs"][f[1]])
                    if rom[out_off : out_off + sz] != obj["blobs"][f[1]]:
                        raise RuntimeError(f"RAW mismatch in {fn} frag {fi} at ${pc:04X}")
                    out_off += sz
                    pc += sz
                elif fk == 2:
                    for fx_i in range(f[1], f[1] + f[2]):
                        fx = obj["fixups"][fx_i]
                        w = fx[1]
                        if w == 0:
                            e = obj["expressions"][fx[0]]
                            sz = len(obj["blobs"][e[1]])
                        else:
                            sz = w
                        out_off += sz
                        pc += sz
                elif fk == 3:
                    op, can_narrow, narrow_op = f[1], f[2], f[3]
                    actual = rom[out_off]
                    if can_narrow and actual == narrow_op:
                        sz = OP_LEN[narrow_op]
                    elif actual == op:
                        sz = OP_LEN[op]
                    else:
                        raise RuntimeError(
                            f"Opcode mismatch in {fn} frag {fi} at ${pc:04X}: "
                            f"rom=${actual:02X} expected=${op:02X} narrow=${narrow_op:02X}"
                        )
                    out_off += sz
                    pc += sz
                elif fk == 4:
                    sz = _eval_extent(obj, f[1])
                    out_off += sz
                    pc += sz
                else:
                    raise ValueError(f"Unknown fragment kind {fk} in {fn}")
            obj_spans[fn] = (start_pc, pc)
            obj_file_offsets[fn] = (start_off, out_off)

            anchor_addrs: Dict[int, int] = {}
            anchor_ram_size: Dict[int, int] = {}
            for ai, a in enumerate(obj["anchors"]):
                ak = a[0]
                if ak == 1:
                    anchor_addrs[ai] = frag_pcs[a[1]]
                elif ak == 2:
                    anchor_addrs[ai] = pc
                elif ak == 3:
                    anchor_addrs[ai] = ram_addrs[(fn, a[1])]
                    anchor_ram_size[ai] = ram_sizes[(fn, a[1])]
                elif ak == 5:
                    anchor_addrs[ai] = frag_pcs[a[1]] + a[2]

            for d in obj["definitions"]:
                name = obj["blobs"][d[0]].decode("utf-8")
                dk, exported, val_id = d[1], d[2], d[3]
                addr: Optional[int] = None
                rsz: Optional[int] = None
                if dk == 2 and val_id in anchor_addrs:
                    addr = anchor_addrs[val_id]
                    rsz = anchor_ram_size.get(val_id)
                elif dk == 1:
                    ex = obj["expressions"][val_id]
                    if ex[0] == 4 and ex[1] in anchor_addrs:
                        addr = anchor_addrs[ex[1]]
                        rsz = anchor_ram_size.get(ex[1])
                if addr is not None:
                    obj_syms[(fn, name)] = addr
                    if exported:
                        syms[name] = addr
                        if rsz is not None:
                            sym_sizes[name] = rsz

    # Helper to read PRG bytes by CPU address (NROM-128 mirrors $C000-$FFFF, NROM-256 maps $8000-$FFFF).
    prg0 = prg_banks[0]
    prg_bytes = rom[prg0["file_offset"] : prg0["file_offset"] + prg0["size"]]
    prg_origin = prg0["origin"]

    def read_prg_byte(cpu_addr: int) -> int:
        return prg_bytes[cpu_addr - prg_origin]

    def read_prg_word(cpu_addr: int) -> int:
        lo = read_prg_byte(cpu_addr)
        hi = read_prg_byte(cpu_addr + 1)
        return lo | (hi << 8)

    def read_prg_slice(cpu_addr: int, length: int) -> bytes:
        off = cpu_addr - prg_origin
        return prg_bytes[off : off + length]

    # Locate exact RTS of mixer_reset and RTI of nmi by walking instructions.
    def find_first_opcode(start_addr: int, limit_addr: int, target_op: int) -> int:
        addr = start_addr
        while addr < limit_addr:
            op = read_prg_byte(addr)
            if op == target_op:
                return addr
            addr += OP_LEN[op]
        raise RuntimeError(f"Opcode ${target_op:02X} not found in ${start_addr:04X}..${limit_addr:04X}")

    mixer_reset_rts = None
    if "mixer_reset" in syms and "mixer.o" in obj_spans:
        mixer_reset_rts = find_first_opcode(syms["mixer_reset"], obj_spans["mixer.o"][1], 0x60)

    nmi_rti = None
    if "nmi" in syms and "nmi.o" in obj_spans:
        nmi_rti = find_first_opcode(syms["nmi"], obj_spans["nmi.o"][1], 0x40)

    # Locate key internal probe sites in tonal.o and effect.o by decoding instructions.
    # 1) effect.kind store in process_tonal_pattern_byte: STA mixer.tonals.effect.kind,x (opcode $9D or $95)
    # 2) new-note delay store in process_tonal_pattern_byte
    # 3) vibrato_tick call to set_period / period write
    tracks_size = sym_sizes.get("tracks", 65)
    stride = tracks_size // 5
    mixer_size = sym_sizes.get("mixer", 8 * stride + 17)

    # Vectors at $FFFA-$FFFF
    vectors = {
        "nmi": read_prg_word(0xFFFA),
        "reset": read_prg_word(0xFFFC),
        "irq": read_prg_word(0xFFFE),
    }

    # DMC sample span & hash (if dmcdata.o linked)
    dmc_info = None
    if "dmcdata.o" in obj_spans:
        d_start, d_end = obj_spans["dmcdata.o"]
        dmc_bytes = read_prg_slice(d_start, d_end - d_start)
        dmc_info = {
            "start_pc": d_start,
            "end_pc": d_end,
            "size": d_end - d_start,
            "dmc_sample_table": syms.get("dmc_sample_table"),
            "sha256": hashlib.sha256(dmc_bytes).hexdigest(),
        }

    # RAM usage summary
    total_ram_capacity = sum(e - s for s, e in initial_ram_blocks)
    total_ram_free = sum(e - s for s, e in ram_blocks)
    zp_used = sum(e["size"] for e in ram_entries if e["zp"])
    non_zp_used = sum(e["size"] for e in ram_entries if not e["zp"])

    # Only historical Live and Learn builds store a groove position inside
    # each track. New parts select groove with a flag, independently of stride.
    legacy_bias_field = stride == 14
    track_offsets = {
        "speed": 0,
        "tick": 1,
        "tick_bias_pos": 2 if legacy_bias_field else None,
        "order_pos": 3 if legacy_bias_field else 2,
        "row": 10 if legacy_bias_field else 9,
    }

    return {
        "rom_name": rom_name,
        "rom_path": rom_path,
        "rom_size": len(rom),
        "rom_sha256": hashlib.sha256(rom).hexdigest(),
        "prg_origin": prg_origin,
        "prg_size": prg0["size"],
        "syms": syms,
        "sym_sizes": sym_sizes,
        "obj_syms": obj_syms,
        "obj_spans": obj_spans,
        "obj_file_offsets": obj_file_offsets,
        "pads": pads,
        "vectors": vectors,
        "dmc": dmc_info,
        "stride": stride,
        "mixer_size": mixer_size,
        "track_offsets": track_offsets,
        "mixer_reset_rts": mixer_reset_rts,
        "nmi_rti": nmi_rti,
        "ram": {
            "zp_used": zp_used,
            "non_zp_used": non_zp_used,
            "total_used": zp_used + non_zp_used,
            "total_free": total_ram_free,
            "total_capacity": total_ram_capacity,
            "free_blocks": ram_blocks,
        },
    }


def resolve_nsf_dmc(project_dir: str, prg_bytes: bytes, prg_origin: int, dmc_origin: int) -> dict:
    """Verify dmcdata.o bytes inside a linked NSF PRG image starting at dmc_origin."""
    dmc_obj_path = os.path.join(project_dir, "dmcdata.o")
    obj = decode_xorobj2(dmc_obj_path)
    out_off = dmc_origin - prg_origin
    start_off = out_off
    pc = dmc_origin
    for fi, f in enumerate(obj["fragments"]):
        fk = f[0]
        if fk == 1:
            sz = len(obj["blobs"][f[1]])
            if prg_bytes[out_off : out_off + sz] != obj["blobs"][f[1]]:
                raise RuntimeError(f"NSF dmcdata.o RAW mismatch at frag {fi} (${pc:04X})")
            out_off += sz
            pc += sz
        elif fk == 2:
            for fx_i in range(f[1], f[1] + f[2]):
                fx = obj["fixups"][fx_i]
                w = fx[1]
                if w == 0:
                    e = obj["expressions"][fx[0]]
                    sz = len(obj["blobs"][e[1]])
                else:
                    sz = w
                out_off += sz
                pc += sz
        elif fk == 3:
            op, can_narrow, narrow_op = f[1], f[2], f[3]
            actual = prg_bytes[out_off]
            if can_narrow and actual == narrow_op:
                sz = OP_LEN[narrow_op]
            elif actual == op:
                sz = OP_LEN[op]
            else:
                raise RuntimeError(f"NSF dmcdata.o opcode mismatch at ${pc:04X}")
            out_off += sz
            pc += sz
        elif fk == 4:
            sz = _eval_extent(obj, f[1])
            out_off += sz
            pc += sz
        else:
            raise ValueError(f"Unknown fragment kind {fk} in dmcdata.o")
    dmc_slice = prg_bytes[start_off:out_off]
    return {
        "start_pc": dmc_origin,
        "end_pc": pc,
        "size": len(dmc_slice),
        "sha256": hashlib.sha256(dmc_slice).hexdigest(),
    }
