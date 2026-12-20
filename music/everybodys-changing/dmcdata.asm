;
;    Copyright (C) 2009 Kent Hansen.
;
;    This program is free software; you can redistribute it and/or modify
;    it under the terms of the GNU General Public License as published by
;    the Free Software Foundation; either version 3 of the License, or
;    (at your option) any later version.
;
;    This program is distributed in the hope that it will be useful,
;    but WITHOUT ANY WARRANTY; without even the implied warranty of
;    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
;    GNU General Public License for more details.
;
;    You should have received a copy of the GNU General Public License
;    along with this program.  If not, see <http://www.gnu.org/licenses/>.
;

sample0:
.db $AA,$AA,$AA,$C0,$FF,$9A,$CC,$9E,$C4,$79,$66,$D5,$55,$EF,$B1,$A7
.db $B9,$AA,$AA,$AA,$AA,$AA,$AA,$10,$4A,$08,$97,$AA,$AA,$AA,$AA,$AA
.db $AA,$AA,$DF,$FF,$BF,$FB,$55,$55,$55,$55,$55,$55,$15,$00,$02,$18
.db $C0,$10,$01,$AA,$AA,$AA,$AA,$AA,$AA,$6A,$EF,$DD,$FF,$FF,$6F,$76
.db $AB,$AA,$AA,$AA,$AA,$AA,$AA,$AA,$04,$06,$1E,$00,$40,$01,$00,$02
.db $54,$55,$55,$55,$55,$55,$55,$55,$FF,$FB,$FE,$FF,$BB,$FF,$FE,$AF
.db $AA,$AA,$AA,$AA,$AA,$AA,$AA,$00,$00,$00,$00,$00,$A8,$AA,$AA,$AA
.db $AA,$AA,$AA,$AA,$AA,$FA,$FF,$FF,$FF,$FF,$FF,$FF,$AB,$AA,$AA,$AA
.db $AA,$AA,$AA,$0A,$21,$04,$00,$01,$00,$02,$00,$00,$00,$00,$88,$22
.db $A2,$04,$82,$54,$55,$55,$D5,$D6,$FB,$FB,$FF,$FF,$FF,$7F,$FF,$BF
.db $DF,$E7,$79,$FA,$D7,$9B,$F3,$5D,$6B,$2B,$44,$40,$00,$00,$60,$00
.db $00,$04,$88,$80,$29,$CA,$44,$28,$28,$AD,$54,$5A,$CF,$39,$A3,$5D
.db $CF,$F6,$FF,$FF,$FD,$FF,$FE,$EF,$BB,$19,$D7,$59,$B6,$5A,$56,$32
.db $57,$AA,$5E,$AB,$AB,$49,$49,$90,$00,$01,$00,$10,$00,$20,$04,$C2
.db $A8,$18,$6B,$DC,$08,$46,$E1,$F9,$EE,$F3,$FD,$FF,$FD,$F7,$FE,$DD
.db $FF,$FE,$73,$BF,$55,$BD,$3A,$9C,$8B,$E1,$88,$0D,$41,$89,$30,$4D
.db $B3,$A6,$54,$31,$A1,$28,$A9,$30,$88,$32,$4A,$89,$50,$CB,$14,$4E
.db $A9,$0A,$AE,$EB,$B9,$EE,$FE,$AB,$FF,$5F,$EF,$D6,$76,$56,$D5,$A6
.db $76,$9D,$56,$C9,$AD,$DB,$68,$4A,$A6,$50,$91,$1A,$8E,$1A,$89,$9A
.public sample0_end
sample0_end:
; Align the next DMC start to 64 bytes.
.rept 16
    .db 0
.endm
sample1:
.incbin "snare.dmc"

.public dmc_sample_table
.public dmc_sample_table_end
dmc_sample_table:
.db $0F,$00,(sample0-$C000)/64,$12
.db $0F,$00,(sample1-$C000)/64,$37
dmc_sample_table_end:
