# Shared NES Sound Engine (`lib/nes/sound`)

This directory hosts the shared XORcyst 6502 NES sound engine, its build
fragment (`../sound.mk`), and its repeatable verification harness (`tools/`)
for the nine tracked NES music projects under `music/`.

## Public Caller Interface (`<sound/sound.h>`)

- `sound_init`: one-time startup mixer initialization (master volume, tonal/envelope reset, `$4015 = $0F`)
- `set_play_note_callback`: register callback invoked on new non-portamento tonal notes (`A` = lo, `Y` = hi; `X` = channel byte offset)
- `start_song`: load song descriptor by 1-based song ID in `A`, preserving mute mask, pause state, and mix
- `update_sound`: advance sequencer (when unpaused) and render mixer once per NMI
- `mixer_get_muted_channels` / `mixer_set_muted_channels`: read/write channel mute bits 0–4 while preserving pause bit 5 and upper status bits
- `sound_get_current_song` / `sound_get_order_pos`: read active song ID and channel-0 order byte position without exposing `track_state` struct offsets
- `pause_music` / `unpause_music` / `is_music_paused` / `maybe_start_song`

## Build Contract & Compile-Time Selectors

Projects include `../../lib/nes/sound.mk` with `-I$(SHARED_NES_LIB)` first in
`AFLAGS` and must not keep a local `src/sound/` or `sound/` directory.
`sound.mk` tracks shared sound headers, common header dependencies (`ptr.h`,
`int16.h`, `fixedpoint.h`, `ldc.h`, `tablecall.h`), and per-target assembler
flag stamps (`.*.flags`, written only after each compile/link succeeds so
dry runs, queries, partial builds, and failed builds remain accurate).

### Active Per-Project Flags

- `-DNO_SPEED_ADJUSTMENT`: use literal XM speeds (undefined for the five `+1` tick projects)
- `-DNO_DMC`: omit DMC track dispatch and `dmc.o`
- `-DNO_SFX`: omit SFX mixer dispatch
- `-DSOUND_TICK_BIAS`: enable Live and Learn's 5, 5, 5, 6 groove (`14`-byte `track_state` / `tonal_state` / `envelope_state` stride; standard is `13` bytes)

### Opt-In Step 7 Evaluation Flags (Not Enabled by Default)

These selectors isolate vibrato delay and arpeggio phase behavior for listening
review without changing default playback:

- `-DSOUND_ISOLATED_VIBRATO_DELAY`: read authored vibrato delay directly from `[instrument_table]` via `mixer.tonals.instrument,x` independently of `portamento.ctrl` and `arpeggio.pos`
- `-DSOUND_ISOLATE_VIBRATO_SET_PERIOD`: split `write_period` out of `arpeggio_tick` so `vibrato_tick` does not advance `arpeggio.pos`
- `-DSOUND_ARPEGGIO_RESET_FRESH`: reset `arpeggio.pos` to `0` on fresh arpeggio triggers (entering `ARPEGGIO_EFFECT` from another effect or on a new note) while preserving phase on repeated `$E5` commands on held notes
- `-DSOUND_ARPEGGIO_RESET_CMD`: reset `arpeggio.pos` to `0` on every `$E5` command (including repeated commands on held notes) and on new notes; takes precedence over `-DSOUND_ARPEGGIO_RESET_FRESH` if both are defined

> **ROM budget note (`music/dire-dire-docks`):** On the unmodified branch, `dire-dire-docks` has 30 B free before fixed `$F600` DMC data (9 B with `-DSOUND_ISOLATED_VIBRATO_DELAY`, 5 B with `+ -DSOUND_ISOLATE_VIBRATO_SET_PERIOD`). Either arpeggio reset flag (`-DSOUND_ARPEGGIO_RESET_FRESH` or `-DSOUND_ARPEGGIO_RESET_CMD`) overflows `$F600` in `dire-dire-docks` (8/9 other projects build unmodified). If you choose one of the reset policies, `music/dire-dire-docks/link.s` must also relocate a small module (such as `periodtable.o`, 150 B) into the unused 233-byte `$FF11–$FFF9` gap after `dmcdata.o` while keeping `dmcdata.o` fixed at `$F600`.

## Verification Harness

Keep reference exports and capture artifacts outside version control (for
example under `../nesdev-worktrees/evidence/`).

### Prerequisites

- XORcyst 2.1.0 (`xasm`, `xlnk`) on `PATH`
- `xm2nes` 6.0.1 on `PATH`
- `packchr` and `packnam` on `PATH` (for `music/is-it-scary`)
- WAV-enabled FCEUX (configured via `--fceux` or `FCEUX` environment variable; falls back to `~/dev/gb-nes-local/fceux/build/src/fceux.app/Contents/MacOS/fceux` or `fceux` on `PATH`)
- Python 3

### CI playback reference

[playback.json](tests/playback.json) records the approved playback of the nine
ROMs at `1aac32d`, including the corrected Wishmaster ending and the common
effect handler. The [CI workflow](../../../.github/workflows/ci.yml) compares
each song's frame range and sample starts, plus hashes of the sequencer state,
ordered APU writes, write timing and DMC events. A missed NMI also fails CI.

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
  --root . --build --clean --no-wav --workers 2 --out "$out/capture"
jq -S '.projects | map_values({
  passes, frames, missed_nmi_count, state_sha256,
  ordered_apu_sha256, timed_writes_sha256, dmc_events_sha256
})' "$out/capture/summary.json" > "$out/playback.json"
diff -u lib/nes/sound/tests/playback.json "$out/playback.json"
```

### Historical Baseline Comparison

```sh
# 1. Export and build the pinned pre-migration baseline into a new/empty directory
python3 lib/nes/sound/tools/verify_sound.py build-reference \
  --repo . \
  --ref 02771053f2560602419c96600e479f706ff2424a \
  --out ../nesdev-worktrees/reference-0277105

# 2. Capture all 9 ROMs / 11 songs into a new/empty directory (pass --overwrite only to replace an existing verified capture)
python3 lib/nes/sound/tools/verify_sound.py capture \
  --root ../nesdev-worktrees/reference-0277105 \
  --out ../nesdev-worktrees/evidence/ref-0277105

# 2b. Verify the reference capture against linked-images.csv, fingerprints.csv, and songs.csv
python3 lib/nes/sound/tools/verify_sound.py check-ref \
  --capture ../nesdev-worktrees/evidence/ref-0277105 \
  --plan-dir ~/Downloads/nesdev-sound-review-0277105-plan \
  --orig-dir ~/Downloads/nesdev-sound-review-0277105

# 3. Build and capture the current worktree
python3 lib/nes/sound/tools/verify_sound.py capture \
  --root . --build --clean \
  --out ../nesdev-worktrees/evidence/candidate

# 4. Compare candidate against reference (modes: exact-rom, exact-audio, exact-registers, report-diff)
python3 lib/nes/sound/tools/verify_sound.py compare \
  --ref ../nesdev-worktrees/evidence/ref-0277105 \
  --cand ../nesdev-worktrees/evidence/candidate \
  --mode report-diff
```

### Targeted Verification Suites

```sh
# Synthetic 6502/FCEUX unit tests for note cuts, vibrato delay (0 and nonzero), and arpeggio phase policies
python3 lib/nes/sound/tools/test_effects.py

# Negative controls (proves CLI rejection of shifts, missing DMC/WAV, dropped songs, bad refs)
python3 lib/nes/sound/tools/verify_sound.py test-negative-controls \
  --capture ../nesdev-worktrees/evidence/ref-0277105 --repo .

# Controller mute/unmute, pause-bit preservation, star callback, and two-song handoff continuity
python3 lib/nes/sound/tools/verify_sound.py test-controls --root .

# Mixer reset $A5 RAM-fill test (checks all 4 tonal channels, envelopes, master_vol, and adjacent guards)
python3 lib/nes/sound/tools/verify_sound.py test-mixer-reset --root .

# Build hygiene (fresh, incremental, dry-run/query safety, concurrent -j, header/flag invalidation, atomic xm2nes recipes)
python3 lib/nes/sound/tools/verify_sound.py test-build-hygiene --root .
```
