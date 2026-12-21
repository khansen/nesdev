# Shared NES common library build fragment (included by lib/nes/sound.mk).
#
# Expected variables from including project Makefile:
#   SHARED_NES_LIB  - path to lib/nes (e.g. ../../lib/nes)
#   AFLAGS          - assembler flags (must include -I$(SHARED_NES_LIB) first)
#   XASM            - assembler invocation (xasm $(AFLAGS))

ifndef _NES_COMMON_MK
_NES_COMMON_MK := 1

SHARED_COMMON_DIR := $(SHARED_NES_LIB)/common

# Prevent stale project-local common headers from shadowing lib/nes/common.
ifneq ($(strip $(BASESRCDIR)),)
ifneq ($(wildcard $(BASESRCDIR)/common),)
$(error Local $(BASESRCDIR)/common directory would shadow $(SHARED_COMMON_DIR); remove it)
endif
endif
ifneq ($(wildcard src/common),)
$(error Local src/common directory would shadow $(SHARED_COMMON_DIR); remove it)
endif
ifneq ($(wildcard common),)
$(error Local ./common directory would shadow $(SHARED_COMMON_DIR); remove it)
endif

COMMON_HDRS := \
    $(SHARED_COMMON_DIR)/dimension.h \
    $(SHARED_COMMON_DIR)/fixedpoint.h \
    $(SHARED_COMMON_DIR)/int16.h \
    $(SHARED_COMMON_DIR)/joypad.h \
    $(SHARED_COMMON_DIR)/ldc.h \
    $(SHARED_COMMON_DIR)/palette.h \
    $(SHARED_COMMON_DIR)/point.h \
    $(SHARED_COMMON_DIR)/ppu.h \
    $(SHARED_COMMON_DIR)/ppubuffer.h \
    $(SHARED_COMMON_DIR)/progbuf.h \
    $(SHARED_COMMON_DIR)/ptr.h \
    $(SHARED_COMMON_DIR)/sprite.h \
    $(SHARED_COMMON_DIR)/tablecall.h

bitmasktable.o: $(SHARED_COMMON_DIR)/bitmasktable.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

clearram.o: $(SHARED_COMMON_DIR)/clearram.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

irq.o: $(SHARED_COMMON_DIR)/irq.asm $(SHARED_COMMON_DIR)/ptr.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

joypad.o: $(SHARED_COMMON_DIR)/joypad.asm $(SHARED_COMMON_DIR)/joypad.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

nmi.o: $(SHARED_COMMON_DIR)/nmi.asm $(SHARED_COMMON_DIR)/joypad.h $(SHARED_COMMON_DIR)/ppu.h $(SHARED_COMMON_DIR)/sprite.h
	$(XASM) $(ROM_DELAY_FLAG) $< -o $@
	$(SOUND_STAMP_CMD)

palette.o: $(SHARED_COMMON_DIR)/palette.asm $(SHARED_COMMON_DIR)/ptr.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

ppu.o: $(SHARED_COMMON_DIR)/ppu.asm $(SHARED_COMMON_DIR)/ppu.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

ppubuffer.o: $(SHARED_COMMON_DIR)/ppubuffer.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

ppuwrite.o: $(SHARED_COMMON_DIR)/ppuwrite.asm $(SHARED_COMMON_DIR)/ppu.h $(SHARED_COMMON_DIR)/ppubuffer.h $(SHARED_COMMON_DIR)/ptr.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

progbuf.o: $(SHARED_COMMON_DIR)/progbuf.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

reset.o: $(SHARED_COMMON_DIR)/reset.asm $(SHARED_COMMON_DIR)/progbuf.h $(SHARED_COMMON_DIR)/ppu.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

sprite.o: $(SHARED_COMMON_DIR)/sprite.asm $(SHARED_COMMON_DIR)/sprite.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

tablecall.o: $(SHARED_COMMON_DIR)/tablecall.asm $(SHARED_COMMON_DIR)/ptr.h
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

vectors.o: $(SHARED_COMMON_DIR)/vectors.asm
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

ifneq ($(filter main.o,$(OBJS)),)
main.o: $(COMMON_HDRS)
endif

endif
