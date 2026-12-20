.DELETE_ON_ERROR:

BASESRCDIR = ./src
SHARED_NES_LIB = ../../lib/nes

AFLAGS = --debug -I$(SHARED_NES_LIB) -I. -I$(BASESRCDIR) -DNO_SFX $(EXTRA_AFLAGS)
LFLAGS =

XASM = xasm $(AFLAGS)
XLNK = xlnk $(LFLAGS)

COMMON_OBJS = \
    progbuf.o \
    attribtable.o \
    nametable.o \
    renderer.o \
    scroller.o \
    palette.o \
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
    main.o \
    songtable.o \
    song.o \
    dmcdata.o

PROGRAM = Somebody
NSF_TITLE = Somebody (Dagny)

HEADERFILE = header.bin
CHRFILE = graphics.chr
SCRIPTFILE = link.s
BINFILE = $(PROGRAM).nes

$(BINFILE): $(OBJS) $(SCRIPTFILE) $(CHRFILE) $(HEADERFILE)
	$(XLNK) $(SCRIPTFILE)
	$(SOUND_STAMP_CMD)

include $(SHARED_NES_LIB)/sound.mk

attribtable.o: $(BASESRCDIR)/scroller/attribtable.asm $(BASESRCDIR)/scroller/renderer.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

nametable.o: $(BASESRCDIR)/scroller/nametable.asm $(BASESRCDIR)/scroller/renderer.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

renderer.o: $(BASESRCDIR)/scroller/renderer.asm $(BASESRCDIR)/scroller/renderer.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

scroller.o: $(BASESRCDIR)/scroller/scroller.asm $(BASESRCDIR)/scroller/scroller.h $(BASESRCDIR)/scroller/renderer.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

progbuf.o: $(BASESRCDIR)/common/progbuf.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

palette.o: $(BASESRCDIR)/common/palette.asm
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

main.o: main.asm map.tbl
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

dmcdata.o: dmcdata.asm sample2.inc sample3.inc
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

.PHONY: clean

clean:
	-rm -f $(BINFILE) $(OBJS) song.inc $(SOUND_FLAGS_FILE) $(NSF_CLEAN_FILES)

play: $(BINFILE)
	fceux $(BINFILE)
