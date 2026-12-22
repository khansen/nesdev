include songs.mk
# Read optional playlist settings before collecting the per-song overrides.
ifdef MIXCART_SETTINGS
include $(MIXCART_SETTINGS)
endif

PYTHON ?= python3
# Extra silent frames only when Album or Shuffle advances automatically.
AUTO_GAP_FRAMES ?= 0
export SONGS AUTO_GAP_FRAMES
# Leave an unspecified date to the fixed default in font.py. Reject an
# explicitly empty date just like any other malformed override.
ifneq ($(origin EDITION_DATE),undefined)
export EDITION_DATE
endif
# Shells can discard environment keys containing hyphens. Pass each Make
# assignment as one argument, escaping apostrophes inside single quotes.
OVERRIDES := $(filter TITLE_% TICKS_% VISUALIZER_%,$(.VARIABLES))
quote = '$(subst ','"'"',$(1))'
override_args = $(foreach name,$(OVERRIDES),$(call quote,$(name)=$($(name))))

# Re-evaluate the selected projects on every invocation, including overrides.
# The packer replaces the verified outputs only when their contents change.
.PHONY: all verify size-report duration-report credits test test-playback test-editions verify-diff clean clean-build
all:
	$(PYTHON) -B pack.py $(override_args)

verify:
	$(PYTHON) -B pack.py --verify $(override_args)

size-report duration-report credits:
	$(PYTHON) -B pack.py --$@ $(override_args)

test:
	$(PYTHON) -B test_pack.py

test-playback: all
	$(PYTHON) -B test_cartridge.py

test-editions:
	$(PYTHON) -B test_editions.py

WORKERS ?= 4
verify-diff: all
	$(PYTHON) -B test_cartridge.py --projects all --workers $(WORKERS) --negative-controls --album

clean clean-build:
	rm -f build/catalog.prg build/catalog.json build/Mixcart.nes
