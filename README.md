# NES development

## How to build the projects

- Install XORcyst (6502 assembler and linker): https://github.com/khansen/xorcyst
- Install [xm2nes 7](https://github.com/khansen/xm2nes/releases/tag/v7.0.0).
- For Is It Scary ROM builds, install [packchr](https://github.com/khansen/packchr) and [packnam](https://github.com/khansen/packnam)
- For NSF builds (`make nsf`), install Python 3

In a standalone [music project](music/), run `make` to build the NES ROM
or `make nsf` to build the NSF. For NSF-only projects, both commands
build the NSF.

## Tear Rescue

Build the [game](games/tear-rescue/) with `make -C games/tear-rescue`.
Its level music is the same [Save Your Tears](music/save-your-tears/)
arrangement used by the standalone NSF and Mixcart.

## Mixcart

Run `make -C music/mixcart` and open
`music/mixcart/build/Mixcart.nes` in an NTSC MMC3 emulator.
Select or Up/Down moves between Album, Shuffle and Singles. Press A or
Start to confirm. Press Start during playback to pause, change tracks or
return to the menu.
The [Mixcart guide](music/mixcart/README.md#create-a-custom-playlist)
shows how to choose and order songs and save a custom ROM for a YouTube recording.
Use `make -C music/mixcart duration-report` to see the track lengths
or `make -C music/mixcart size-report` to check bank usage.

## Continuous integration

The [CI workflow](.github/workflows/ci.yml) checks builds and
[playback](lib/nes/sound/README.md#ci-playback-reference). Run it manually
for the [full Mixcart checks](music/mixcart/README.md#emulator-verification).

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
