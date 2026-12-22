# Shared NES Sound Engine (`lib/nes/sound`)

This directory hosts the shared XORcyst 6502 NES sound engine, its build
fragment (`../sound.mk`), and its repeatable verification harness (`tools/`)
for the 65 tracked NES music projects under `music/` (58 visual ROM+NSF demos
and 7 standalone NSF-only pieces, totaling 67 internal song entries).

## Standalone starts

By default, a visual demo waits 30 NTSC frames (about half a second) after its first
song load. Use `make ROM_START_DELAY=0` for immediate playback or set
`ROM_START_DELAY` before including `sound.mk` in the project Makefile.
Use a decimal frame count from 0 to 255 without leading zeros.
Moon Magic sets this to zero so its timed animation starts with the music.

The ROM's NMI handler keeps the display and controller running while it
defers the first music update. Reset starts the wait again. Loops,
second parts and resume keep playing without a new wait. NSF playback and
[the compilation](../../../music/mixcart/README.md) have their own
drivers and never inherit this setting.

Track lengths count active updates only. When removing an opening rest,
check for volume, tempo and effect commands, including on the sample
channel. Use `xm2nes --order-start` for a complete unused opening order.
For a partial pattern, check all its uses before shortening it in the XM.
Verify a second pass too. Super Castlevania IV and Fort Boyard need the
opening tempo on their first musical row to recover from a slower ending.

## Public Caller Interface (`<sound/sound.h>`)

- `sound_init`: one-time startup mixer initialization (master volume, tonal/envelope reset, `$4015 = $0F`)
- `set_play_note_callback`: register callback invoked on new non-portamento tonal notes (`A` = lo, `Y` = hi; `X` = channel byte offset)
- `start_song` starts a standalone part by 1-based ID in `A`
- `start_song_header` starts a mapped part from a header pointer (low byte in `A`, high byte in `Y`) and a 1-based part ID in `X`. Both calls preserve the mute mask, pause state, callback and mix.
- `update_sound`: advance sequencer (when unpaused) and render mixer once per NMI
- `mixer_get_muted_channels` / `mixer_set_muted_channels`: read/write channel mute bits 0–4 while preserving pause bit 5 and upper status bits
- `sound_get_current_song` / `sound_get_order_pos`: read active song ID and channel-0 order byte position without exposing `track_state` struct offsets
- `pause_music` / `unpause_music` / `is_music_paused` / `maybe_start_song`
- Optional read-only visual meter accessors (`<sound/meter.h>`, `meter.asm`):
  `sound_get_channel_volume`, `sound_get_channel_instrument`, and `sound_get_channel_period`.
  Link `meter.o` only into ROM projects that render channel meters (never into `SOUND_OBJS` or NSF builds).

## Build Contract & Compile-Time Selectors

Music projects include `../../lib/nes/sound.mk` (which includes `../../lib/nes/common.mk`
and `../../lib/nes/nsf.mk`) with `-I$(SHARED_NES_LIB)` first in `AFLAGS`, and
must not keep a local `src/sound/`, `sound/`, `src/common/`, or `common/`
directory. `common.mk` provides the shared NES utility sources and headers under
`lib/nes/common/`, while `sound.mk` tracks shared sound headers, common header
dependencies (`ptr.h`, `int16.h`, `fixedpoint.h`, `ldc.h`, `tablecall.h`), and
per-target assembler flag stamps (`.*.flags`, written only after each
compile/link succeeds so dry runs, queries, partial builds, and failed builds
remain accurate).

[Tear Rescue](../../../games/tear-rescue/) sets `NO_NSF = 1` to omit
`nsf.mk` and links its own cue table in place of `songtable.o`.

Each music project assembles the shared `songtable.asm` into its own `songtable.o`
for both ROM and NSF links. Remove any old project-local `songtable.asm`
before building. Slot zero is null and song IDs start at 1. The object list
selects the layout automatically. Linking `song2.o` adds the second pointer
after the first, independently of the order thresholds used for switching.

### Part headers

Each nonzero entry in `song_table` points to an eight-byte header emitted
by [song-header.h](song-header.h). All words are little-endian.

| Offset | Bytes | Meaning |
| --- | --- | --- |
| 0 | 2 | Pointer to the original variable-length `xm2nes` song body |
| 2 | 2 | DMC table address, or zero without samples |
| 4 | 2 | Pattern bank array address, zero in standalone builds |
| 6 | 1 | Bit 0 adds one speed tick. Bit 1 enables groove. All other bits are clear. |
| 7 | 1 | Number of four-byte DMC records (1–64), or zero without samples |

The record count comes from the validated span between
`dmc_sample_table` and `dmc_sample_table_end`.

The loader copies the entire header to `active_song` in zero page before
passing the body pointer to `sequencer_load`. A caller that maps banks
must map the header and song data before calling `start_song_header`.
The ID identifies the part within an arrangement. Keep any catalog index
separately.

Fourteen music projects have no sample table. Five omit the DMC driver entirely.
The other nine still link it, including eight with a fifth track carrying
timing commands. A null pointer or an out-of-range sample index produces
no DMC reads or register writes. Speed commands still run.

The [MMC3 cartridge](../../../music/mixcart/player.asm) defines
`SOUND_HEADER_ONLY` to omit the ID-based adapters and their local table.
It starts each mapped header directly. [The shared part handoff](song-switch.inc)
compares the order after the music update and tail-calls the appropriate
loader with the next part ID. The standalone builds use immediate thresholds.
The cartridge reads the same thresholds from the selected catalog record.

### Runtime timing

The standalone Makefile selects the timing bits emitted in each header.
A mapped caller uses those same bytes. All builds include both timing
modes and the groove logic, so changing the policy changes only byte 6
of each part header.

On part load, the sequencer saves bit 0 as a zero or one tick adjustment.
It adds this value to initial speeds and to both compact and extended
pattern speeds on tonal and DMC tracks. These commands set the speed of
all tracks. The order command `$FA` still sets a single track's speed
literally. A muted fifth track processes timing commands even with a
null sample table. An order position of `$FF` disables a track.

Bit 1 adds one tick to every fourth row of each active track. A biased
row starts at tick `$FF` before advancing through ticks 0 to speed − 1.
Live and Learn uses literal speed 5 with groove, giving 5, 5, 5, 6 ticks.
Mega Jean Trooper, Welcome to Paradise and Wishmaster use literal speeds
without groove. The other 61 projects add one tick to XM speeds.

Every part uses 13-byte track, tonal and envelope states. While processing
a track, `track_index` runs from 0 to 4 alongside the byte offsets 0, 13,
26, 39 and 52 in X. Both advance past disabled tracks. The five independent
groove positions in `tick_bias_pos` reset on every part load, including
positions for inactive tracks. The index and speed adjustment use two
zero-page bytes in total.

### Optional banked patterns

Assemble the sequencer with `-DSOUND_BANKED_PATTERNS` and export
`map_pattern_bank` from the cartridge. Standalone ROMs and NSFs omit the
hook and its five RAM bytes.

- A zero word at header offset 4 uses ordinary addressing, even in a banked
  build. Otherwise the word points to one bank byte per pattern. Bank 0 is
  valid. Index this array with the unsigned ID (`$00–$EF`) before doubling the
  ID to index the original two-byte address table.
- Keep the song body, order data, instrument and address tables, and bank
  array accessible while switching R7. On MMC3 each encoded pattern must fit
  entirely in the 8 KiB window at `$A000–$BFFF`. The existing decoder still
  advances the pointer high byte when the byte position wraps.
- The cartridge receives the requested bank in A and must preserve X. It
  may change A, Y and flags. The sequencer saves each track's request in
  `track_bank[track_index]` and clears all five entries on part load. It
  requests the bank before the row count and again on each continuing or
  repeated row. The cartridge tracks the actual mapping across all clients
  and skips redundant mapper writes. Keep the window stable throughout a
  row fetch, including callbacks that run during decoding.
- Order loops and jumps (`$FB`, `$FC`, `$FE`) look up the bank again on
  re-entry. The separate synthetic pattern repeat test uses a short stream
  because a repeat rewinds the byte position alone. Current orders cannot
  set a repeat count above one.

### Active Per-Project Flags

- `-DNO_SPEED_ADJUSTMENT`: use literal XM speeds (undefined for `+1` tick projects)
- `-DNO_DMC`: omit DMC track dispatch and `dmc.o` (do not set when track 4 carries speed/timing commands)
- `-DNO_SFX`: omit SFX mixer dispatch
- `-DSOUND_TICK_BIAS` sets the groove bit in the standalone header
- `-DSONG1_END_ORDER=N -DSONG2_END_ORDER=M`: configure the two-part transition thresholds shared via `song-switch.inc` (used by `mega-jean-trooper` and `wishmaster` for both ROM and NSF builds)
- Empty `BINFILE` (omitted or `BINFILE =`): marks a standalone NSF-only project (`deadlock`, `double-dragon-ii-vs-f1`, `i-like-it-mega-man-style`, `inferiority-complex`, `satellite-one`, `save-your-tears`, `super-mario-land-ending`) so `lib/nes/nsf.mk` sets `.DEFAULT_GOAL := $(NSFFILE)` (`$(PROGRAM).nsf`) without a ROM target
- `NSF_NTSC_PERIOD`: optional NTSC playback period in microseconds (`16600`–`16700`, default `16639`; set to `16666` for the four original NSF-only releases)

### Standalone NSF Output (`make nsf`)

`lib/nes/nsf.mk` (included by `lib/nes/sound.mk`) adds `make nsf` to every music
project without changing the default `make` ROM target (and makes `$(NSFFILE)`
the default target when `BINFILE` is empty):

```sh
cd music/wishmaster
make nsf   # builds Wishmaster.nsf (standalone looping NTSC NSF v1)
make       # still builds Wishmaster.nes

cd ../deadlock
make       # NSF-only project: builds Deadlock.nsf directly
```

- Uses the shared `lib/nes/sound/nsf.asm` driver linked first at the project's
  PRG origin (`$C000` for 16 KiB projects, `$8000` for 32 KiB projects) with
  `LOAD = INIT` and `PLAY = LOAD + 3`.
- Reuses `lib/nes/sound/tools/build_nsf.py` and `xorobj2.parse_link_script` to
  read RAM ranges, PRG bank geometry, and fixed DMC sample pads directly from
  each project's `link.s`, keeping graphics and demo objects out of the NSF
  (so `music/is-it-scary` builds `IsItScary.nsf` without `packchr` or `packnam`).
- Stores `NSF_TITLE` in the project Makefile. The `credits` list in
  [projects.json](tools/projects.json) supplies the original artists to
  both Mixcart and the NSF. Each entry is a complete name. For a long
  collaboration, set `artist` in the same record to a shorter NSF byline.
  The builder appends ` / arr. Kent Hansen` or ` / arr. K.Hansen` when it fits.
  Original names take priority. The builder rejects overlong fields.
- The NSF uses up to 31 printable ASCII bytes per field followed by a NUL.
  Unregistered projects default to Kent Hansen. Copyright defaults to empty.
  An explicit `NSF_ARTIST` replaces the entire field for that build.
  For example, run `make nsf NSF_ARTIST="Custom Artist" NSF_COPYRIGHT="2026"`.
  A plain `make nsf` restores the registry defaults.
- Two-part arrangements (`mega-jean-trooper` and `wishmaster`) expose one looping
  track that transitions seamlessly between parts 1 and 2 via `song-switch.inc`.

### DMC samples

Each DMC project exports `dmc_sample_table` and `dmc_sample_table_end`.
Put 1–64 four-byte records at the end of `dmcdata.asm`. Use
`(label-$C000)/64` or `(label+offset-$C000)/64` for the address byte.
An offset may select part of the same sample, as in Desert Dream. Multiple
records can use the same label at different rates or DAC settings.

Label every sample and the start of any padding or metadata. Keep register
expressions in the table. The hardware reads `16 × $4013 + 1` bytes, so a
256-byte file with `$4013=$10` needs an explicit 257th byte. End labels
before alignment padding keep length calculations independent of placement.

Both build targets validate the DMC object at the pad address in `link.s`
before linking. XORcyst cross-references preserve the intended address before
division and boundaries that have no callers. The validator rejects an
unaligned target or a fetch reaching the next label, the table or the vectors.

After building all ROMs and NSFs, run these commands from the repository root.

```sh
python3 lib/nes/sound/tools/test_dmc.py
python3 lib/nes/sound/tools/validate_dmc.py --root . --json-out /tmp/dmc-ranges.json
```

The second command verifies the full data in each linked output against the
source, including unused records. Add `--compare-root /path/to/other/build`
to compare two validated builds by index. Relocation may change `$4012`.
The rate, initial DAC, length and entire programmed byte stream must match,
even when a retrigger would prevent playback of the last byte.

### Volume envelopes

Each new point takes its first step on the tick that loads it. See
[Volume envelopes](envelope.md) for the byte format, hold and release
timing, loops and Game Boy compatibility.

### Vibrato delay

New notes and vibrato commands read the delay at offset 2 in the current
eight-byte instrument record. This keeps the delay independent of the
portamento direction and arpeggio position. A delay of zero starts vibrato
on the first tick. A repeated vibrato command on a held note reloads the
delay and preserves the waveform phase.

### Arpeggio phase

Vibrato leaves the arpeggio position unchanged. New notes and repeated
arpeggio commands continue the cycle unless the instrument is reselected.
See [Arpeggio phase](arpeggio.md) for the test pattern and instructions
to reproduce the deferred reset policies (7b-2 and 7b-3). The
[Game Boy comparison](arpeggio.md#nes-and-game-boy-playback-differences)
covers effect state, row timing, command decoding and channel support.

### Standalone ROM space

Dire, Dire Docks places the 150-byte period table after the samples, keeping
the DMC base at `$F600`. The NSF linker uses its own object order and keeps
the same sample addresses. The build tests check these linked ROM gaps.

| ROM | Free before DMC | Free before vectors |
| --- | ---: | ---: |
| Dire, Dire Docks | 61 B | 67 B |
| Bob-Omb Battlefield | 248 B | 61 B |
| Mega Jean Trooper | No DMC | 49 B |

## Verification Harness

Keep reference exports and capture artifacts outside version control (for
example under `../nesdev-worktrees/evidence/`).

### Prerequisites

- XORcyst 2.1.1 (`xasm`, `xlnk`) on `PATH`
- `xm2nes` 6.0.1 on `PATH`
- `packchr` and `packnam` on `PATH` (for `music/is-it-scary`)
- WAV-enabled FCEUX (configured via `--fceux` or `FCEUX` environment variable; falls back to `~/dev/gb-nes-local/fceux/build/src/fceux.app/Contents/MacOS/fceux` or `fceux` on `PATH`)
- Python 3

### CI playback reference

[projects.json](tools/projects.json) is the single project capability registry
used by `verify_sound.py` and `test_nsf.py` (enumerating ROM/NSF targets,
active fifth tracks, DMC usage, mute buttons, callbacks, and multi-song handoffs).
For one-part songs the first pass ends when playback returns to the
zero-based order given by `loop_order` (default 0). [Moon Magic](../../../music/moon-magic/)
returns to order 4, after the one-time intro.

[playback.json](tests/playback.json) records playback for all 58
ROMs, and [nsf-playback.json](tests/nsf-playback.json) records the approved
standalone PLAY/DMC digests for the 7 NSF-only projects (`deadlock`, `double-dragon-ii-vs-f1`,
`i-like-it-mega-man-style`, `inferiority-complex`, `satellite-one`, `save-your-tears`, `super-mario-land-ending`). The
[CI workflow](../../../.github/workflows/ci.yml) compares
each song's frame range and sample starts, plus hashes of the sequencer state,
ordered APU writes, write timing and DMC events. A missed playback NMI also
fails CI. The verifier pairs NMI entry and return events and reports nested
interrupts during screen setup separately. The capture summary includes
peak playback and startup cycle counts, observed stack use in `$01C0–$01FF`,
RAM usage and the decoded part headers.

The runtime timing migration shifted write cycles in the 53 ROMs then
in the collection.
The 42 state hash changes relative to the initial header implementation
are confined to frames 1–4, before startup clears relocated RAM. All
projects preserve the order and values of APU writes, sample events and
pass lengths. The synthetic timing test switches policies in one player,
checks independent track speeds and covers both muted and absent kits.

The common controller reader now confirms zero input with two real polls
and keeps the previous state after four conflicting reads. Mega Jean Trooper
omits the unused second port. That RAM layout change affects four pre-reset
frames in its state digest. The DMC decoder also checks the master volume
before a sample trigger. Both changes shift write times, preserving ordered
register values, DMC events and song lengths across those 53 standalone ROMs.

Ubuntu's packaged FCEUX runs under Xvfb with a separate configuration directory
per instance. CI uses `--no-wav`. For a sound change, compare full captures
with a WAV-enabled FCEUX and review the affected passages before updating the
reference. The Ubuntu log artifact includes the candidate `playback.json`.

To reproduce the trace comparison from the repository root on Ubuntu 24.04,
install the tools and packages listed in the workflow, then run

```sh
out=$(mktemp -d)
export FCEUX="$PWD/scripts/ci/fceux"
xvfb-run -a python3 lib/nes/sound/tools/verify_sound.py capture \
  --root . --build --clean --no-wav --workers 4 --out "$out/capture"
jq -S '.projects | map_values({
  passes, frames, missed_nmi_count, state_sha256,
  ordered_apu_sha256, timed_writes_sha256, dmc_events_sha256
})' "$out/capture/summary.json" > "$out/playback.json"
diff -u lib/nes/sound/tests/playback.json "$out/playback.json"
python3 lib/nes/sound/tools/test_nsf.py test-build --root .
xvfb-run -a python3 lib/nes/sound/tools/test_nsf.py test-playback \
  --root . --rom-capture "$out/capture" \
  --nsf-ref lib/nes/sound/tests/nsf-playback.json \
  --workers 4 --negative-controls
```

### Historical Baseline Comparison

```sh
orig9=bob-omb-battlefield,dire-dire-docks,is-it-scary,live-and-learn,mega-jean-trooper,merry-xmas-everybody,there-must-be-an-angel,welcome-to-paradise,wishmaster

# 1. Export and build the pinned pre-migration baseline into a new/empty directory
python3 lib/nes/sound/tools/verify_sound.py build-reference \
  --repo . \
  --ref 02771053f2560602419c96600e479f706ff2424a \
  --out ../nesdev-worktrees/reference-0277105

# 2. Capture all 9 original ROMs / 11 songs into a new/empty directory (pass --overwrite only to replace an existing verified capture)
python3 lib/nes/sound/tools/verify_sound.py capture \
  --root ../nesdev-worktrees/reference-0277105 \
  --projects "$orig9" \
  --out ../nesdev-worktrees/evidence/ref-0277105

# 2b. Verify the reference capture against linked-images.csv, fingerprints.csv, and songs.csv
python3 lib/nes/sound/tools/verify_sound.py check-ref \
  --capture ../nesdev-worktrees/evidence/ref-0277105 \
  --plan-dir ~/Downloads/nesdev-sound-review-0277105-plan \
  --orig-dir ~/Downloads/nesdev-sound-review-0277105

# 3. Build and capture the original 9 projects from the current worktree
python3 lib/nes/sound/tools/verify_sound.py capture \
  --root . --build --clean --projects "$orig9" \
  --out ../nesdev-worktrees/evidence/candidate

# 4. Compare candidate against reference (modes: exact-rom, exact-audio, exact-registers, report-diff)
python3 lib/nes/sound/tools/verify_sound.py compare \
  --ref ../nesdev-worktrees/evidence/ref-0277105 \
  --cand ../nesdev-worktrees/evidence/candidate \
  --projects "$orig9" \
  --mode report-diff
```

### Targeted Verification Suites

```sh
# Synthetic 6502/FCEUX tests for part handoffs, DMC bounds, envelopes and effects
python3 lib/nes/sound/tools/test_effects.py

# Instrumented MMC3 test cartridge, including a deliberately incorrect bank
python3 lib/nes/sound/tools/test_pattern_banks.py

# Negative controls (proves CLI rejection of shifts, missing DMC/WAV, dropped songs, bad refs)
python3 lib/nes/sound/tools/verify_sound.py test-negative-controls \
  --capture ../nesdev-worktrees/evidence/ref-0277105 --repo .

# Controller mute/unmute, pause-bit preservation, star callback, and two-song handoff continuity
python3 lib/nes/sound/tools/verify_sound.py test-controls --root .

# Mixer reset $A5 RAM-fill test (checks all 4 tonal channels, envelopes, master_vol, and adjacent guards)
python3 lib/nes/sound/tools/verify_sound.py test-mixer-reset --root .

# Build hygiene (fresh, incremental, dry-run/query safety, concurrent -j, header/flag invalidation, atomic xm2nes recipes)
python3 lib/nes/sound/tools/verify_sound.py test-build-hygiene --root .

# NSF build, header, layout, metadata, dependency, cleanup, and failure-safety tests
python3 lib/nes/sound/tools/test_nsf.py test-build --root .

# NSF tick-by-tick FCEUX playback verification against a validated ROM capture and standalone references (plus negative controls)
python3 lib/nes/sound/tools/test_nsf.py test-playback --root . --rom-capture "$out/capture" --nsf-ref lib/nes/sound/tests/nsf-playback.json --workers 4 --negative-controls
```
