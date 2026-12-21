# Moon Magic

Run `make` for `MoonMagic.nes` or `make nsf` for `MoonMagic.nsf`.

The ROM uses the original animation, graphics and timers. It starts the
music with the animation (`ROM_START_DELAY = 0`). The intro runs once.
After 3,648 ticks the song returns to order 4 and repeats the final
2,496 ticks. The NSF uses the same arrangement.

## Editing the music

`song.xm` comes from the later NSF project. The original demo ROM is
the reference for the instruments, envelopes, animation and loop.

- The first five XM channels feed `xm2nes`. The demo's loop skips four
  intro orders on every track. The Makefile adjusts the five generated
  loop targets because `xm2nes` always jumps to the start of each track.
  If you change the ten-order structure, check the jumps and update
  `loop_order` in the project registry if the intro length changes.
- The port clears nine vibrato memory commands (`400`) that would reuse
  a slide parameter or start a pattern with no depth in the shared player.
  These are pulse 1 in pattern 0, row 30, and pulse 2 in patterns 3 and 6,
  rows 0–3. Pattern, channel and row indices in the XM start at zero.
  The modern pitch table and effect timing give small pitch differences.
- The 42 pitched DMC records use five samples. Each explicitly includes
  its last fetched byte, which the original layout borrowed from the next
  sample or the table. The two unused drum entries have been omitted.
