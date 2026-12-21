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
.PHONY: all verify size-report duration-report test test-playback test-editions verify-diff clean clean-build
all:
	$(PYTHON) -B pack.py $(override_args)

verify:
	$(PYTHON) -B pack.py --verify $(override_args)

size-report duration-report:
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
	rm -f build/catalog.prg build/catalog.json build/NesCompilation.nes
