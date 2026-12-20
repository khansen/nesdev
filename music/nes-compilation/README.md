# MMC3 music catalog

This build prepares the song data for [the NES compilation](https://github.com/khansen/nesdev/issues/21).
It produces a 512 KiB PRG image and an allocation report. A playable cartridge
still needs [the player, mapper and vectors](https://github.com/khansen/nesdev/issues/22).

## Build an edition

Use GNU Make, Python 3.9 or newer, XORcyst 2.1.0 and the same `xm2nes` as the
[standalone projects](../../README.md). Run these commands from the repository root.

```sh
make -C music/nes-compilation
make -C music/nes-compilation verify
make -C music/nes-compilation test
```

Edit [songs.mk](songs.mk) to choose the default album order. The initial list
includes all 57 projects sorted by slug. Adding a standalone project to the
[registry](../../lib/nes/sound/tools/projects.json) makes it eligible without
changing that list. Each slug selects one entire arrangement, including both
parts of a medley. The four NSF-only projects are also eligible.

For a temporary edition, pass the same selection to the build and verifier.

```sh
make -C music/nes-compilation SONGS='wishmaster deadlock live-and-learn help'
make -C music/nes-compilation verify SONGS='wishmaster deadlock live-and-learn help'
```

This example includes five parts, 442 pattern references, 44 DMC records
and 50,596 first-pass ticks. To omit Deadlock, remove its slug and rerun the
build. No clean step is necessary. The PRG size stays fixed even for one song.

Optional settings use the exact project slug, including hyphens. Set them in
`songs.mk` or on the command line. Command-line values take precedence.
For example, use `make -C music/nes-compilation SONGS=eh-eh 'TITLE_eh-eh=Eh, Eh'`.
Both the build and `make verify` reject unknown slugs such as `TITLE_eh_eh`.
Settings for registered songs outside the selection have no effect.

| Variable | Default | Values |
| --- | --- | --- |
| `TITLE_deadlock` | Standalone NSF title | Nonblank printable ASCII |
| `TICKS_deadlock` | 9,728 ticks | 1–65,535 |
| `VISUALIZER_deadlock` | Generic display | 0–255 |

Ticks cover the complete first pass before any UI transition margin. For ROM
projects the packer sums the recorded part lengths. For NSF-only projects it
removes the 120 verification calls after the loop. The future UI will apply
the advance margin and validate font coverage and display widths.

## Outputs and verification

- `build/catalog.prg` holds 64 consecutive 8 KiB banks with zero-filled gaps.
- `build/catalog.json` records the image digest, selected slugs in menu order,
  effective metadata, source NSF hashes, bank usage and every allocated range.
  Offsets are relative to the start of a bank. Owners such as
  `wishmaster/part2/3` identify part 2, pattern ID 3. A shared range lists
  every owner. The free space in each bank starts at its `used` offset.
- `make verify` rebuilds the selected inputs and reads the existing PRG through
  its catalog, checking the report independently. It writes neither file.
- `make clean` removes these two outputs. The standalone bulk script skips
  this directory.

Each invocation evaluates the current ordered list and builds just those NSFs
in temporary directories. It regenerates and compares their song includes,
checks DMC boundaries, and obtains each song's addresses and fixups from its
linked NSF and XOROBJ2 objects. The NSF driver flags supply the end orders for
two-part songs. No XM parser or secondary encoding is involved.

A change to the order, membership, metadata or selected inputs takes effect
on the next build. Unchanged files retain their timestamps. The reader checks
the candidate before publication. Invalid inputs, overflow or verification
failure leave the previous build intact. A requested edition must fit in full.

## Cartridge layout

Banks 0–61 contain data. The same physical bank may serve both windows, with
separate ranges. The mapper keeps R6 stable for the whole arrangement and
changes R7 as the sequencer requests a different pattern.

| Window | Contents |
| --- | --- |
| R6 at `$C000–$DFFF` | 64-byte-aligned samples, DMC tables, resident song bytes, parallel pattern bank arrays and one [shared header](../../lib/nes/sound/README.md#part-headers) per part |
| R7 at `$A000–$BFFF` | Complete byte-identical pattern streams |
| Fixed bank 62 at `$8000` | Reserved for the player |
| Fixed bank 63 at `$E000` | Catalog at offset 0, with remaining space reserved for code and vectors |

The catalog begins with the one-byte selection count, followed by one 12-byte
record per selection and then NUL-terminated ASCII titles. For a zero-based
menu index `i`, read the record at `$E001 + 12*i`. Words are little-endian.

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 1 | R6 bank number |
| 1 | 2 | Part 1 header address |
| 3 | 2 | Part 2 header address, zero for a single part |
| 5 | 2 | Two end-order bytes, both zero for a single part |
| 7 | 2 | Title address in fixed bank 63 |
| 9 | 2 | Duration in active ticks |
| 11 | 1 | Visualizer ID |

Placement starts in slug order independently of menu order. A deterministic
search favors arrangements that share samples, then the tightest fit. Each
R6 bank stores equal sample bytes once. The packer changes only the sample
address register in each four-byte record. It places equal pattern bytes once
across the entire selection and retries with larger patterns first or other
R6 groupings if needed.

[Readback](readback.py) uses the emitted bank numbers and CPU addresses to
fetch complete DMC ranges and reconstruct every standalone song object.
It reverses the relocations, checks every byte, and rejects overlaps and
unowned data. The same checks cover the two arrangements whose instruments
follow the order data.
