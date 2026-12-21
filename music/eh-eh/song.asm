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
.dw env2 : .db $00,$00,$00,$14 : .db $00,$00 ; 0
.dw env6 : .db $00,$00,$00,$80 : .db $00,$00 ; 1
.dw env6 : .db $00,$00,$00,$84 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env_closed : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)

env0:
.db $60
.db $F0,$60,$01
.db $F0,$60,$FF
.db $F0,$60,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $D0
.db $00,$D0,$01
.db $10,$00,$00
.db $FF,$FF
env3:
.db $60
.db $00,$60,$01
.db $20,$00,$00
.db $FF,$FF
env_closed:
.db $C0
.db $00,$C0,$01
.db $40,$00,$00
.db $FF,$FF
env4:
.db $D3
.db $00,$D3,$01
.db $1C,$00,$00
.db $FF,$FF
env5:
.db $E0
.db $00,$E0,$01
.db $20,$00,$00
.db $FF,$FF
env6:
.db $D0
.db $F0,$D0,$01
.db $F0,$D0,$FF
.db $F0,$D0,$01
.db $F0,$00,$00
.db $FF,$FF
env2:
.db $90
.db $F0,$90,$01
.db $F0,$90,$FF
.db $F0,$90,$01
.db $F0,$00,$00
.db $FF,$FF

.include "song.inc"

.end
