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

.include "song.inc"

song_instrument_table:
.dw env0 : .db $00,$00,$00,$40 : .db $00,$00 ; 0 square
.dw env0 : .db $00,$00,$00,$80 : .db $00,$00 ; 1 square
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 2 square
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle
.dw env2 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (short)
.dw env3 : .db $00,$02,$60,$00 : .db $00,$00 ; 5 triangle (bass drum)
.dw env4 : .db $00,$02,$20,$00 : .db $00,$00 ; 6 triangle (snare drum)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (closed hihat)
.dw env6 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 noise (open hihat)
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00 ; 9 noise (snare)
.dw env8 : .db $00,$00,$00,$00 : .db $00,$00 ; 10 noise (cymbalo)
.dw env9 : .db $00,$00,$00,$00 : .db $00,$00 ; 11 noise (static)

env0:
.db $C0
.db $F0,$C0,$01
.db $F0,$C0,$FF
.db $F0,$C0,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $F0
.db $F0,$F0,$01
.db $F0,$F0,$FF
.db $F0,$F0,$01
.db $F0,$00,$00
.db $FF,$FF
env2:
.db $F0
.db $F0,$F0,$10
.db $F0,$00,$00
.db $FF,$FF
env3:
.db $F0
.db $F0,$F0,$07
.db $F0,$00,$00
.db $FF,$FF
env4:
.db $F0
.db $F0,$F0,$0A
.db $F0,$00,$00
.db $FF,$FF
env5:
.db $EF
.db $00,$EF,$01
.db $1C,$00,$00
.db $FF,$FF
env6:
.db $DF
.db $00,$DF,$01
.db $0B,$00,$00
.db $FF,$FF
env7:
.db $D0
.db $00,$D0,$01
.db $10,$00,$00
.db $FF,$FF
env8:
.db $DF
.db $00,$DF,$01
.db $0C,$00,$00
.db $FF,$FF
env9:
.db $70
.db $FF,$FF

.end
