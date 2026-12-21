.DELETE_ON_ERROR:

SHARED_NES_LIB = ../../lib/nes
AFLAGS = --debug -I$(SHARED_NES_LIB) -I. -DNO_SFX -DNO_DMC $(EXTRA_AFLAGS)
XASM = xasm $(AFLAGS)
XLNK = xlnk $(LFLAGS)

COMMON_OBJS = bitmasktable.o tablecall.o
SOUND_OBJS = periodtable.o volumetable.o envelope.o effect.o tonal.o \
             mixer.o sequencer.o sound.o
OBJS = $(COMMON_OBJS) $(SOUND_OBJS) songtable.o song.o

PROGRAM = SaveYourTears
NSF_TITLE = Save Your Tears
SCRIPTFILE = link.s

include $(SHARED_NES_LIB)/sound.mk
THEME_DIR = .
include theme.mk

.PHONY: clean play
clean:
	-rm -f $(OBJS) song.inc $(SOUND_FLAGS_FILE) $(NSF_CLEAN_FILES)

play: $(NSFFILE)
	fceux $(NSFFILE)
