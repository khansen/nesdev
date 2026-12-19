.DELETE_ON_ERROR:

# the path to the directory that contains the shared source code
BASESRCDIR = ./src
SHARED_NES_LIB = ../../lib/nes

# assembler (xasm) flags
AFLAGS = --debug -I$(SHARED_NES_LIB) -I. -I$(BASESRCDIR) -DNO_SFX -DNO_SPEED_ADJUSTMENT -DSONG1_END_ORDER=45 -DSONG2_END_ORDER=39 $(EXTRA_AFLAGS)

# linker (xlnk) flags
LFLAGS = 

# command to invoke assembler
XASM = xasm $(AFLAGS)

# command to invoke linker
XLNK = xlnk $(LFLAGS)

COMMON_OBJS = \
    progbuf.o \
    bitmasktable.o \
    sprite.o \
    tablecall.o \
    joypad.o \
    palette.o \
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
    main.o \
    songtable.o \
    song.o \
	song2.o \
	dmcdata.o

CHRS = font.bin flag.bin logo.bin

PROGRAM = Wishmaster
NSF_TITLE = Wishmaster

# the name of the 16-byte iNES header binary file
HEADERFILE = header.bin

# the name of the linker script
SCRIPTFILE = link.s

# the name of the final binary (NES ROM)
BINFILE = $(PROGRAM).nes

$(BINFILE): $(OBJS) $(SCRIPTFILE) $(CHRS)
	$(XLNK) $(SCRIPTFILE)
	$(SOUND_STAMP_CMD)

include $(SHARED_NES_LIB)/sound.mk

progbuf.o: $(BASESRCDIR)/common/progbuf.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

bitmasktable.o: $(BASESRCDIR)/common/bitmasktable.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

sprite.o: $(BASESRCDIR)/common/sprite.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

tablecall.o: $(BASESRCDIR)/common/tablecall.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

joypad.o: $(BASESRCDIR)/common/joypad.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

palette.o: $(BASESRCDIR)/common/palette.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

ppu.o: $(BASESRCDIR)/common/ppu.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

ppuwrite.o: $(BASESRCDIR)/common/ppuwrite.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

ppubuffer.o: $(BASESRCDIR)/common/ppubuffer.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

irq.o: $(BASESRCDIR)/common/irq.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

nmi.o: $(BASESRCDIR)/common/nmi.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

reset.o: $(BASESRCDIR)/common/reset.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

vectors.o: $(BASESRCDIR)/common/vectors.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

main.o: main.asm song.tbl logo.dat
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

songtable.o: songtable.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

song.o: song.asm song.inc
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

song.inc: song.xm instruments.map
	@echo "xm2nes --channels=0,1,2,3,4 --instruments-map=instruments.map $< > $@"
	@tmp="$@.tmp.$$$$"; rm -f "$$tmp"; \
	if xm2nes --channels=0,1,2,3,4 --instruments-map=instruments.map $< > "$$tmp"; then mv -f "$$tmp" $@; else rm -f "$$tmp"; exit 1; fi

song2.o: song2.asm song2.inc
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

song2.inc: song2.xm instruments.map
	@echo "xm2nes --channels=0,1,2,3,4 --instruments-map=instruments.map $< > $@"
	@tmp="$@.tmp.$$$$"; rm -f "$$tmp"; \
	if xm2nes --channels=0,1,2,3,4 --instruments-map=instruments.map $< > "$$tmp"; then mv -f "$$tmp" $@; else rm -f "$$tmp"; exit 1; fi

dmcdata.o: dmcdata.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

.PHONY: clean

clean:
	-rm -f $(BINFILE) $(OBJS) song.inc song2.inc $(SOUND_FLAGS_FILE) $(NSF_CLEAN_FILES)

play: $(BINFILE)
	fceux $(BINFILE)
