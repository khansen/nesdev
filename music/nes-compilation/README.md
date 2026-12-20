# NES music compilation

Run `make -C music/nes-compilation` from the repository root. Open
`music/nes-compilation/build/NesCompilation.nes` in an NTSC emulator that
supports MMC3 (mapper 4). The first selected arrangement starts automatically.

| Controller 1 | Action |
| --- | --- |
| Left / Right | Previous / next selection, wrapping at either end |
| A or Start | Restart from part 1, including on a one-song cartridge |

This [pilot player](https://github.com/khansen/nesdev/issues/22) loops each
selection until you change tracks. Both parts of a medley play as a unit.
It displays a track number and the title in capitals, wrapping onto a second
line when necessary. The pilot supports 99 selections and two rows of 28
characters. Album, shuffle, singles, pause and automatic advance are planned
for [the menu and playback controls](https://github.com/khansen/nesdev/issues/23).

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
| `TITLE_deadlock` | Standalone NSF title | Nonblank printable ASCII, at most 56 bytes |
| `TICKS_deadlock` | 9,728 ticks | 1–65,535 |
| `VISUALIZER_deadlock` | Generic display | 0–255 |

Ticks cover the complete first pass before any UI transition margin. For ROM
projects the packer sums the recorded part lengths. For NSF-only projects it
removes the 120 verification calls after the loop. The future UI will apply
the advance margin and validate font coverage and display widths.

## Outputs and verification

- `build/NesCompilation.nes` contains a 16-byte iNES header, 512 KiB PRG
  and 8 KiB CHR ROM.
- `build/catalog.prg` holds 64 consecutive 8 KiB banks with zero-filled gaps.
- `build/catalog.json` records the image digest, selected slugs in menu order,
  effective metadata, source NSF hashes, bank usage and every allocated range.
  Offsets are relative to the start of a bank. Owners such as
  `wishmaster/part2/3` identify part 2, pattern ID 3. A shared range lists
  every owner. The free space in each bank starts at its `used` offset.
- `make verify` rebuilds the selected inputs and reads the existing PRG through
  its catalog, checking the report independently. It reads the data back from the final
  cartridge too, and compares both fixed banks, the vectors and the CHR
  against a fresh link. It leaves all three outputs untouched.
- `make clean` removes these three outputs. The standalone bulk script skips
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
| Fixed bank 62 at `$8000` | Shared player and tables |
| Fixed bank 63 at `$E000` | Catalog at offset 0 followed by mapper, transport, display and vectors |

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


## Reset and transport

[The linker script](link.s) assigns CPU addresses to the two fixed windows.
[The builder](cartridge.py) inserts the outer two pages and checks that code
and vectors fit. The reset routine in bank 63 disables IRQs and PRG RAM,
selects vertical mirroring and initializes all eight [MMC3 registers](https://www.nesdev.org/wiki/MMC3)
before calling the engine. NMI owns subsequent mapper writes. It uploads
prepared text during VBlank, polls controller 1 and services the transport.
Polling requires two consecutive matching reads, with at most four attempts.

An external request stops the DMC reader and keeps R6 mapped for a full
frame. This leaves time for the [DMC output unit and buffered byte](https://www.nesdev.org/wiki/APU_DMC)
to drain even at 428 CPU cycles per bit. The following NMI resets the DAC,
clears the player pools and restarts the APU frame counter. It restores the
callback and mixer defaults, maps the newest request, invalidates the
cached R7 mapping and loads part 1. Playback begins on the next tick.
Internal part changes keep R6, the mixer, mutes, volume and remaining time.

| RAM | Owner |
| --- | --- |
| `$0000–$00DF`, `$0300–$03FF` | Engine and shared helper allocations, cleared on external starts |
| `$00E0–$00FA` | Current record, transport, bank caches, input and display scratch |
| `$0100–$01FF` | Stack |
| `$0200–$02FF` | Reserved for sprites |
| `$0400–$0446` | Buffered title and track counter |

## Emulator verification

Run these commands in `music/nes-compilation`. Set `FCEUX` to your emulator
executable if necessary. Linux CI uses the repository wrapper under Xvfb.

```sh
make test-playback
python3 -B test_cartridge.py --projects all --workers 4
```

The first command builds the requested edition and runs the pilot selections.
The second tests every selection in the existing build. For a quick check,
pass `--limit 512` to the Python command. Without a limit, each song runs for
its full standalone pass plus 120 ticks, regardless of duration overrides.

The tests compare ordered APU writes to separately built NSFs, resolving
relocated sample addresses by index and comparing the complete sample bytes.
They observe pattern fetches, mapper writes, controller edges, medley
transitions, NMI timing and stack use. FCEUX builds with read hooks also
trace individual DMC fetches. A DMA count of `-1` means the emulator lacks
that hook. Cartridge playback checks still validate every launch and payload.

When Candy Shop and Live and Learn are both tested, an additional run interrupts
an active sample, poisons player RAM and compares the new song against a cold
start. The test reads the DAC and buffer flags from FCEUX save states and
compares the first 240 ticks of player memory, register writes, triangle and
noise levels. These emulator checks do not establish hardware behavior.
