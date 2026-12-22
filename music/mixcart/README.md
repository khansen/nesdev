# Mixcart

Mixcart puts 62 songs on one NTSC NES cartridge. With the
[build tools](#build-an-edition) installed, run `make -C music/mixcart`
from the repository root and open `music/mixcart/build/Mixcart.nes` in
an emulator that supports MMC3 (mapper 4).

## Create a custom playlist

Album plays the songs in the order you supply. Use the directory names
from the [project registry](../../lib/nes/sound/tools/projects.json),
including hyphens. Include a song once to play
it, leave it out to skip it, and move it to change the order. Both parts
of a medley travel together. The build rejects an empty list, unknown
names and duplicates.

For a quick three-song ROM, run these commands from the repository root.

```sh
make -C music/mixcart SONGS='everybodys-changing dire-dire-docks bob-omb-battlefield'
make -C music/mixcart verify SONGS='everybodys-changing dire-dire-docks bob-omb-battlefield'
```

### Save a playlist for a YouTube recording

Keep your own list and settings outside the checkout. The following example
uses `~/Music/mixcart/youtube/`. Create the directory with
`mkdir -p ~/Music/mixcart/youtube` and save two plain text files there.

**`songs.txt`** holds one project name per line in playback order. Omit
track numbers, comments and the `music/` prefix.

```text
everybodys-changing
dire-dire-docks
bob-omb-battlefield
save-your-tears
eight-bit-or-not
```

**`overrides.mk`** holds settings for this recording. This example stamps
the title screen, adds no extra pause between songs and lets Dire, Dire
Docks play through its closing drum hits. Leave the file empty to use
all the defaults.

```make
EDITION_DATE := 2026-12-21
AUTO_GAP_FRAMES := 0
TICKS_dire-dire-docks := 14160
```

Run the following block from the repository root after each edit. The
duration report builds the ROM. Verification checks the same playlist
and settings before the script saves a copy for recording.

```sh
(
  set -e
  edition="$HOME/Music/mixcart/youtube"
  songs=$(tr '\n' ' ' < "$edition/songs.txt")
  make -C music/mixcart MIXCART_SETTINGS="$edition/overrides.mk" SONGS="$songs" duration-report
  make -C music/mixcart MIXCART_SETTINGS="$edition/overrides.mk" SONGS="$songs" verify
  cp music/mixcart/build/Mixcart.nes "$edition/Mixcart-YouTube.nes"
  make -s -C music/mixcart MIXCART_SETTINGS="$edition/overrides.mk" SONGS="$songs" credits > "$edition/Credits.txt"
)
```

Open `~/Music/mixcart/youtube/Mixcart-YouTube.nes`, start recording and
choose **Album**. Stop when the first song comes around again. Check
the song count and order in the duration report before recording. The
reported times exclude switches, pauses and menu time, so use the actual
recording for precise chapter timestamps.

Run `make -C music/mixcart` with no overrides to restore the full album
in `build/`. Your saved ROM and playlist stay in the recording directory.

## Controls

On the main menu, Select or Down moves to the next mode and wraps from
Singles to Album. Up moves in reverse. A or Start opens the selected mode.
A short pulse sounds only when the cursor or page changes.

| Mode | Behavior |
| --- | --- |
| Album | Plays in playlist order, displays the position and wraps at the end. |
| Shuffle | Plays each selected song once per bag. With two or more songs, the next bag starts with a different song. Previous wraps within the current bag. |
| Singles | Select a song from the list and loop it indefinitely. Both parts of a medley play together. |

Singles shows 12 songs per page. Left and Right wrap pages and retain the
row, clamping it to the final song on a short page. Up and Down wrap across
the whole list. B returns to the main menu.

| During playback | Action |
| --- | --- |
| A / B | Raise / lower master volume from 0 to F |
| Up / Down | Toggle pulse 1 / pulse 2 |
| Left / Right | Toggle triangle / noise |
| Select | Toggle DMC |
| Start | Open the pause menu |

Choose Resume, Restart, Prev Song, Next Song or Quit. B resumes immediately.
Quit returns to the highlighted Singles entry or the main menu. New selections
start with full volume and no mutes. Pausing freezes sequencer, mixer, duty
counters and remaining time. Resuming invalidates the saved pulse periods
and leaves interrupted samples stopped.

Master volume scales the tonal channels. The triangle behaves as a gate.
DMC plays at the authored level above zero. DMC mute or master zero immediately
stops the reader and suppresses new hits while preserving speed commands.
Already buffered bits can finish. Once both restrictions clear, playback
waits for the next authored hit.

## Artist credits

The play screen credits the original artists or composers. The pause menu
temporarily replaces their names. Resuming brings back the credits and
continues the song from the same position.

Edit the `credits` list in the [project registry](../../lib/nes/sound/tools/projects.json).
Keep each name together, including spaces. The renderer centers each artist
on a separate row for up to five artists. With six or more artists it groups
whole names into at most five rows of 28 columns. A name or group that
cannot fit fails the build.
Long collaborations can use a short `artist` byline for the standalone
[NSF](../../lib/nes/sound/README.md) while keeping every full name on screen.

Run `make -s -C music/mixcart credits` to print the credits in playlist order.
Use the same `SONGS` and `MIXCART_SETTINGS` as the recording. This target
checks the selected inputs and leaves existing builds untouched.

## Build an edition

Use GNU Make, Python 3.9 or newer, XORcyst 2.1.1 and the same `xm2nes` as the
[standalone projects](../../README.md). Run these commands from the repository root.

```sh
make -C music/mixcart
make -C music/mixcart size-report
make -C music/mixcart duration-report
make -C music/mixcart verify
make -C music/mixcart test
```

Edit [songs.mk](songs.mk) to choose the default album order. The default list
includes 62 projects sorted by slug. Custom editions can also include
[I Like It Mega Man Style](../i-like-it-mega-man-style/),
[My Baby Just Cares for Wii](../my-baby-just-cares-for-wii/) and
[Open Plains](../open-plains/).
Adding a standalone project to the [registry](../../lib/nes/sound/tools/projects.json)
makes it eligible without changing that list. Each slug selects one entire
arrangement, including both parts of a medley.

Use a [custom playlist](#create-a-custom-playlist) for a temporary edition.
No clean step is necessary. The PRG size stays fixed even for one song.

### Title screen date

The date under MIXCART identifies the edition. It defaults to `2026-12-21`
regardless of the build clock. Set `EDITION_DATE` in `songs.mk` or on the
command line to use another calendar date in `YYYY-MM-DD` format. Pass the
same date when verifying the build.

```sh
make -C music/mixcart EDITION_DATE=2027-01-15
make -C music/mixcart verify EDITION_DATE=2027-01-15
```

To stamp today's local date, pass `EDITION_DATE="$(date +%F)"`. The chosen
date is recorded in `build/catalog.json` and affects only the title screen.

### Automatic pauses

Album and Shuffle can insert a fixed pause after each automatic change,
including the change from the last song to the first. Set `AUTO_GAP_FRAMES`
in `songs.mk` or pass it to Make. The default is zero extra frames. A value
of 30 adds about half a second on an NTSC console. Use a decimal frame
count from 0 to 255 without leading zeros.

```sh
make -C music/mixcart AUTO_GAP_FRAMES=30
make -C music/mixcart verify AUTO_GAP_FRAMES=30
```

The next title appears while the song clock waits. The controller stays
active. Pausing freezes the wait and a manual song change cancels it.
Starting a mode, selecting a Single, manual skips, restarts, loops and
internal medley changes add no pause. The DMC reader still gets its
normal drain frame. Authored rests and fades remain part of the music.
Standalone ROMs have a separate [boot delay](../../lib/nes/sound/README.md#standalone-starts).

### Per-song settings

Optional settings use the exact project slug, including hyphens. Mixcart reads
`songs.mk` first, then the optional Make file named by `MIXCART_SETTINGS`.
Use an absolute path without spaces for that file. Command-line values take precedence.
For example, use `make -C music/mixcart SONGS=eh-eh 'TITLE_eh-eh=Eh, Eh'`.
Both the build and `make verify` reject unknown slugs such as `TITLE_eh_eh`.
Settings for registered songs outside the selection have no effect.

| Variable | Default | Values |
| --- | --- | --- |
| `TITLE_deadlock` | Standalone NSF title | Nonblank printable ASCII, at most 26 bytes |
| `TICKS_deadlock` | 9,668 ticks | 1–65,535 |
| `VISUALIZER_deadlock` | Generic display | 0–255 |

The pulse and triangle meters go dark when a note cut clears the period,
even if its envelope is still active. The noise meter uses its envelope
regardless of pitch. Visualizer IDs 1, 2 and 3 scale the triangle bar by
2×, 4× and 1.5× respectively, capped at 15 segments. They leave the
triangle audio gate and note lengths unchanged.

Without an override, Album and Shuffle advance 60 active ticks before the measured loop.
The packer sums the recorded part lengths for ROM projects and subtracts
the verification tail of 120 ticks for NSF-only projects before applying
the margin. A `TICKS_<slug>` override gives the exact number of active ticks
for the whole arrangement. It replaces the default, including its margin.
For example, `TICKS_deadlock=9728` plays Deadlock to the measured loop.

The [manifest](songs.mk) advances 37 songs earlier to shorten long quiet
endings. The target is 30 quiet ticks (about half a second) after the
fade. Two songs keep their original advance points despite longer audible
fades after rebalancing. Eh, Eh has 14 quiet ticks and Libertango has 26.
The other 25 songs use the default margin, including songs that are
still playing when the song changes. Singles and standalone loops
ignore these overrides. The full selection has 760,800 first-pass ticks
and 749,900 active ticks in Album or Shuffle. Menus, pauses and switches
do not consume playback ticks.

After editing a song, check its full pass and margin with `make duration-report`.
The cutoffs are absolute. If a fade or loop point moves, check the ending
again before updating `songs.mk` and the expected trim in `test_pack.py`.
For WAV measurements, set all five FCEUX channel gains to 256. At 255,
integer scaling can silence the quietest pulse and noise notes.

The Singles cursor and its adjacent space use two of the 28 safe columns. Eight display
names in `songs.mk` are shortened to fit. The cartridge displays capitals.
The menu labels the restored [Melting Pot of Songs](../melting-pot-of-songs/)
as Part I to distinguish it from Part II. Standalone titles stay unchanged.

## Outputs and verification

- `build/Mixcart.nes` contains a 16-byte iNES header, 512 KiB PRG
  and 8 KiB CHR ROM.
- `build/catalog.prg` holds 64 consecutive 8 KiB banks with zero-filled gaps.
- `build/catalog.json` records the image digest, edition date, selected slugs in
  menu order, artist credits, automatic gap, source NSF hashes, bank usage
  and every allocated range.
  Offsets are relative to the start of a bank. Owners such as
  `wishmaster/part2/3` identify part 2, pattern ID 3. A shared range lists
  every owner. The free space in each bank starts at its `used` offset.
- `make verify` rebuilds the selected inputs and reads the existing PRG through
  its catalog, checking the report independently. It reads the data back from the final
  cartridge too, and compares both fixed banks, the vectors and the CHR
  against a fresh link. It leaves all three outputs untouched.
- `make size-report` builds the requested edition and prints the used and
  free bytes in all 64 banks, both gaps in bank 62, CHR credit usage and the
  engine's RAM and zero-page allocations. The last two banks include
  linked code and graphics that are absent from the raw catalog.
- `make duration-report` builds the edition and lists full and automatic
  durations in ticks. A negative margin means a duration override extends
  into the next loop. The time estimates use NTSC playback at 60.0988 Hz.
- `make clean` removes these three outputs. For a clean rebuild, run
  `make clean` followed by `make`. The standalone bulk script skips this directory.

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
| Fixed bank 62 at `$8000` | Optional patterns, shared player, tables and screen templates |
| Fixed bank 63 at `$E000` | Catalog at offset 0, optional patterns, mapper, transport, display and vectors |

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

If the music exceeds 62 banks, R7 can map pages 62 and 63 at `$A000`
while their usual fixed windows stay in place. The packer can use up to
`$500` bytes at the start of page 62 and the space between the end of
the titles and offset `$1400` in page 63. The linker checks that the
engine still ends before the screens at `$9000` and the player ends
before the vectors at `$FFFA`. DMC samples stay in R6 on pages 0–61.

When those layouts are full, the packer also tries sharing sample starts
within each R6 bank. A shorter sample can share the address of a longer
one only if every byte through the shorter sample’s final byte matches.
Each record keeps its own rate, initial DAC value and length. The size
report counts each stored sample once, at its longest programmed length.

The 62-song build places 1,080 pattern bytes in bank 62. The edition
without Double Dragon II vs F1 uses both fixed banks and keeps its
original sample layout.
`fixed_pattern_bytes` in the report counts this portion of `pattern_bytes`
when used. The report's `free` total covers pages 0–61. Use `make size-report`
for the remaining space in the linked cartridge.

[Readback](readback.py) uses the emitted bank numbers and CPU addresses to
fetch complete DMC ranges and reconstruct every standalone song object.
It reverses the relocations and checks every byte, including the last
byte of each shorter fetch. Only identical streams and sample prefixes
at the same start may share storage. Unowned nonzero bytes fail verification. The same checks cover the two arrangements whose instruments
follow the order data.


## Reset and transport

[The linker script](link.s) assigns CPU addresses to the two fixed windows.
[The builder](cartridge.py) inserts the outer two pages and checks that code
and vectors fit. The reset routine in bank 63 disables IRQs and PRG RAM,
selects vertical mirroring and initializes all eight [MMC3 registers](https://www.nesdev.org/wiki/MMC3)
before calling the engine. NMI owns subsequent mapper writes. It uploads
queued meter strips or cursor updates during VBlank, polls controller 1
and services the transport. A full screen change disables rendering for
one frame. NMI restores nametable zero and scroll before showing the screen.
Polling requires two consecutive matching reads, with at most four attempts.

An external request stops the DMC reader and keeps R6 mapped for a full
frame. This leaves time for the [DMC output unit and buffered byte](https://www.nesdev.org/wiki/APU_DMC)
to drain even at 428 CPU cycles per bit. The following NMI resets the DAC,
clears the player pools and restarts the APU frame counter. It restores the
callback and mixer defaults, maps the newest request, invalidates the
cached R7 mapping and loads part 1. The first music update follows the
optional automatic pause.
Internal part changes keep R6, the mixer, mutes, volume and remaining time.

| RAM | Owner |
| --- | --- |
| `$0000–$00DF`, `$0300–$03FF` | Engine and shared helper allocations, cleared on external starts |
| `$00E0–$00FA` | Current record, transport, bank caches, input and display scratch |
| `$0100–$01FF` | Stack |
| `$0200–$02FF` | Reserved for sprites |
| `$0400–$0425` | Menus, transport, shuffle state, screen scratch and channel snapshot |
| `$0480–$04E2` | Up to 99 one-based song IDs in the shuffle bag |
| `$0500–$05BF` | Credit heading and five centered artist rows for the current selection |
| `$0600–$064F` | Five strips of 16 tiles for the meter renderer |

[Screen code](screen.inc) dispatches init, frame and teardown through fixed
bank pointers. ID 0 and unassigned IDs use the generic meters. Add a hook
triple to `hooks` and its byte offset to `hook_offsets` for a new ID.
Treat the four effective tonal levels, DMC activity and mute mask as
read-only. Write only to the 80-byte meter buffer.
Only the uploader selects PPU destinations (rows 8, 10, 12, 14 and 16).
Keep rows 19–27 clear for the credits and pause menu. Keep R6 stable during play.
Any future R7 borrower must restore the bank or invalidate the mapper cache.

[Tile generation](font.py) uses the Game Boy compilation font as a mask,
supplemented with punctuation and original NES artwork. It produces all
three screen templates, a pause panel and the CHR image without a Game Boy
checkout. The background uses the first pattern table. With no sprites, the
other 4 KiB at PPU `$1000` hold one big-endian pointer per selection followed
by runs of tile IDs. Each run starts with a panel offset and length. Offset
zero ends the record. The player reads them only on song changes with
rendering disabled and the DMC stopped. Pause and resume reuse the RAM
copy and the fixed pause template at `$9C00` without switching banks.

## Emulator verification

Run these commands in `music/mixcart`. Set `FCEUX` to your emulator
executable if necessary. Linux CI uses the repository wrapper under Xvfb.

```sh
make test-playback
make verify-diff WORKERS=4
make test-editions
```

The first command builds the requested edition and runs the pilot selections.
During playback the test checks every segment of the four tonal meters
against the mixer state and the selected triangle scale.
Use `python3 -B test_cartridge.py --limit 512 --negative-controls` for a short
check of an existing build.

`make verify-diff` rebuilds the selected edition and compares every selection
in Singles against its freshly linked standalone NSF. Each starts at full
volume and runs for its full standalone pass plus 120 ticks, regardless of
duration overrides. Both medleys must change parts and return to part 1.
A separate run starts Album from the menu and waits for each actual countdown
to expire, checking the first active tick after each change and the wrap
back to the first song.

`make test-editions` uses disposable builds. It covers single entries, the
seven NSF-only projects, all fourteen sample-free projects, 12 and 13 entries
(one row on the last page), reordering, shared samples and an omitted song
with broken inputs. Short countdown overrides exercise rapid changes with
0, 1, 30 and 255 extra frames between songs. The static `make test` suite
also compares clean and incremental builds and flips
the last byte of every distinct stored sample copy.

The controller tests boot both mapper modes, exercise the on-screen list,
two shuffle bags, pause with a pending duty change, both medleys and a
forced controller disagreement under looping fast DMC. They run in
one-song editions too. Candy Shop provides the active-sample tests for
DMC mute and master zero, separately and together.

The verifier aligns traces by music update and compares the active part,
groove positions and all five tracks after each tick. It excludes the
relocated pattern pointers.
The ordered APU writes must match after resolving `$4012` by bank and sample
index. A separate check compares the bytes and SHA-256 of every complete DMC
range, including unused samples and interrupted tails. Negative controls
change the R7 mapping before a CPU read, shift one tick of player state,
suppress a medley handoff and flip the last byte of a sample. The latter
two tests report skips for selections without a medley or a sample kit.

The per-song results include cycle offsets relative to `update_sound`.
Bank lookups, mapper writes, page crossings and DMA can move writes within
the frame. The reported deltas are cartridge minus NSF in CPU cycles.
Equal ordered writes do not imply identical PCM. The NMI timer runs from
the first handler instruction to the final RTI marker. The video timer
ends at `video_done`. The `$2007` count covers live VBlank uploads and
excludes full-screen draws with rendering disabled. The playback trace allows
at most 81 tile writes per frame for meters and volume. The controls test
also covers the separate 192-tile panel transfer on resume and 193 writes
including the cursor while paused. Both paths must stay below 2,200 cycles
for video. A missed or overlapping NMI or a stack depth of 64 bytes fails
the playback run.

The tests observe pattern fetches, mapper writes, controller edges and
medley transitions. FCEUX builds with read hooks also
trace individual DMC fetches. A DMA count of `-1` means the emulator lacks
that hook. Cartridge playback checks still validate every launch and payload.

When Candy Shop and Live and Learn are both tested, an additional run interrupts
an active sample, poisons player RAM and compares the new song against a cold
start. The test reads the DAC and buffer flags from FCEUX save states and
compares the first 240 ticks of player memory, register writes, triangle and
noise levels. These emulator checks do not establish hardware behavior.

## Release checks

The [CI workflow](../../.github/workflows/ci.yml) runs the static checks
on both systems and a short playback check on Ubuntu. A manual workflow
run also executes `verify-diff` and `test-editions` on Ubuntu. The standalone
registry and reference traces are independent of the chosen edition.

Before release, run `./build-all.sh`, `./build-all.sh nsf` and
`./build-all.sh clean-build` in `music/` on disposable baseline and candidate
exports. Check the logs for failed builds and ensure only the 65 standalone
directories were visited. Compare the 58 ROMs, 65 NSFs and 67 generated
includes before cleanup, and run the standalone playback checks against
the approved references.

Record a separate listening pass for starts, pause and resume, skips, DMC
levels, loop points, both medley transitions and automatic changes. On a
physical NTSC NES with an MMC3 cartridge or compatible flashcart, exercise
cold boot, reset, bank changes, all three modes and controller input during
fast DMC playback. Record the ROM hash, equipment and any untested cases.
