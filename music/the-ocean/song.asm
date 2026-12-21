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
.dw env2 : .db $00,$00,$00,$24 : .db $00,$00 ; 1
.dw pulse_env0 : .db $00,$00,$00,$44 : .db $00,$00 ; 2
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env6 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 noise (cymbalo)
.dw env8 : .db $00,$00,$00,$80 : .db $00,$00 ; 9 noise (triangle)
.dw env9 : .db $00,$00,$00,$24 : .db $00,$00 ; 10 square (short)

pulse_env0:
.db $E0
.db $F0,$E0,$01
.db $F0,$E0,$FF
.db $F0,$E0,$01
.db $F0,$00,$00
.db $FF,$FF
env0:
.db $80
.db $F0,$80,$01
.db $F0,$80,$FF
.db $F0,$80,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $E0
.db $F0,$E0,$01
.db $F0,$E0,$FF
.db $F0,$E0,$01
.db $F0,$00,$00
.db $FF,$FF
env2:
.db $E0
.db $F0,$E0,$01
.db $F0,$E0,$FF
.db $F0,$E0,$01
.db $F0,$00,$00
.db $FF,$FF
env3:
.db $9F
.db $00,$9F,$01
.db $1C,$00,$00
.db $FF,$FF
env4:
.db $9F
.db $00,$9F,$01
.db $0C,$00,$00
.db $FF,$FF
env5:
.db $8F
.db $00,$8F,$01
.db $0A,$00,$00
.db $FF,$FF
env6:
.db $90
.db $F0,$90,$05
.db $F0,$80,$05
.db $F0,$70,$04
.db $F0,$60,$05
.db $F0,$50,$04
.db $F0,$40,$05
.db $F0,$30,$04
.db $F0,$20,$05
.db $F0,$10,$05
.db $F0,$00,$00
.db $FF,$FF
env7:
.db $90
.db $00,$90,$01
.db $10,$00,$00
.db $FF,$FF
env8:
.db $7F
.db $00,$7F,$01
.db $0C,$00,$00
.db $FF,$FF
env9:
.db $80
.db $F0,$80,$01
.db $F0,$70,$01
.db $F0,$50,$01
.db $F0,$40,$01
.db $F0,$20,$FF
.db $F0,$20,$01
.db $F0,$00,$00
.db $FF,$FF

.include "song.inc"

.end
