# Save Your Tears

Run `make` here to build `SaveYourTears.nsf`. The remix is also in
[NES Mixtape](../nes-compilation/) and is the level music in
[Tear Rescue](../../games/tear-rescue/).

Edit `song.xm` for the arrangement, `instruments.map` for the tracker
mapping and `song.asm` for NES instruments and envelopes. Regenerate the
tracked `song.inc` with `make -B song.inc`. Both the NSF and game use
`theme.mk` to build the same song in their own object directories.
The four tonal channels play 14,336 NTSC ticks per loop.
