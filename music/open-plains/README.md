# Open Plains

Run `make` for `OpenPlains.nes` or `make nsf` for `OpenPlains.nsf`.
The ROM retains the Rambo title screen. One pass lasts 6,144 NTSC ticks
and plays through the last row. To hear the full ending in a
[custom Mixcart edition](../mixcart/README.md#create-a-custom-playlist),
set `TICKS_open-plains=6144` for Album and Shuffle.

The source is the original XM from the `rambo_open_plains` project.
The released `RamboOpenPlains.nes` has SHA-256
`098bebb7a81d18bce852311de614d08bd93c8d65ae0de53496b9547d7a9e0e16`.
All 44 DMC records and their complete sample ranges match the release.
Over two FCEUX loops, all 380 sample starts per loop matched. The only
differences in ordered register writes were pulse pitch effects.
