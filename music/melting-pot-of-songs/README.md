# Melting Pot of Songs

This is the first medley, released on September 9, 2011. Open [song.xm](song.xm)
in a tracker to edit it. Run `make` here for the NES demo or `make nsf` for a
looping NSF. NES Mixtape lists it as **Melting Pot of Songs I**, immediately
before [Part II](../melting-pot-of-songs-2/).

## What was recovered

The original XM was missing. The 2011 ROM provided the five channel orders,
64 channel patterns, instrument settings, envelopes and two DMC samples.
Combining the channels gave 25 tracker patterns over 34 order positions.
Positions 25 and 26 have 96 rows each. The others have 64.

The first five XM channels drive pulse 1, pulse 2, triangle, noise and DMC.
The remaining three are empty. The tracker preview uses the instrument
slots and samples from [Levva Livet](../levva-livet/song.xm). Instrument
names, redundant cell commands and preview tempo are reconstruction choices.
Speed 3 gives four NES ticks per row. The XM uses 113 BPM to approximate
NTSC playback in a tracker. The NES uses [song.asm](song.asm) for instruments
and [dmcdata.asm](dmcdata.asm) for the original drum samples.

## Verification

Converting this XM with [xm2nes 1.0.1](https://github.com/khansen/xm2nes/commit/7af191d0ab0a83742e216901ed7604370651e08d)
and the included map reproduced all 7,098 bytes at CPU addresses
`$80AE–$9C67` when linked at the original addresses. This covers the pattern
streams, pointer table, track headers and orders. To repeat the comparison,
use the Makefile's channel list and instrument map with that converter.
Place `song_instrument_table` at `$8000`, emit 174 zero bytes for the old
instrument and envelope area, then include the generated data at `$80AE`.
Hash only the following 7,098 bytes. The normal build uses the current
converter and shared player.

| SHA-256 | Data |
| --- | --- |
| `28c6a950bcae218feddf195d6434411b1e00f7a2ae930eaf95064b39ca20751e` | 2011 iNES file |
| `0bffcb586e24ee5e09e7bd030e969a457397e626c7140101b068b7a5994454e8` | Recovered bytes at file offsets `$BE–$1C77` inclusive |

In NTSC FCEUX, both ROMs played 8,960 ticks before looping. The 263 bass
drums and 120 snares started on the same ticks. The current ROM starts
one frame later. After aligning the first drum hit, 972 ticks differed
in pitch registers during the first pass. The pulse differences occurred
during vibrato and portamento. On the triangle, `EC2` now cuts on tick 2
at row 59 of orders 30 and 34. The original held both notes to the next
row. Order positions here count from one and tracker rows count from zero.
