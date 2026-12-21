# I Like It Mega Man Style

Run `make` or `make nsf` here to build `ILikeItMegaManStyle.nsf`. The
12 orders of 64 rows play at seven NTSC ticks per row. A loop lasts
5,376 ticks (about 89 seconds). There is no separate demo ROM.

Edit [song.xm](song.xm) and run `make -B song.inc` to regenerate the
shared player's pattern data. The first five channels are pulse 1,
pulse 2, triangle, noise and DMC. The [instrument map](instruments.map)
sets the transpositions. [song.asm](song.asm) defines the NES envelopes.

## Reconstruction

The note and effect data came from the released `ILikeItMegaManStyle.nes`
(SHA-256 `9c7267460fac5d8fd691d24369fea55090f884b7d3d6b51b2f117600636aaefa`).
The XM uses tracker instruments from the related Eh, Eh project. The ROM
preserves the NES commands but leaves some tracker choices ambiguous,
including the pitch used to audition a drum sample.

With the historical converter, the reconstructed XM reproduces all 2,614
bytes of patterns, pointers, song header and orders at `$808D–$8AC2`.
This project uses the current converter and shared engine. In two loops
of NTSC FCEUX playback, differences in ordered APU writes were confined
to pulse timers during pitch effects. The volume and duty changes,
triangle, noise and all 206 DMC starts per loop matched the ROM.

The sample files contain exactly what the ROM played. The kick spans
`$FB00–$FC80` (385 bytes). The snare spans `$FD00–$FF00` (513 bytes),
including the 16 bytes before the original snare data at `$FD10`.
Keep this prefix when relocating the samples.

## Custom Mixcart editions

To include the complete loop in a [custom playlist](../mixcart/README.md#create-a-custom-playlist),
use the project name `i-like-it-mega-man-style` and set
`TICKS_i-like-it-mega-man-style=5376` for Album and Shuffle.
