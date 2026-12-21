# Double Dragon II vs F1

Run `make` or `make nsf` here to build `DoubleDragonIIvsF1.nsf`.
The ten orders play for 3,840 NTSC ticks (about 64 seconds) before looping.

The XM, instrument map, song definition and generated include come from the
original demo. The standalone NSF uses the shared player. The same song
plays in [NES Mixtape](../nes-compilation/) without a separate demo ROM.

## Drum samples

The original demo stored a 304-byte bass drum at `$FB00` and the clap file
at `$FC30`. The NES DMC starts on 64-byte boundaries, so the second sample
actually played from `$FC00`. The files here contain the exact fetch ranges
from the released ROM.

- `bassdrum.dmc` contains the first 193 bytes of the original bass drum.
- `clap.dmc` contains the final 48 bytes of that drum followed by the first
  609 bytes of the original clap.

The 63 bytes of alignment padding after the first sample sit outside both
fetch ranges. Keep the prefix in the second file when relocating the samples.
