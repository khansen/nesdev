# My Baby Just Cares for Wii

Run `make` to build `MyBabyJustCaresForWii.nes` or `make nsf` to build
`MyBabyJustCaresForWii.nsf`. The original April 2023 title screen and
graphics accompany the ROM.

The fifth XM channel sets the swing for all five tracks. Keep it enabled
when converting the song even though it never triggers a DMC sample.
The four opening rows of pattern 6 contained only tempo commands. The
first musical row repeats the opening speed, so the ROM's standard
30-frame delay replaces the original rest. The NSF starts immediately.
One loop takes 11,200 NTSC ticks.

The original `MyBabyJustCaresForWii.nes` has SHA-256
`8449239390e56e7d0c8d0c0cbe066e953740ad1aa0fae99c166db62446650beb`.
In two FCEUX loops, the aligned register traces differed only in pulse
pitch effects and a silent pulse 2 timer initialization on the first tick.
