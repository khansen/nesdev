# NES development

## How to build the projects

- Install XORcyst (6502 assembler and linker): https://github.com/khansen/xorcyst
- Install `xm2nes`: https://github.com/khansen/xm2nes
- For Is It Scary ROM builds, install [packchr](https://github.com/khansen/packchr) and [packnam](https://github.com/khansen/packnam)
- For NSF builds (`make nsf`), install Python 3
- In a project folder (e.g., `music/welcome-to-paradise/`), run `make` for the NES ROM (`$(PROGRAM).nes`) or `make nsf` for a standalone looping NTSC NSF v1 file (`$(PROGRAM).nsf`)

## Continuous integration

[CI](.github/workflows/ci.yml) builds pinned [development tools](scripts/ci/build-tools.sh),
regenerates all eleven song includes, builds all nine ROMs and nine NSFs, and checks
NSF headers, metadata and build hygiene on Ubuntu and macOS. Ubuntu also runs the
[sound engine and playback checks](lib/nes/sound/README.md#ci-playback-reference)
for both ROMs and NSFs under FCEUX.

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
