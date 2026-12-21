# 8-Bit or Not

Run `make` here to build `8BitOrNot.nes`, or `make nsf` for `8BitOrNot.nsf`.
Right, Left, Down and Up toggle pulse 1, pulse 2, triangle and noise in the
demo. The song is also in [NES Mixtape](../nes-compilation/).

## Reconstruction

The original tracker file could not be located. [song.xm](song.xm) was
reconstructed from the five order lists and 44 channel patterns in the
released ROM. Expanding the order loops and combining matching columns
gives 15 XM patterns at 20 order positions. The first four channels play
the instruments. Channel five changes speed, including the alternating
nine- and five-tick rows. No DMC samples are triggered. The last three
tracker channels are empty.

The instrument numbers, names, redundant tracker commands and 129 BPM
preview tempo are reconstruction choices. The tracker samples come from
[Melting Pot of Songs](../melting-pot-of-songs/) and
[Bob-Omb Battlefield](../bob-omb-battlefield/). The NES instruments and
envelopes in [song.asm](song.asm) were translated from the ROM. Its CHR
data, four lines of text and palette are preserved.

## Checks

Re-converting the XM with [xm2nes 1.0.1](https://github.com/khansen/xm2nes/commit/7af191d0ab0a83742e216901ed7604370651e08d)
and the channel list and map from the Makefile reproduced all 5,368 bytes
of the encoded patterns, pointer table, track headers and orders. To
repeat the comparison, assemble the old converter's output at `$C0AE`
with `song_instrument_table` at `$C000`. Compare `$C0AE–$D5A5` inclusive.
The normal build uses the current converter and the shared engine.

| SHA-256 | Data |
|---|---|
| `4d3335650ce47d1c3e252770e08df0c25c122bdab4f97d20a5466057a7f8d65b` | Original iNES file |
| `80ca418cd9ae101a825ae862a5beaac9bcef3f401db42468ec7afa12a4f8e89c` | Recovered song bytes at file offsets `$BE–$15B5` |

In NTSC FCEUX both versions loop after 7,636 ticks. The first music
update is on frame 7 in the original and frame 38 in this demo, including
the shared 30-frame boot delay. After alignment, order, row, tick and
speed matched throughout the first pass. Before the volume adjustment,
the only APU write differences were low pulse period bytes
(`$4002` or `$4006` on 1,213 ticks) with the modern pitch effects.
These include 13 places where the original
cut pulse 1 immediately. Six of those also cut pulse 2. The current
player honors `EC3` by cutting three ticks into the row.

## Mixtape levels

The demo, NSF and Mixtape share a louder mix. Both pulses peak at 12
instead of 8. The swell still rises for 16 ticks, holds for 8 and decays
to the same final level over 40 ticks. Noise attacks gain two volume
steps and rejoin the original decay. The triangle keeps its own envelope.

In a 7,794-frame FCEUX comparison against the reconstruction, only the
volume nibbles of `$4000`, `$4004` and `$400C` changed in the ordered writes.
Every zero volume stayed zero.

Album and Shuffle advance at tick 7,424. The last active note ends at
tick 7,384, leaving time for the sound to settle and about half a second
of quiet. Singles, the demo and the NSF keep the full loop.
