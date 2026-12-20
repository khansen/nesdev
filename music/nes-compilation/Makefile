include songs.mk

PYTHON ?= python3
export SONGS
# Shells can discard environment keys containing hyphens. Pass each Make
# assignment as one argument, escaping apostrophes inside single quotes.
OVERRIDES := $(filter TITLE_% TICKS_% VISUALIZER_%,$(.VARIABLES))
quote = '$(subst ','"'"',$(1))'
override_args = $(foreach name,$(OVERRIDES),$(call quote,$(name)=$($(name))))

# Re-evaluate the selected projects on every invocation, including overrides.
# The packer replaces the verified outputs only when their contents change.
.PHONY: all verify test test-playback clean clean-build
all:
	$(PYTHON) -B pack.py $(override_args)

verify:
	$(PYTHON) -B pack.py --verify $(override_args)

test:
	$(PYTHON) -B test_pack.py

test-playback: all
	$(PYTHON) -B test_cartridge.py

clean clean-build:
	rm -f build/catalog.prg build/catalog.json build/NesCompilation.nes
