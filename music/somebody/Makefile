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

attribtable.o: $(BASESRCDIR)/scroller/attribtable.asm $(BASESRCDIR)/scroller/renderer.h $(COMMON_HDRS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

nametable.o: $(BASESRCDIR)/scroller/nametable.asm $(BASESRCDIR)/scroller/renderer.h $(COMMON_HDRS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

renderer.o: $(BASESRCDIR)/scroller/renderer.asm $(BASESRCDIR)/scroller/renderer.h $(COMMON_HDRS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

scroller.o: $(BASESRCDIR)/scroller/scroller.asm $(BASESRCDIR)/scroller/scroller.h $(BASESRCDIR)/scroller/renderer.h $(COMMON_HDRS)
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
