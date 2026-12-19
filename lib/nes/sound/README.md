# Shared NES Sound Engine (`lib/nes/sound`)

This directory hosts the shared XORcyst 6502 NES sound engine and its
repeatable build/emulation verification harness for the nine tracked NES music
projects under `music/`.

## Verification Harness

`tools/verify_sound.py` and `tools/xorobj2.py` provide repeatable, end-to-end
verification from a clean checkout without storing large captures or WAV files
in git.

### Prerequisites

- XORcyst 2.1.0 (`xasm`, `xlnk`) on `PATH`
- `xm2nes` 6.0.1 on `PATH`
- `packchr` and `packnam` on `PATH` (for `music/is-it-scary`)
- WAV-enabled FCEUX (default: `~/dev/gb-nes-local/fceux/build/src/fceux.app/Contents/MacOS/fceux`, override with `--fceux`)
- Python 3

### Historical Baseline Comparison

Keep reference exports and capture artifacts outside the repository (for
example under `../nesdev-worktrees/evidence/`):

```sh
# 1. Export and build the pinned pre-migration baseline (retains song*.inc)
python3 lib/nes/sound/tools/verify_sound.py build-reference \
  --repo . \
  --ref 02771053f2560602419c96600e479f706ff2424a \
  --out ../nesdev-worktrees/reference-0277105

# 2. Capture all 9 ROMs / 11 songs (complete first passes, loops, switches, +120 frames)
python3 lib/nes/sound/tools/verify_sound.py capture \
  --root ../nesdev-worktrees/reference-0277105 \
  --out ../nesdev-worktrees/evidence/ref-0277105

# 3. Build and capture the current worktree
python3 lib/nes/sound/tools/verify_sound.py capture \
  --root . --build --clean \
  --out ../nesdev-worktrees/evidence/candidate

# 4. Compare candidate against reference (modes: exact-rom, exact-audio, exact-registers, report-diff)
python3 lib/nes/sound/tools/verify_sound.py compare \
  --ref ../nesdev-worktrees/evidence/ref-0277105 \
  --cand ../nesdev-worktrees/evidence/candidate \
  --mode exact-rom
```

### Targeted Verification Suites

```sh
# Negative controls (proves detection of 1-frame shift, missing DMC start, extra write, truncation, missing artifact)
python3 lib/nes/sound/tools/verify_sound.py test-negative-controls \
  --capture ../nesdev-worktrees/evidence/ref-0277105

# Controller mute/unmute, pause-bit preservation, star callback, and two-song handoff continuity
python3 lib/nes/sound/tools/verify_sound.py test-controls --root .

# Mixer reset $A5 RAM-fill test (checks all 4 tonal channels, envelopes, master_vol, and adjacent guards)
python3 lib/nes/sound/tools/verify_sound.py test-mixer-reset --root .

# Build hygiene (fresh, incremental, concurrent -j, header invalidation, flag invalidation)
python3 lib/nes/sound/tools/verify_sound.py test-build-hygiene --root .
```
