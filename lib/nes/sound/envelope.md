# Volume envelopes

The first two bytes of an eight-byte tonal instrument point to its
volume envelope (low byte first). The song's assembly source defines
these bytes and the envelope data. For example, instrument 10 in
[Wishmaster](../../../music/wishmaster/song.asm) points to `env6`.

```asm
env6:
db $F0
db $00,$F0,$01
db $18,$00,$00
db $FF,$FF
```

This gives one tick at full volume, then a decay of `$18` per tick.
With full channel and master volume, the first few pulse levels are

| Tick from note start | Envelope volume | Pulse level | What happened |
| ---: | ---: | ---: | --- |
| 0 | `$F0` | 15 | The first point is already at its destination. Hold for one tick. |
| 1 | `$D8` | 13 | The hold expires. The second point takes its first step. |
| 2 | `$C0` | 12 | Subtract another `$18`. |
| 3 | `$A8` | 10 | Keep the low nibble for the next step. |
| 10 | `$00` | 0 | Reach zero and stop in the same tick. |

Removing the first point would put `$D8` on tick 0.

## Byte format

| Bytes | Meaning |
| --- | --- |
| `start` | Initial volume at byte offset 0. Use `$00` for silence and `$F0` for full volume. |
| `step, destination, hold` | One point. The first starts at byte offset 1, the second at 4, then 7, and so on. |
| `$FF, $FF` | Stop processing. The last volume stays in effect. End at zero for silence. |
| `$FF, offset` | Jump to the step byte at this offset from the start of the envelope. Keep the current volume. |

The [player](envelope.asm) uses a one-byte offset. Keep the data within
256 bytes and point loops at complete triples. In particular, `$FF,$01`
repeats the first point, skipping the initial volume byte.

## Timing

[Each unpaused update](sound.asm) processes pattern commands before the
[mixer](mixer.asm) advances the envelopes. A new note, including a
portamento target, restarts the envelope. Selecting an instrument alone
changes the data pointer without restarting the envelope.

A newly loaded point takes its first step **in the same tick**. The
unsigned step moves the volume toward the destination, clamping there
even if the arithmetic would wrap. Use step zero only when the volume
already equals the destination. Otherwise the point never finishes.

When the volume reaches the destination, the hold byte controls what
happens next.

| Hold | Timing |
| --- | --- |
| `$00` | Read and process the next point immediately. The mixer can skip the intermediate level entirely. |
| `$01`–`$FE` | Keep the destination for this many ticks, counting the tick that reached it. Process the next point when the counter reaches zero. |
| `$FF` | Sustain until release or a new note. |

Avoid loops that can run forever within a single tick. In
[Bob-Omb Battlefield](../../../music/bob-omb-battlefield/song.asm),
`env12` safely loops two zero-hold points because both ramps take multiple
ticks. Its first five levels are `$A0, $50, $60, $B0, $A0`. On tick 2 it
reaches `$10` and immediately rises to `$60`.

### Release and output

The [release command](tonal.asm) (`$F1`) sets the current hold to 1.
During sustain the next point starts on that very update. During a ramp
the volume continues toward its destination and holds there for one
tick. Loop markers remain active. For example, releasing
[Live and Learn](../../../music/live-and-learn/song.asm) `env0` from
its indefinite `$F0` sustain gives `$70` on the release tick and `$00`
on the next.

The mixer takes the high nibble of the envelope volume and applies the
[volume table](volumetable.asm) twice, first for channel volume (`$Dx`)
and then for master volume. The pulses and noise use the resulting
four-bit level. On the triangle, zero writes `$00` to `$4008` and any
nonzero level writes `$FF`. DMC playback has no tonal envelope.

## Game Boy compatibility

The [shared Game Boy player](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L1813-L1969)
uses the same point format, immediate first step, holds, loops and
[release rule](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/sound-engine.s#L1250-L1256).
Some older GB players waited a tick before stepping. The
[GB migration notes](https://github.com/khansen/gbdev/blob/77764947018835439d2d188ae957f272e302e42d/lib/gb/README.md#envelope-timing-cleanup)
explain the extra one-tick points in some arrangements. Preserve those
points when porting the timing. Compare raw volumes per tick before
comparing channel output, since the hardware renders them differently.

## Regression test

Run `python3 lib/nes/sound/tools/test_effects.py` from the repository
root with the [verification tools](README.md#prerequisites) installed.
The [envelope test](tools/test_effects.py) plays a 16-row pattern in
FCEUX on all four tonal channels. It checks the raw volume, phase,
next byte offset, hold counter and APU writes on every tick, including
the extra tick on every fourth row with `SOUND_TICK_BIAS`.
