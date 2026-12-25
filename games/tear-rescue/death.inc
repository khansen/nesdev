; Generated from death.xm by xm2nes 7.0.0
death_chn0_ptn0:
.db $40,$FF,$B1,$29,$2D,$2E,$30,$31,$D8,$F3,$31,$DC,$F3,$F5,$D8,$F3
.db $D4,$F3,$2E,$D8,$F3,$2E,$DC,$F3,$F5,$D8,$F3,$D4,$F3,$35,$DC,$F3
.db $D8,$F3,$D4,$F3,$FF,$33,$D8,$F3,$31,$D8,$F3,$30,$D8,$F3,$33,$D8
.db $F3,$5F,$31,$DC,$F3,$D8,$F3,$D4,$F3,$2E,$DC,$F3,$55,$D8,$F3,$D4
.db $F3,$D2,$F3,$D0,$F3,$00,$00
death_chn1_ptn0:
.db $40,$FF,$B2,$25,$27,$29,$2D,$2E,$D8,$F3,$2E,$DC,$F3,$F5,$D8,$F3
.db $D4,$F3,$29,$D8,$F3,$29,$DC,$F3,$F5,$D8,$F3,$D4,$F3,$31,$DC,$F3
.db $D8,$F3,$D4,$F3,$55,$30,$2E,$2D,$30,$FF,$2E,$DC,$F3,$D8,$F3,$D4
.db $F3,$D8,$2A,$DC,$F3,$DF,$F3,$D8,$F3,$7F,$D8,$29,$DC,$F3,$DF,$F3
.db $D8,$F3,$D4,$F3,$D2,$F3,$D0,$F3,$00,$00
death_chn2_ptn0:
.db $40,$11,$D0,$F3,$B4,$22,$14,$F1,$F3,$1D,$94,$F1,$F3,$25,$E8,$04
.db $F3,$55,$E0,$24,$22,$B3,$21,$24,$19,$B4,$22,$F1,$F3,$16,$01,$F1
.db $F3,$00,$00
death_chn3_ptn0:
.db $40,$11,$D0,$F3,$B6,$18,$1C,$B5,$18,$18,$B6,$18,$1C,$B5,$18,$18
.db $B6,$18,$11,$18,$18,$15,$B7,$1B,$B5,$18,$B7,$1B,$00,$00,$00
death_pattern_table:
.dw death_chn0_ptn0
.dw death_chn1_ptn0
.dw death_chn2_ptn0
.dw death_chn3_ptn0
death_song:
.db 0,7
.db 3,7
.db 6,7
.db 9,7
.db $FF
.dw death_instrument_table
.dw death_pattern_table
.db $00
.db $FE,0
.db $01
.db $FE,3
.db $02
.db $FE,6
.db $03
.db $FE,9
