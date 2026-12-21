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
.dw env8 : .db $00,$00,$00,$80 : .db $00,$00 ; 9 noise (weird)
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
; Boost the attacks, then rejoin the original decay at the same tick.
env3:
.db $AF
.db $00,$AF,$01
.db $30,$5F,$01
.db $18,$00,$00
.db $FF,$FF
env4:
.db $BF
.db $00,$BF,$01
.db $11,$7B,$01
.db $09,$00,$00
.db $FF,$FF
env5:
.db $AF
.db $00,$AF,$01
.db $0B,$57,$01
.db $07,$00,$00
.db $FF,$FF
env6:
.db $CF
.db $00,$CF,$01
.db $08,$8F,$01
.db $04,$00,$00
.db $FF,$FF
env7:
.db $60
.db $00,$60,$01
.db $10,$00,$00
.db $FF,$FF
env8:
.db $50
.db $00,$50,$01
.db $14,$00,$00
.db $FF,$FF
env9:
.db $D0
.db $F0,$D0,$01
.db $F0,$B0,$01
.db $F0,$80,$01
.db $F0,$60,$01
.db $F0,$30,$FF
.db $F0,$30,$01
.db $F0,$00,$00
.db $FF,$FF

.include "song.inc"

.end
