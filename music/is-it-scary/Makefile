.DELETE_ON_ERROR:

# the path to the directory that contains the shared source code
SHARED_NES_LIB = ../../lib/nes

# assembler (xasm) flags
AFLAGS = --debug -I$(SHARED_NES_LIB) -I. -DNO_SFX -DNO_JOYPAD1 $(EXTRA_AFLAGS)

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
	dmcdata.o

CHRS = font.bin moon.bin bat.bin packchr.chr

PROGRAM = IsItScary
NSF_TITLE = Is It Scary

# the name of the 16-byte iNES header binary file
HEADERFILE = header.bin

# the name of the linker script
SCRIPTFILE = link.s

# the name of the final binary (NES ROM)
BINFILE = $(PROGRAM).nes

$(BINFILE): $(OBJS) $(SCRIPTFILE) $(CHRS) header.bin
	$(XLNK) $(SCRIPTFILE)
	$(SOUND_STAMP_CMD)

include $(SHARED_NES_LIB)/sound.mk

main.o: main.asm song.tbl packnam.dat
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

dmcdata.o: dmcdata.asm adjusted_quiet_x2.dmc clap.dmc Kirby_$$FE80.dmc
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

packch%.chr packch%.nam: ghosts.chr
	packchr --null-tile=0 --nametable-base=56 $<

packnam.dat: packchr.nam
	packnam --width=24 --vram-address=0x2024 $<

CLEAN_EXTRA_OUTPUTS = packchr.chr packchr.nam packnam.dat

.PHONY: clean

clean:
	-rm -f $(BINFILE) $(OBJS) song.inc $(CLEAN_EXTRA_OUTPUTS) $(SOUND_FLAGS_FILE) $(NSF_CLEAN_FILES)

play: $(BINFILE)
	fceux $(BINFILE)
