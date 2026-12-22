# Shared NTSC NSF v1 build rules (included by lib/nes/sound.mk).
#
# Expected variables from the including project Makefile:
#   PROGRAM       - output stem (produces $(PROGRAM).nsf)
#   NSF_TITLE     - NSF title (printable ASCII, <= 31 bytes)
#   SCRIPTFILE    - project linker script (link.s)
#   OBJS          - project object list
#   SOUND_OBJS    - project sound object list
#   XASM          - assembler invocation
#   XLNK          - linker invocation
#
# Optional overrides:
#   NSF_ARTIST      - override the original artists from projects.json
#   NSF_COPYRIGHT   - copyright field (default: empty)
#   NSF_NTSC_PERIOD - NTSC PLAY period in microseconds (default: 16639)
#   NSF_PYTHON      - Python 3 interpreter (default: python3)

# An explicit override (including an empty string) bypasses the registry.
# Resolve the default in Python at link time, keeping make -n/-q read-only.
ifeq ($(origin NSF_ARTIST),undefined)
_NSF_ARTIST_MODE := registry
else
_NSF_ARTIST_MODE := override
endif
NSF_COPYRIGHT ?=
NSF_NTSC_PERIOD ?= 16639
NSF_PYTHON ?= python3

NSFFILE := $(PROGRAM).nsf

ifeq ($(strip $(BINFILE)),$(strip $(NSFFILE)))
$(error BINFILE must be empty for NSF-only projects; do not set BINFILE to $(NSFFILE))
endif
ifeq ($(strip $(BINFILE)),)
.DEFAULT_GOAL := $(NSFFILE)
endif
NSF_DRIVER_SRC := $(SHARED_SOUND_DIR)/nsf.asm
NSF_DRIVER_OBJ := nsf.o
NSF_HELPER := $(SHARED_SOUND_DIR)/tools/build_nsf.py
NSF_PROJECTS := $(SHARED_SOUND_DIR)/tools/projects.py
NSF_CREDITS := $(NSF_PROJECTS) $(SHARED_SOUND_DIR)/tools/projects.json
NSF_XOROBJ2 := $(SHARED_SOUND_DIR)/tools/xorobj2.py

NSF_SONG_OBJS := song.o $(filter song2.o,$(OBJS))
NSF_DMC_OBJS := $(filter dmcdata.o,$(OBJS))
NSF_OBJS := $(NSF_DRIVER_OBJ) $(NSF_SONG_OBJS) songtable.o bitmasktable.o tablecall.o $(SOUND_OBJS) $(NSF_DMC_OBJS)

NSF_STAMP_FILE := .$(NSFFILE).flags
NSF_CLEAN_FILES := \
    $(NSFFILE) \
    $(NSF_DRIVER_OBJ) \
    .$(NSF_DRIVER_OBJ).flags \
    .$(NSF_DRIVER_OBJ).flags.tmp \
    $(NSF_STAMP_FILE) \
    $(NSF_STAMP_FILE).tmp

_NSF_COMMA := ,
_NSF_LPAREN := (
_NSF_RPAREN := )
_NSF_ENC = $(subst $(_NSF_RPAREN),%29,$(subst $(_NSF_LPAREN),%28,$(subst $(_NSF_COMMA),%2C,$(subst |,%7C,$(subst %,%25,$(1))))))

# Per-target flag/metadata checks: read-only at parse time and isolated from
# $(BINFILE) so NSF-only option changes never force a ROM rebuild.
ifeq ($(filter clean clean-build,$(MAKECMDGOALS)),)
ifneq ($(strip $(shell cat .$(NSF_DRIVER_OBJ).flags 2>/dev/null)),$(SOUND_FLAGS_KEY))
$(NSF_DRIVER_OBJ): .sound_flags_force
$(NSFFILE): .sound_flags_force
endif

define _NSF_CHECK_OBJ_FLAGS
ifneq ($$(strip $$(shell cat .$(1).flags 2>/dev/null)),$$(SOUND_FLAGS_KEY))
$(NSFFILE): .sound_flags_force
endif
endef
$(foreach obj,$(filter-out $(NSF_DRIVER_OBJ),$(NSF_OBJS)),$(eval $(call _NSF_CHECK_OBJ_FLAGS,$(obj))))

# Make 3.81 can miss a registry edit in the same second as the last link.
# Compare the actual byline written by build_nsf.py, even when mtimes tie.
_NSF_STAMP_ARTIST := $(NSF_ARTIST)
ifeq ($(_NSF_ARTIST_MODE),registry)
ifneq ($(wildcard $(NSF_STAMP_FILE)),)
_NSF_STAMP_ARTIST := $(shell $(NSF_PYTHON) $(NSF_PROJECTS))
endif
endif
NSF_STAMP_KEY := v3|$(call _NSF_ENC,$(NSF_TITLE))|$(_NSF_ARTIST_MODE)|$(call _NSF_ENC,$(_NSF_STAMP_ARTIST))|$(call _NSF_ENC,$(NSF_COPYRIGHT))|$(call _NSF_ENC,$(NSF_NTSC_PERIOD))|$(call _NSF_ENC,$(SOUND_XASM_KEY))|$(call _NSF_ENC,$(XLNK))|end
ifneq ($(shell cat $(NSF_STAMP_FILE) 2>/dev/null),$(NSF_STAMP_KEY))
$(NSFFILE): .sound_flags_force
endif
endif

.PHONY: nsf
nsf: $(NSFFILE)

$(NSF_DRIVER_OBJ): $(NSF_DRIVER_SRC) $(SOUND_DEPS) $(SOUND_SWITCH_INC)
	$(XASM) $< -o $@
	$(SOUND_STAMP_CMD)

$(NSFFILE): export NSF_TITLE := $(NSF_TITLE)
$(NSFFILE): export NSF_ARTIST := $(NSF_ARTIST)
$(NSFFILE): export NSF_COPYRIGHT := $(NSF_COPYRIGHT)
$(NSFFILE): export NSF_NTSC_PERIOD := $(NSF_NTSC_PERIOD)
$(NSFFILE): export NSF_XASM := $(SOUND_XASM_KEY)
$(NSFFILE): export NSF_XLNK := $(XLNK)

$(NSFFILE): $(NSF_OBJS) $(SCRIPTFILE) Makefile $(SHARED_NES_LIB)/common.mk $(SHARED_NES_LIB)/sound.mk $(SHARED_NES_LIB)/nsf.mk $(NSF_HELPER) $(NSF_XOROBJ2) $(NSF_CREDITS)
	$(NSF_PYTHON) $(NSF_HELPER) --artist-mode $(_NSF_ARTIST_MODE) --link-script $(SCRIPTFILE) --output $@ --stamp $(NSF_STAMP_FILE) --objects $(NSF_OBJS)
