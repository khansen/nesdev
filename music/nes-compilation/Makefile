include songs.mk

PYTHON ?= python3
export SONGS
OVERRIDES := $(filter TITLE_% TICKS_% VISUALIZER_%,$(.VARIABLES))
ifneq ($(OVERRIDES),)
export $(OVERRIDES)
endif

# Re-evaluate the selected projects on every invocation, including overrides.
# The packer replaces the verified outputs only when their contents change.
.PHONY: all verify test clean clean-build
all:
	$(PYTHON) -B pack.py

verify:
	$(PYTHON) -B pack.py --verify

test:
	$(PYTHON) -B test_pack.py

clean clean-build:
	rm -f build/catalog.prg build/catalog.json
