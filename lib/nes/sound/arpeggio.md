# Arpeggio phase and Game Boy compatibility

## Current NES behavior (7b-1)

An arpeggio (`$E5 xy`) plays the base note for two ticks, then the note
`x` semitones higher for two ticks, then the note `y` semitones higher for
two ticks. Position 0 starts the cycle. [Vibrato and arpeggio](effect.asm)
share the period lookup. Only the arpeggio tick advances the cycle.

Selecting an instrument clears the position. With the same instrument,
a new note or a repeated arpeggio command continues from the current
position. Portamento control still shares this byte, so a slide can
overwrite it. See the [effect state layout](effect.h).

This choice fixes the interaction with vibrato while preserving existing
phrasing. Compared with Step 7a, APU register values changed on 252 frames
in Live and Learn and 210 frames in Wishmaster song 1. Write timing changed
in all nine ROMs. All eleven song lengths and DMC events stayed the same.

## Alternatives to revisit

| Policy | When the cycle restarts | Measured impact |
| --- | --- | --- |
| 7b-2 (`FRESH`) | Entering arpeggio from another effect or playing a new note. Repeating `$E5` on a held note preserves phase. | Compared with 7b-1, nine songs across eight projects change. Listen to Bob-Omb Battlefield from frame 297 and Wishmaster song 1 from frame 50. |
| 7b-3 (`CMD`) | All the 7b-2 cases plus every repeated `$E5`, even on held notes. | Compared with 7b-2, only Wishmaster song 1 changes, on 20 frames starting at frame 3033. |

The counts refer to frames with different APU register values in the
verification captures. For either alternative, listen for changes in the
accent on the first note of each row. A five-tick row ends one tick short
of a full six-tick cycle. Restarting every row can repeatedly omit that
last tick.

## What the Game Boy player does

The [shared GB player](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L525-L583)
clears effect state on **each new note**. A held effect command just updates
the kind and parameter. This is closest to 7b-2 on new notes and repeated
arpeggios. None of the NES trials exactly matches GB when changing effects
on a held note. GB uses one [position byte](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.inc#L14-L20)
for vibrato, arpeggio, portamento control and cuts.

### A common test pattern

Play the first five rows of the
[`VIBRATO_AND_ARP_HARNESS_ASM` test](tools/test_effects.py) on a single
pulse channel with zero vibrato delay. To get five ticks per row on
both players, replace the first `$C5` with `$F2 $05`, set
`NO_SPEED_ADJUSTMENT` on NES and set `NO_SONG_SPEED_ADJUSTMENT` on GB.
The table shows decimal positions measured in FCEUX and PyBoy
**before** the first effect tick of each row.

| Row | Pattern bytes after speed | Event | NES 7b-1 | NES 7b-2 | NES 7b-3 | GB |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 0 | `B0 E5 37 24` | New instrument and note | 0 | 0 | 0 | 0 |
| 1 | `E4 73 F3` | Held vibrato, speed 7 | 5 | 5 | 5 | 5 |
| 2 | `E5 38 F3` | Return to arpeggio | 5 | 0 | 0 | 40 |
| 3 | `E5 49 F3` | Repeat on held note | 4 | 5 | 0 | 4 |
| 4 | `E5 38 24` | New note, same instrument | 3 | 0 | 0 | 0 |

GB vibrato advances its shared byte from 5 to 40 in five ticks.
[The GB arpeggio routine](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L1694-L1747)
uses that value to select the upper note once, then wraps to zero.
On NES the table shows the arpeggio position throughout. Vibrato has
its own phase.

### Other differences to test before aligning the players

- **Speed.** NES `xm2nes` emits literal speeds. Five NES projects add one
  tick in the player. GB decodes compact `$Cx` as `x + 1` and extended
  `$F2 n` as `n`. The [xm2gb converter](https://github.com/khansen/xm2nes/blob/816269d3758fc72cd2bacb32d6341e98ca1bd191/xm2gb.c#L359-L366)
  adds one to extended and initial speeds. GB subtracts one from the
  initial value unless `NO_SONG_SPEED_ADJUSTMENT` is defined.
  Compare elapsed ticks after conversion and check each project's
  descriptor flags before changing tempo.
- **Vibrato.** NES honors the instrument delay at offset 2. GB skips that
  byte. Both start immediately on a fresh note with zero delay.
- **Note cut.** Both dispatch `$E8` as cut. GB's header still labels cut
  as 7. After an active slide left `$80` in the shared byte, a held
  `$E8 $04 $F3` cut on tick 0 in GB. NES starts the cut counter at zero
  and cuts on tick 4. Preserve that timing when aligning the players.
- **Command coverage.** Both use `$B0`–`$BF` for compact instruments,
  `$D0`–`$DF` for volume and `$F0`–`$F3` for extended instrument,
  release, speed and end of row. GB adds panning and global volume at
  `$F4`–`$F7`. GB has stub handlers for tremolo and pulse modulation,
  which NES implements. Keep platform-specific commands separate from
  shared effect semantics.

### Smaller alternative for matching GB on new notes

A separate NES trial reset the position on each new note without a
reset on held effect commands. To reproduce it from 7b-1, insert
`sta mixer.tonals.effect.arpeggio.pos,x` immediately after the store
that clears `vibrato.pos` in `is_note` in [tonal.asm](tonal.asm). At that
point the accumulator is zero. This costs three bytes and leaves two
bytes before the Dire, Dire Docks samples without changing the linker
script.

The trial matched 7b-2's ordered APU register writes, sequencer state
and DMC events for all eleven songs. CPU cycle timing differed. Compared
with 7b-1, nine songs changed across 27,695 frames with different register
values. The current songs alone cannot distinguish the two reset rules.

The five-row test above **does** distinguish them. The smaller trial
enters rows 2, 3 and 4 at positions `5, 4, 0`. It keeps the isolated
arpeggio position when switching back from vibrato and starts a new
note at the root. Use this test alongside song captures when revisiting
the cross-platform behavior.

## Rebuilding the deferred NES trials

The experimental flags were removed after the decision. The following
Bash commands use their last [source revision](https://github.com/khansen/nesdev/tree/0600a87f2e81fad6b343c28a3617fc6b92c13855/lib/nes/sound)
in a temporary directory. Run from the repository root with the
[verification tools](README.md#prerequisites) installed.

Dire, Dire Docks has five bytes free before the samples at `$F600` under
7b-1. Both reset trials need more room. The temporary link script puts
the 150-byte period table after the samples in the 233-byte gap at
`$FF11`–`$FFF9`. The sample base stays fixed. The two output directories
contain the nine ROMs for each alternative.

```bash
set -eo pipefail
trial=$(mktemp -d)
git archive 0600a87f2e81fad6b343c28a3617fc6b92c13855 | tar -x -C "$trial"
cd "$trial"
python3 lib/nes/sound/tools/test_effects.py
python3 - <<'PY'
from pathlib import Path
p = Path('music/dire-dire-docks/link.s')
s = p.read_text().replace('link{file=periodtable.o}\n', '')
p.write_text(s.replace('link{file=dmcdata.o}', 'link{file=dmcdata.o}\nlink{file=periodtable.o}'))
PY

for policy in FRESH CMD; do
  flags="-DSOUND_ISOLATE_VIBRATO_SET_PERIOD -DSOUND_ARPEGGIO_RESET_$policy"
  for makefile in music/*/Makefile; do
    make -C "$(dirname "$makefile")" -j4 EXTRA_AFLAGS="$flags"
  done
  mkdir "$trial/$policy"
  cp music/*/*.nes "$trial/$policy/"
done
echo "$trial"
```
