.DELETE_ON_ERROR:

SHARED_NES_LIB = ../../lib/nes
THEME_DIR = ../../music/save-your-tears
AFLAGS = --debug -I$(SHARED_NES_LIB) -I. -DNO_JOYPAD1 $(EXTRA_AFLAGS)
XASM = xasm $(AFLAGS)
XLNK = xlnk $(LFLAGS)
NO_NSF = 1
ROM_START_DELAY = 0

COMMON_OBJS = progbuf.o palette.o bitmasktable.o sprite.o tablecall.o ppu.o \
              ppuwrite.o ppubuffer.o joypad.o irq.o nmi.o reset.o vectors.o
SOUND_OBJS = periodtable.o volumetable.o envelope.o effect.o tonal.o dmc.o \
             mixer.o sequencer.o sfx.o sound.o
OBJS = $(COMMON_OBJS) $(SOUND_OBJS) main.o song.o cues.o sfxdata.o
CUES = title.inc fanfare.inc death.inc
BINFILE = TearRescue.nes

$(BINFILE): $(OBJS) link.s header.bin song.chr
	$(XLNK) link.s
	$(SOUND_STAMP_CMD)

include $(SHARED_NES_LIB)/sound.mk
include $(THEME_DIR)/theme.mk

main.o: main.asm song.tbl title.dat
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

sfxdata.o: sfxdata.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

cues.o: cues.asm $(CUES) $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

$(CUES): %.inc: %.xm $(THEME_DIR)/instruments.map Makefile
	@set -e; tmp="$@.tmp.$$$$"; trap 'rm -f "$$tmp"' 0; trap 'exit 1' 1 2 15; \
	xm2nes --label-prefix=$* --instruments-map=$(THEME_DIR)/instruments.map $< > "$$tmp"; \
	mv -f "$$tmp" "$@"

.PHONY: clean play
clean: clean-build
	-rm -f $(CUES)

play: $(BINFILE)
	fceux $<
