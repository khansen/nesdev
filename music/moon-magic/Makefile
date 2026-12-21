.DELETE_ON_ERROR:

SHARED_NES_LIB = ../../lib/nes

AFLAGS = --debug -I$(SHARED_NES_LIB) -I. -DNO_SFX -DNO_JOYPAD1 $(EXTRA_AFLAGS)
LFLAGS =

XASM = xasm $(AFLAGS)
XLNK = xlnk $(LFLAGS)

COMMON_OBJS = \
    progbuf.o \
    bitmasktable.o \
    sprite.o \
    tablecall.o \
    joypad.o \
    ppu.o \
    ppuwrite.o \
    ppubuffer.o \
    irq.o \
    nmi.o \
    reset.o \
    vectors.o

SOUND_OBJS = \
    periodtable.o \
    volumetable.o \
    envelope.o \
    effect.o \
    tonal.o \
    dmc.o \
    mixer.o \
    sequencer.o \
    sound.o

OBJS = $(COMMON_OBJS) $(SOUND_OBJS) \
    palette.o fade.o timer.o \
    animator.o movement.o object.o \
    dmcdata.o \
    main.o \
    songtable.o \
    song.o

# The animation timers and the music start together.
ROM_START_DELAY = 0
PROGRAM = MoonMagic
NSF_TITLE = Moon Magic

HEADERFILE = header.bin
CHRFILE = graphics.chr
SCRIPTFILE = link.s
BINFILE = $(PROGRAM).nes

$(BINFILE): $(OBJS) $(SCRIPTFILE) $(CHRFILE) $(HEADERFILE)
	$(XLNK) $(SCRIPTFILE)
	$(SOUND_STAMP_CMD)

include $(SHARED_NES_LIB)/sound.mk

main.o: main.asm moon.tbl bg.dat $(SOUND_DEPS)
animator.o: animator.asm animator.h object.h $(COMMON_HDRS)
movement.o: movement.asm object.h bgcollision.h $(COMMON_HDRS)
object.o: object.asm object.h $(COMMON_HDRS)
fade.o: fade.asm $(SHARED_COMMON_DIR)/tablecall.h
timer.o: timer.asm

main.o animator.o movement.o object.o fade.o timer.o: %.o: %.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

song.o: song.asm song.inc
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

# The demo plays the first four orders only once. xm2nes emits one
# absolute jump per track to its start, after ten orders on each track.
song.inc: song.xm instruments.map Makefile
	@set -e; tmp="$@.tmp.$$$$"; trap 'rm -f "$$tmp" "$$tmp.raw"' 0; \
	xm2nes --channels=0,1,2,3,4 --instruments-map=instruments.map $< > "$$tmp.raw"; \
	awk -F, '/^song_song:$$/ { orders = 1 } \
	    orders && $$1 == ".db $$FE" { \
	        if (NF != 2 || $$2 !~ /^[0-9]+$$/ || $$2 != n * 12 || fields != 10) exit 1; \
	        $$2 += 4; ++n \
	    } { fields = NF; print } END { if (n != 5) exit 1 }' OFS=, "$$tmp.raw" > "$$tmp"; \
	mv -f "$$tmp" $@

.PHONY: clean

clean:
	-rm -f $(BINFILE) $(OBJS) song.inc $(SOUND_FLAGS_FILE) $(NSF_CLEAN_FILES)

play: $(BINFILE)
	fceux $(BINFILE)
