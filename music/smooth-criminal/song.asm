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
.dw pulse_env0 : .db $00,$00,$00,$94 : .db $00,$00 ; 0
.dw env2 : .db $00,$00,$00,$80 : .db $00,$00 ; 1
.dw pulse_env0 : .db $00,$00,$00,$44 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)
.dw env6 : .db $00,$00,$00,$94 : .db $00,$00 ; 9 short chorus vocals

.dw env0 : .db $00,$00,$00,$42 : .db $00,$00 ; 10 noise only

pulse_env0:
.db $D0
.db $F0,$D0,$01
.db $F0,$D0,$FF
.db $F0,$D0,$01
.db $F0,$00,$00
.db $FF,$FF
env0:
.db $A0
.db $F0,$A0,$01
.db $F0,$A0,$FF
.db $F0,$A0,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $D0
.db $00,$D0,$01
.db $10,$00,$00
.db $FF,$FF
env3:
.db $EF
.db $00,$EF,$01
.db $28,$00,$00
.db $FF,$FF
env4:
.db $F0
.db $F0,$F0,$02
.db $F0,$E0,$02
.db $F0,$D0,$01
.db $F0,$C0,$02
.db $F0,$B0,$01
.db $F0,$A0,$02
.db $F0,$90,$02
.db $F0,$80,$01
.db $F0,$70,$02
.db $F0,$60,$01
.db $F0,$50,$02
.db $F0,$40,$02
.db $F0,$30,$01
.db $F0,$20,$02
.db $F0,$10,$01
.db $F0,$00,$00
.db $FF,$FF
env5:
.db $EF
.db $00,$EF,$01
.db $0E,$00,$00
.db $FF,$FF
env6:
.db $D0
.db $F0,$D0,$05
.db $F0,$90,$01
.db $F0,$50,$01
.db $F0,$10,$01
.db $F0,$00,$00
.db $FF,$FF
env2:
.db $50
.db $F0,$50,$01
.db $F0,$50,$FF
.db $F0,$50,$01
.db $F0,$00,$00
.db $FF,$FF

.include "song.inc"

.end
