# Tear Rescue and the NSF link their own objects from this one arrangement.
# Run the converter here so its generated source comment is reproducible.
song.o: $(THEME_DIR)/song.asm $(THEME_DIR)/song.inc
	$(XASM) -I$(THEME_DIR) $< -o $@
	$(SOUND_STAMP_CMD)

$(THEME_DIR)/song.inc: $(THEME_DIR)/song.xm $(THEME_DIR)/instruments.map $(THEME_DIR)/theme.mk
	@echo "xm2nes --channels=0,1,2,3 --instruments-map=instruments.map song.xm > $@"
	@set -e; cd "$(THEME_DIR)"; tmp=song.inc.tmp.$$$$; \
	trap 'rm -f "$$tmp"' 0; trap 'exit 1' 1 2 15; \
	xm2nes --channels=0,1,2,3 --instruments-map=instruments.map song.xm > "$$tmp"; \
	mv -f "$$tmp" song.inc
