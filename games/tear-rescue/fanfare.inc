; Generated from fanfare.xm by xm2nes 6.0.3
fanfare_chn0_ptn0:
.db $3C,$FF,$B1,$27,$29,$2B,$2D,$2E,$D8,$F3,$2E,$DC,$F3,$F5,$D8,$F3
.db $D4,$F3,$29,$D8,$F3,$29,$DC,$F3,$F5,$D8,$F3,$D4,$F3,$32,$DC,$F3
.db $D8,$F3,$D4,$F3,$FF,$30,$D8,$F3,$2E,$D8,$F3,$2D,$D8,$F3,$30,$D8
.db $F3,$FF,$2E,$D4,$F3,$35,$D4,$F3,$3A,$DC,$F3,$D8,$F3,$D4,$F3,$03
.db $D2,$F3,$D0,$F3,$00,$00
fanfare_chn1_ptn0:
.db $3C,$FF,$B2,$1F,$21,$22,$24,$26,$D8,$F3,$26,$DC,$F3,$F5,$D8,$F3
.db $D4,$F3,$22,$D8,$F3,$22,$DC,$F3,$F5,$D8,$F3,$D4,$F3,$29,$DC,$F3
.db $D8,$F3,$D4,$F3,$55,$27,$26,$24,$27,$FF,$26,$DC,$F3,$D8,$F3,$D4
.db $F3,$22,$DC,$F3,$D8,$F3,$D4,$F3,$03,$D2,$F3,$D0,$F3,$00,$00
fanfare_chn2_ptn0:
.db $3C,$11,$D0,$F3,$B4,$22,$14,$F1,$F3,$1D,$94,$F1,$F3,$26,$E8,$04
.db $F3,$55,$E0,$B3,$24,$22,$21,$24,$19,$B4,$22,$F1,$F3,$16,$01,$F1
.db $F3,$00,$00
fanfare_chn3_ptn0:
.db $3C,$11,$D0,$F3,$B6,$18,$1C,$B5,$18,$18,$B6,$18,$1C,$B5,$18,$18
.db $B6,$18,$11,$18,$18,$15,$B7,$1B,$B5,$18,$B7,$1B,$00,$00,$00
fanfare_pattern_table:
.dw fanfare_chn0_ptn0
.dw fanfare_chn1_ptn0
.dw fanfare_chn2_ptn0
.dw fanfare_chn3_ptn0
fanfare_song:
.db 0,6
.db 3,6
.db 6,6
.db 9,6
.db $FF
.dw fanfare_instrument_table
.dw fanfare_pattern_table
.db $00
.db $FE,0
.db $01
.db $FE,3
.db $02
.db $FE,6
.db $03
.db $FE,9
