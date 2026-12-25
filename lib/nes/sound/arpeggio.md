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

When porting an XM, preserve the rhythm, note cuts and volume changes of
the source arrangement. Keep each platform's existing arpeggio phrasing
and vibrato behavior unless the change has been auditioned. Check each
build against its own playback reference.

### Reproduce the comparison

Run [the pulse test](tools/test_player_compat.py) from the nesdev root.
It needs the [NES test tools](README.md#prerequisites), [xm2nes and xm2gb 7](https://github.com/khansen/xm2nes/releases/tag/v7.0.0),
RGBDS, PyBoy (tested with 2.9.1) and a [gbdev checkout](https://github.com/khansen/gbdev/tree/869a3e1235b97a4c8674b103f2f39fb51f62d644).

```sh
python3 lib/nes/sound/tools/test_player_compat.py --gbdev ~/dev/gbdev
```

The test runs the same XM through FCEUX and PyBoy. It compares timer
values and channel levels in the players, including the GB volume shadows.
These checks cannot establish identical audio.

### Pitch

Match the key by ear or frequency before comparing arpeggios. Both
converters emit `$24` for note 36 without transposition. On pulse channels
that gives about 439 Hz on NTSC NES and 524 Hz on GB. The GB table starts
three semitones higher. When porting a pulse from NES to GB, subtract
three semitones if the instrument mapping has no other pitch correction.
Check the playable range after transposing.

### Speed and row timing

For matching tempos, enable `SONG_EXTRA_TICK` on NES and define
`NO_SONG_SPEED_ADJUSTMENT` on GB. With these settings the test starts
at six ticks per row and plays `F0F`, `F10` and `F05` at 16, 17 and 6 ticks.

| XM input | xm2nes | xm2gb |
| --- | --- | --- |
| Initial speed 5 | 5 | 6 |
| `F0F` | `CF` | `CF` |
| `F10` | `F2 10` | `F2 11` |
| `F05` | `C5` | `C5` |

The NES [header flag](README.md#runtime-timing) adds one tick to all
three speed forms. The GB player adds one to compact speeds and uses
extended speeds as written. Its flag affects only the initial speed.

For five initial ticks, clear the NES flag and omit the GB define.
The same three commands then play at 15, 16 and 5 ticks on NES, but
16, 17 and 6 on GB. Check in-song speed changes even if the intros match.
Recreate NES groove explicitly on GB. For example, Live and Learn uses
`5, 5, 5, 6` ticks on NES.

GB [SetSpeed](https://github.com/khansen/gbdev/blob/869a3e1235b97a4c8674b103f2f39fb51f62d644/lib/gb/sound-engine.s#L1494-L1504)
overwrites the `$FF` speed that disables a track. With only the first
pulse in this test, the other three tracks would read outside the order
list after a speed change. Supply valid order data on all four GB tracks
when changing speed. A zero-volume command keeps the test wave track silent.

### Effect state

| Event | NES | Game Boy |
| --- | --- | --- |
| New note, same instrument | Continue arpeggio | Restart on the root |
| Repeated arpeggio on a held note | Continue | Continue |
| Instrument selection without a note | Clear arpeggio phase | Keep shared phase |
| Held vibrato to arpeggio | Resume saved arpeggio phase | Inherit vibrato phase |
| Vibrato delay on a new note or held command | Wait the instrument delay | Start immediately |
| Held `EC4` after portamento | Clear pulse timer on tick 4 | Clear track volume on tick 4 |

Both players now count a cut from the command itself, including on a held
note. The [GB player](https://github.com/khansen/gbdev/blob/869a3e1235b97a4c8674b103f2f39fb51f62d644/lib/gb/sound-engine.s#L553-L564)
resets the counter even when portamento left a direction bit set.
Both engines also agree on [volume envelope timing](envelope.md#game-boy-compatibility).

A cut need not last until the next note. After `EC2` on the second pulse,
held vibrato or arpeggio restores the NES timer while GB stays muted.
A volume command can restore the GB level while the NES timer stays zero.
On NES noise, a zero timer selects the fastest rate and leaves the level
unchanged. GB clears the level. Use explicit zero volume for a sustained
mute and restore it on the next attack.

### A common test pattern

The first five rows use a pulse with zero vibrato delay. At five ticks per
row, the table shows the arpeggio position before the first effect tick.
The two alternate NES policies are historical trials.

| Row | Pattern bytes | Event | NES 7b-1 | NES 7b-2 | NES 7b-3 | GB |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| 0 | `B0 E5 37 24` | New instrument and note | 0 | 0 | 0 | 0 |
| 1 | `E4 73 F3` | Held vibrato, speed 7 | 5 | 5 | 5 | 5 |
| 2 | `E5 38 F3` | Return to arpeggio | 5 | 0 | 0 | 40 |
| 3 | `E5 49 F3` | Repeat on held note | 4 | 5 | 0 | 4 |
| 4 | `E5 38 24` | New note, same instrument | 3 | 0 | 0 | 0 |

On GB the shared phase advances from 5 to 40 during vibrato. Row 2 plays
the upper note once before wrapping. Row 4 starts three semitones above
the NES root and on the GB root, so both sound near 524 Hz. At six ticks per row, row 2 starts
on the root on NES and eight semitones above it on GB.

Vibrato direction also differs. For `473` on the new note in row 9,
the first pitch change goes down about 20 cents on NES and up about
21 cents on GB. Both timers increase by three. Check the resulting pitch
and slide rate when porting, even if the effect counters agree.

### Commands and channel support

Both players support compact instruments and volume, release, speed,
slides, portamento, vibrato, arpeggio and note cuts. Check the destination
player before copying any other command. A converter can emit an effect
that a player ignores.

| Feature | Porting rule |
| --- | --- |
| Panning and global volume (`$F4`–`$F7`) | GB only. Omit panning on NES and arrange level changes per channel. |
| Tremolo and pulse modulation (`$E7`, `$E9`) | The [GB handlers](https://github.com/khansen/gbdev/blob/869a3e1235b97a4c8674b103f2f39fb51f62d644/lib/gb/sound-engine.s#L1814-L1840) are stubs. Write explicit changes where possible. |
| Order list | Only `$FE` jumps are shared. Expand NES loops, transposition and speed commands for GB. Do not copy an NES `$FF` stop into a GB order list. |
| Channels | Both have two pulses and noise. Revoice triangle and wave parts and arrange a substitute for NES DMC samples on GB. |

### Smaller alternative for matching GB on new notes

A separate NES trial reset the position on each new note without a
reset on held effect commands. To reproduce it from 7b-1, insert
`sta mixer.tonals.effect.arpeggio.pos,x` immediately after the store
that clears `vibrato.pos` in `is_note` in [tonal.asm](tonal.asm). At that
point the accumulator is zero. In the original trial the change cost three bytes
and left two bytes before the Dire, Dire Docks samples.

The trial matched 7b-2's ordered APU register writes, sequencer state
and DMC events for all eleven songs. CPU cycle timing differed. Compared
with 7b-1, nine songs changed across 27,695 frames with different register
values. The original eleven songs alone cannot distinguish the two reset rules.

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

At that revision, Dire, Dire Docks had five bytes free before the samples at `$F600` under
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
