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

## NES and Game Boy playback differences

Keep the accepted NES phrasing for these songs. The comparison below
records the behavior of the [shared Game Boy player at `7776494`](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L525-L583).
Matching its new-note rule would change nine NES songs. The reset
alternatives above remain available for future listening tests.

The two shared players agree on [volume envelope timing](envelope.md#game-boy-compatibility),
including the first step on a new point and release during a hold.

### Effect state

| Event | NES (7b-1) | Game Boy |
| --- | --- | --- |
| New note with arpeggio, same instrument | Continue the cycle. | Restart on the root. |
| Repeat `$E5` on a held note | Continue the cycle. | Continue the cycle. |
| Select an instrument without a new note | Clear the arpeggio position. | Keep the shared position. |
| Return from vibrato to arpeggio on a held note | Resume the saved arpeggio position. | Inherit the vibrato position, which can exceed 5. |
| Instrument vibrato delay | Read the delay at offset 2 on new notes and vibrato commands. | Skip offset 2 and begin vibrato immediately. |
| Held note cut after a slide | Start the cut counter at zero. | Inherit the slide control byte, which can trigger an early cut. |

GB is closest to 7b-2 for new notes and repeated arpeggios. However,
GB shares [one byte](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.inc#L14-L20)
between vibrato, arpeggio, portamento control and cuts. None of the NES
trials reproduces all those interactions. In a separate test, a slide
left `$80` in that byte. A held `$E8 $04 $F3` then cut the note on tick 0
on GB and on tick 4 on NES.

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

### Speed and row timing

The same XM speed can play at different tempos. Check the converter and
the active part's timing settings when comparing a port. The NES player
reads the extra tick from [header byte 6](README.md#runtime-timing).
Defining `NO_SPEED_ADJUSTMENT` clears bit 0 for standalone parts.

| Input to the player | NES | Game Boy |
| --- | --- | --- |
| Initial speed `n` in the song descriptor | `n` with `NO_SPEED_ADJUSTMENT`, otherwise `n + 1` | `n` with `NO_SONG_SPEED_ADJUSTMENT`, otherwise `n - 1` |
| Compact pattern speed `$Cx` | `x` with the flag, otherwise `x + 1` | Always `x + 1` |
| Extended pattern speed `$F2 n` | `n` with the flag, otherwise `n + 1` | Always `n` |

[`xm2nes`](https://github.com/khansen/xm2nes/blob/1af4812c1ee745f71d032a7a1e9a38f1e9be4980/xm2nes.c#L487-L495)
writes literal speeds. [`xm2gb`](https://github.com/khansen/xm2nes/blob/816269d3758fc72cd2bacb32d6341e98ca1bd191/xm2gb.c#L359-L366)
writes the compact value unchanged and adds one to extended and initial
speeds. For example, XM speed 5 produces `$C5` in a compact command on
both platforms. That gives six ticks on GB and either five or six on NES.

53 NES projects add the extra tick. Live and Learn, Mega Jean Trooper,
Welcome to Paradise and Wishmaster use literal speeds. Live and Learn
also stretches every fourth row by one tick with `SOUND_TICK_BIAS`.

### Commands and channel support

Both players use `$B0`–`$BF` for compact instruments, `$D0`–`$DF` for
volume and `$F0`–`$F3` for extended instrument, release, speed and end
of row. The same byte can have a different meaning in an order list.

| Context | NES | Game Boy |
| --- | --- | --- |
| Pattern commands `$F4`–`$F7` | Outside the [tonal command table](tonal.asm). | [Left, center, right and global volume](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L1227-L1238). |
| Effects `$E7`, `$E8`, `$E9` | [Tremolo, note cut and pulse modulation](effect.asm). | [Dispatches cut at `$E8`](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L1494-L1507) despite the header constant of 7. Tremolo and pulse modulation are stubs. |
| Order list | The [sequencer](sequencer.asm) handles track speed (`$FA`), loops (`$FB`/`$FC`), transpose (`$FD`), jump (`$FE`) and stop (`$FF`). | The [music order reader](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L467-L471) treats special entries as jumps. Only `$FE` has the same meaning among those commands. |
| Music channels | Two pulses, triangle, noise and optional [DMC sample track](dmc.asm). The sample track has its own command decoder. | Two pulses, wave and noise. No DMC track. |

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
