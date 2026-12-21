# NES development

## How to build the projects

- Install XORcyst (6502 assembler and linker): https://github.com/khansen/xorcyst
- Install `xm2nes`: https://github.com/khansen/xm2nes
- For Is It Scary ROM builds, install [packchr](https://github.com/khansen/packchr) and [packnam](https://github.com/khansen/packnam)
- For NSF builds (`make nsf`), install Python 3
- In a project folder (e.g., `music/welcome-to-paradise/`), run `make` for the NES ROM (`$(PROGRAM).nes`) or `make nsf` for a standalone looping NTSC NSF v1 file (`$(PROGRAM).nsf`). For the six NSF-only projects (`deadlock`, `double-dragon-ii-vs-f1`, `inferiority-complex`, `satellite-one`, `save-your-tears`, `super-mario-land-ending`), both `make` and `make nsf` build `$(PROGRAM).nsf`.

## Tear Rescue

Build the [game](games/tear-rescue/) with `make -C games/tear-rescue`.
Its level music is the same [Save Your Tears](music/save-your-tears/)
arrangement used by the standalone NSF and NES Mixtape.

## MMC3 music compilation

Run `make -C music/nes-compilation` and open
`music/nes-compilation/build/NesCompilation.nes` in an NTSC MMC3 emulator.
Choose Album, Shuffle or Singles with the D-pad and A. Press Start during
playback to pause, change tracks or return to the menu.
The [compilation guide](music/nes-compilation/README.md) covers smaller
editions, playback checks and the five channel controls.
Use `make -C music/nes-compilation duration-report` to see the track lengths
or `make -C music/nes-compilation size-report` to check bank usage.

## Continuous integration

[CI](.github/workflows/ci.yml) builds pinned [development tools](scripts/ci/build-tools.sh),
regenerates all 64 song includes across the 62 music projects, builds all 56 ROMs and 62 NSFs, packs and verifies the MMC3 catalog,
and checks NSF headers, metadata and build hygiene on Ubuntu and macOS. Ubuntu also runs the
[sound engine and playback checks](lib/nes/sound/README.md#ci-playback-reference)
for both ROMs and NSFs (including the six standalone NSF-only pieces) under FCEUX.
Manually starting the workflow also runs the [full compilation checks](music/nes-compilation/README.md#emulator-verification)
on Ubuntu, including a complete Album playthrough and alternate editions.

## Video recordings

To see the projects in action, visit https://www.youtube.com/notube4me

## Articles

- [The process of porting an NES sound engine to Game Boy](https://github.com/khansen/gbdev/blob/master/articles/porting-nes-sound-engine/index.md)
- [Porting a Game Boy sound engine to Game Boy Advance](https://github.com/khansen/gbdev/blob/master/articles/porting-gameboy-sound-engine/index.md)
- [Implementing an audio mixer for Game Boy Advance](https://github.com/khansen/gbdev/blob/master/articles/implementing-gba-sound-mixer/index.md)

## A selection of useful resources

- https://www.nesdev.org
- https://16-bits.org/ft2.php: FastTracker II clone
- https://openmpt.org: OpenMPT is a powerful audio application that makes writing music fun, easy and efficient
