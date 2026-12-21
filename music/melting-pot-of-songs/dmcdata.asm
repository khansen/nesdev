; Exact $4013 playback ranges of the September 2011 ROM.
; Leave the original start addresses unchanged.
bassdrum:
.db $AA,$AA,$AA,$C0,$FF,$9A,$CC,$9E,$C4,$79,$66,$D5,$55,$EF,$B1,$A7
.db $B9,$AA,$AA,$AA,$AA,$AA,$AA,$10,$4A,$08,$97,$AA,$AA,$AA,$AA,$AA
.db $AA,$AA,$DF,$FF,$BF,$FB,$55,$55,$55,$55,$55,$55,$15,$00,$02,$18
.db $C0,$10,$01,$AA,$AA,$AA,$AA,$AA,$AA,$6A,$EF,$DD,$FF,$FF,$6F,$76
.db $AB,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$04,$06,$1E,$00,$40,$01,$00,$02
.db $54,$55,$55,$55,$55,$55,$55,$55,$FF,$FB,$FE,$FF,$BB,$FF,$FE,$AF
.db $AA,$AA,$AA,$AA,$AA,$AA,$AA,$00,$00,$00,$00,$00,$A8,$AA,$AA,$AA
.db $AA,$AA,$AA,$AA,$AA,$FA,$FF,$FF,$FF,$FF,$FF,$FF,$AB,$AA,$AA,$AA
.db $AA,$AA,$AA,$0A,$21,$04,$00,$01,$00,$02,$00,$00,$00,$00,$88,$22
.db $A2
.public bassdrum_end
bassdrum_end:
.rept 367
.db 0
.endm

snare:
.db $AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$AA
.db $FF,$FF,$FF,$47,$51,$BB,$17,$00,$00,$00,$FE,$FF,$FF,$FF,$57,$14
.db $00,$00,$E4,$AB,$AE,$FF,$FF,$EF,$00,$00,$00,$58,$B4,$BF,$01,$04
.db $69,$FD,$FF,$FF,$56,$11,$10,$A2,$FE,$FF,$AF,$00,$40,$09,$89,$A8
.db $22,$00,$00,$70,$FB,$B7,$EF,$FF,$EF,$FE,$FF,$FF,$AF,$01,$00,$00
.db $00,$10,$41,$A8,$22,$00,$AA,$FF,$FF,$FD,$FF,$FF,$FF,$FF,$FF,$FF
.db $54,$10,$80,$00,$00,$02,$01,$AA,$62,$14,$20,$84,$90,$50,$B1,$5B
.db $F7,$FE,$FF,$FF,$FF,$FF,$FF,$FF,$AE,$AA,$22,$10,$00,$00,$00,$00
.db $00

.public dmc_sample_table
.public dmc_sample_table_end
dmc_sample_table:
.db $0F,$00,(bassdrum-$C000)/64,$09
.db $0F,$00,(snare-$C000)/64,$08
dmc_sample_table_end:
