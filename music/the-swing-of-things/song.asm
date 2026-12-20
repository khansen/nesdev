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
.dw env1 : .db $00,$00,$00,$80 : .db $00,$00
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00
.dw env8 : .db $00,$00,$00,$00 : .db $00,$00
.dw env2 : .db $00,$00,$00,$00 : .db $00,$00
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00
.dw env6 : .db $00,$00,$00,$00 : .db $00,$00
.dw env9 : .db $00,$00,$00,$00 : .db $00,$00
.dw env10 : .db $00,$00,$00,$00 : .db $00,$00

env0:
.db $80
.db $F0,$80,$01
.db $F0,$80,$FF
.db $F0,$80,$01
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
.db $AF
.db $00,$AF,$01
.db $18,$00,$00
.db $FF,$FF
env3:
.db $AF
.db $00,$AF,$01
.db $0D,$00,$00
.db $FF,$FF
env4:
.db $9F
.db $00,$9F,$01
.db $0B,$00,$00
.db $FF,$FF
env5:
.db $9F
.db $00,$9F,$01
.db $05,$00,$00
.db $FF,$FF
env6:
.db $70
.db $FF,$FF
env7:
.db $A0
.db $00,$A0,$01
.db $20,$00,$00
.db $FF,$FF
env8:
.db $80
.db $00,$80,$01
.db $10,$00,$00
.db $FF,$FF
env9:
.db $A0
.db $00,$A0,$01
.db $10,$00,$00
.db $FF,$FF
env10:
.db $A0
.db $F0,$A0,$03
.db $F0,$90,$02
.db $F0,$80,$02
.db $F0,$70,$02
.db $F0,$60,$03
.db $F0,$50,$02
.db $F0,$40,$02
.db $F0,$30,$02
.db $F0,$20,$02
.db $F0,$10,$03
.db $F0,$00,$00
.db $FF,$FF

.include "song.inc"

.end
