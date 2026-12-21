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
.dw env0 : .db $00,$00,$00,$40 : .db $00,$00
.dw env0 : .db $00,$00,$00,$80 : .db $00,$00
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00
.dw env8 : .db $00,$00,$00,$00 : .db $00,$00
.dw env2 : .db $00,$00,$00,$00 : .db $00,$00
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00
.dw env6 : .db $00,$00,$00,$00 : .db $00,$00
; Verse variants of instruments 1 and 2 keep the same duty cycles.
.dw verse_lead : .db $00,$00,$00,$80 : .db $00,$00
.dw verse_chords : .db $00,$00,$00,$00 : .db $00,$00

env0:
.db $90
.db $F0,$90,$01
.db $F0,$90,$FF
.db $F0,$90,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $A0
.db $F0,$A0,$01
.db $F0,$A0,$FF
.db $F0,$A0,$01
.db $F0,$00,$00
.db $FF,$FF
env2:
.db $E0
.db $00,$E0,$01
.db $20,$00,$00
.db $FF,$FF
env3:
.db $CF
.db $00,$CF,$01
.db $0C,$00,$00
.db $FF,$FF
env4:
.db $DF
.db $00,$DF,$01
.db $0C,$00,$00
.db $FF,$FF
env5:
.db $DF
.db $00,$DF,$01
.db $06,$00,$00
.db $FF,$FF
env6:
.db $70
.db $FF,$FF
env7:
.db $E0
.db $00,$E0,$01
.db $20,$00,$00
.db $FF,$FF
env8:
.db $80
.db $00,$80,$01
.db $10,$00,$00
.db $FF,$FF

verse_lead:
.db $B0
.db $F0,$B0,$01
.db $F0,$B0,$FF
.db $F0,$B0,$01
.db $F0,$00,$00
.db $FF,$FF
verse_chords:
.db $C0
.db $F0,$C0,$01
.db $F0,$C0,$FF
.db $F0,$C0,$01
.db $F0,$00,$00
.db $FF,$FF

.include "song.inc"

.end
