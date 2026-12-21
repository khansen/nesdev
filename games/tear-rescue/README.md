# Tear Rescue

Build with `make -C games/tear-rescue` from the repository root. Open
`games/tear-rescue/TearRescue.nes` in an NTSC NES emulator. Press Start
after the title scrolls in. Move with Left and Right, jump with A and
pause or resume with Start. Collect 90 tears before time runs out.

## Music

The level plays [Save Your Tears](../../music/save-your-tears/). The game
and standalone NSF assemble the same source into separate `song.o` files.
Editing the XM, instrument map or envelopes there updates both builds.
Run `make -C music/save-your-tears` to listen without game effects.

`cues.asm` defines the cue IDs, the title, victory and game-over instruments,
and five disabled tracks for the silent cue. Only the three local XMs
and `sfxdata.asm` supply game-specific music and effects. Regenerate
the tracked cue includes with `make -B title.inc fanfare.inc death.inc`
in this directory.

This port uses the shared sound engine and the original July 2022 game
graphics and arrangements. The original and current level music loop
after 14,336 ticks. Pitch modulation and volume slides use the current
engine's behavior. The title uses the fifth track for speed changes.

## Checking playback

After building, run `python3 games/tear-rescue/test_game.py` with FCEUX
available. The test drives the title and level, triggers victory and a
last-life timeout, and checks pause and resume. A separate boot selects
the level music without gameplay effects and compares the ordered APU
writes through the loop with the standalone NSF reference.
