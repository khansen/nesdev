# Shared NES sound engine build fragment.
#
# Expected variables from including project Makefile:
#   SHARED_NES_LIB  - path to lib/nes (e.g. ../../lib/nes)
#   BASESRCDIR      - path to project local src directory (optional)
#   AFLAGS          - assembler flags (must include -I$(SHARED_NES_LIB) first)
#   XASM            - assembler invocation (xasm $(AFLAGS))
#   COMMON_OBJS     - project common object list (optional)

SHARED_SOUND_DIR := $(SHARED_NES_LIB)/sound

include $(SHARED_NES_LIB)/common.mk

# Prevent stale project-local sound headers from shadowing lib/nes/sound.
ifneq ($(strip $(BASESRCDIR)),)
ifneq ($(wildcard $(BASESRCDIR)/sound),)
$(error Local $(BASESRCDIR)/sound directory would shadow $(SHARED_SOUND_DIR); remove it)
endif
endif
ifneq ($(wildcard src/sound),)
$(error Local src/sound directory would shadow $(SHARED_SOUND_DIR); remove it)
endif
ifneq ($(wildcard sound),)
$(error Local ./sound directory would shadow $(SHARED_SOUND_DIR); remove it)
endif
ifneq ($(wildcard songtable.asm),)
$(error Local songtable.asm would shadow $(SHARED_SOUND_DIR)/songtable.asm; remove it)
endif

SOUND_HDRS := \
    $(SHARED_SOUND_DIR)/apu.h \
    $(SHARED_SOUND_DIR)/effect.h \
    $(SHARED_SOUND_DIR)/envelope.h \
    $(SHARED_SOUND_DIR)/meter.h \
    $(SHARED_SOUND_DIR)/mixer.h \
    $(SHARED_SOUND_DIR)/sequencer.h \
    $(SHARED_SOUND_DIR)/sfx.h \
    $(SHARED_SOUND_DIR)/song-header.h \
    $(SHARED_SOUND_DIR)/sound.h \
    $(SHARED_SOUND_DIR)/square.h \
    $(SHARED_SOUND_DIR)/tonal.h \
    $(SHARED_SOUND_DIR)/track.h

SOUND_COMMON_HDRS := \
    $(SHARED_COMMON_DIR)/fixedpoint.h \
    $(SHARED_COMMON_DIR)/int16.h \
    $(SHARED_COMMON_DIR)/ldc.h \
    $(SHARED_COMMON_DIR)/ptr.h \
    $(SHARED_COMMON_DIR)/tablecall.h

# Derive the table layout from the linked objects, independently of playback
# thresholds. Only songtable.o needs the defines, but both links must track
# them even when songtable.o was rebuilt separately within the same second.
SONGTABLE_FLAGS :=
ifneq ($(filter song2.o,$(OBJS)),)
SONGTABLE_FLAGS += -DSONGTABLE_PART_TWO
endif
ifneq ($(filter dmcdata.o,$(OBJS)),)
SONGTABLE_FLAGS += -DSONGTABLE_HAS_DMC
endif

# Per-target flag stamps: read-only at parse time (so make -n / make -q have no
# side effects) and written only after each compile or link succeeds (so partial
# or failed builds can never mark unbuilt objects or the ROM as up to date).
SOUND_FLAGGED_OBJS := $(OBJS)
SOUND_XASM_KEY := $(XASM)$(if $(SONGTABLE_FLAGS), $(SONGTABLE_FLAGS))
SOUND_FLAGS_KEY := flags:$(strip $(SOUND_XASM_KEY))
SOUND_FLAGS_FILE := .sound_flags $(foreach f,$(SOUND_FLAGGED_OBJS) $(BINFILE),.$(f).flags .$(f).flags.tmp)
# Only standalone ROMs own a boot delay. Track the setting on nmi.o and
# the final ROM independently, even for a same-second partial rebuild.
ifneq ($(strip $(BINFILE)),)
ROM_START_DELAY ?= 30
ifneq ($(words $(ROM_START_DELAY)),1)
$(error ROM_START_DELAY must be a frame count from 0 to 255)
endif
ifeq ($(filter $(shell seq 0 255),$(ROM_START_DELAY)),)
$(error ROM_START_DELAY must be a frame count from 0 to 255)
endif
ifneq ($(ROM_START_DELAY),0)
ROM_DELAY_FLAG := -DROM_START_DELAY=$(ROM_START_DELAY)
endif
endif
sound_flags_for = $(strip $(SOUND_FLAGS_KEY) $(if $(filter nmi.o $(BINFILE),$(1)),$(ROM_DELAY_FLAG)))
SOUND_STAMP_CMD = @printf '%s\n' '$(call sound_flags_for,$@)' > .$@.flags.tmp && mv -f .$@.flags.tmp .$@.flags

.PHONY: .sound_flags_force

ifeq ($(filter clean clean-build,$(MAKECMDGOALS)),)
define _SOUND_CHECK_OBJ_FLAGS
ifneq ($$(strip $$(shell cat .$(1).flags 2>/dev/null)),$$(call sound_flags_for,$(1)))
$(1): .sound_flags_force
ifneq ($$(strip $$(BINFILE)),)
$$(BINFILE): .sound_flags_force
endif
endif
endef
$(foreach obj,$(SOUND_FLAGGED_OBJS),$(eval $(call _SOUND_CHECK_OBJ_FLAGS,$(obj))))

ifneq ($(strip $(BINFILE)),)
ifneq ($(strip $(shell cat .$(BINFILE).flags 2>/dev/null)),$(call sound_flags_for,$(BINFILE)))
$(BINFILE): .sound_flags_force
endif
endif
endif

SOUND_DEPS := $(SOUND_HDRS) $(SOUND_COMMON_HDRS)

songtable.o: $(SHARED_SOUND_DIR)/songtable.asm $(SOUND_DEPS)
	$(XASM) $(SONGTABLE_FLAGS) $< -o $@
	$(SOUND_STAMP_CMD)

periodtable.o: $(SHARED_SOUND_DIR)/periodtable.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

volumetable.o: $(SHARED_SOUND_DIR)/volumetable.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

envelope.o: $(SHARED_SOUND_DIR)/envelope.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

effect.o: $(SHARED_SOUND_DIR)/effect.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

tonal.o: $(SHARED_SOUND_DIR)/tonal.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

dmc.o: $(SHARED_SOUND_DIR)/dmc.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

sfx.o: $(SHARED_SOUND_DIR)/sfx.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

sequencer.o: $(SHARED_SOUND_DIR)/sequencer.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

mixer.o: $(SHARED_SOUND_DIR)/mixer.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

sound.o: $(SHARED_SOUND_DIR)/sound.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

meter.o: $(SHARED_SOUND_DIR)/meter.asm $(SOUND_DEPS)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

SOUND_SWITCH_INC := $(SHARED_SOUND_DIR)/song-switch.inc

# Consumers that include shared sound headers.
ifneq ($(filter main.o,$(OBJS)),)
main.o: $(SOUND_HDRS) $(SOUND_SWITCH_INC)
endif

# Games link their own cue tables and have no standalone NSF target.
ifndef NO_NSF
include $(SHARED_NES_LIB)/nsf.mk
endif

# The local Makefiles add any .inc/.dmc/.bin prerequisites. Check the actual
# pad address before either linker runs, including for standalone NSFs.
# A failed same-second write may survive .DELETE_ON_ERROR. Stage the
# object and invalidate its success stamp before starting the assembler.
ifneq ($(filter dmcdata.o,$(OBJS)),)
DMC_CHECK := $(SHARED_SOUND_DIR)/tools/validate_dmc.py
dmcdata.o: dmcdata.asm $(SCRIPTFILE) $(DMC_CHECK) $(NSF_HELPER) $(NSF_XOROBJ2)
	@set -e; tmp=$$(mktemp .dmcdata.o.XXXXXX); \
	trap 'rm -f "$$tmp"' 0; \
	trap 'exit 1' 1 2 15; \
	rm -f .$@.flags; \
	$(XASM) $< -o "$$tmp"; \
	DMC_XASM='$(XASM)' $(NSF_PYTHON) $(DMC_CHECK) --object "$$tmp" --link-script $(SCRIPTFILE); \
	mv -f "$$tmp" $@
	$(SOUND_STAMP_CMD)
endif

# Remove only generated build products and per-target flag stamps (preserving song*.inc
# and any unrelated hidden files).
.PHONY: clean-build
clean-build:
	-rm -f $(BINFILE) $(OBJS) $(SOUND_FLAGS_FILE) $(NSF_CLEAN_FILES) $(CLEAN_EXTRA_OUTPUTS)
