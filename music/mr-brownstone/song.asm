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

.codeseg

.public song_song

song_instrument_table:
.dw env1 : .db $00,$00,$00,$94 : .db $00,$00 ; 0
.dw env2 : .db $00,$00,$00,$80 : .db $00,$00 ; 1
.dw env0 : .db $00,$00,$00,$44 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)
.dw env6 : .db $00,$00,$00,$84 : .db $00,$00 ; 9 short guitar
.dw env7 : .db $00,$00,$00,$24 : .db $00,$00 ; 10 short guitar
.dw env8 : .db $00,$00,$00,$00 : .db $00,$00 ; 11 noise (cymbalo)
.dw env9 : .db $00,$00,$00,$80 : .db $00,$00 ; 12 noise (triangle-hihat)

env0:
.db $A0
.db $F0,$A0,$01
.db $F0,$A0,$FF
.db $F0,$A0,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $90
.db $F0,$90,$01
.db $F0,$90,$FF
.db $F0,$90,$01
.db $F0,$00,$00
.db $FF,$FF
env2:
.db $60
.db $F0,$60,$01
.db $F0,$60,$FF
.db $F0,$60,$01
.db $F0,$00,$00
.db $FF,$FF
env3:
.db $7F
.db $00,$7F,$01
.db $17,$00,$00
.db $FF,$FF
env4:
.db $EF
.db $00,$EF,$01
.db $0C,$00,$00
.db $FF,$FF
env5:
.db $EF
.db $00,$EF,$01
.db $0C,$0F,$03
.db $10,$80,$00
.db $FF,$FF
env6:
.db $F0
.db $00,$F0,$01
.db $40,$00,$00
.db $FF,$FF
env7:
.db $80
.db $00,$80,$01
.db $20,$00,$00
.db $FF,$FF
env8:
.db $EF
.db $00,$EF,$01
.db $06,$00,$00
.db $FF,$FF
env9:
.db $BF
.db $00,$BF,$01
.db $0B,$00,$00
.db $FF,$FF

.include "song.inc"

.end
