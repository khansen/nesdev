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
.dw pulse : .db $00,$00,$00,$94,$00,$00
.dw pulse : .db $00,$00,$00,$80,$00,$00
.dw pulse : .db $00,$00,$00,$44,$00,$00
.dw short_triangle : .db $00,$00,$00,$00,$00,$00
.dw triangle : .db $00,$00,$00,$00,$00,$00
.dw closed_hat : .db $00,$00,$00,$00,$00,$00
.dw open_hat : .db $00,$00,$00,$00,$00,$00
.dw snare : .db $00,$00,$00,$00,$00,$00
.dw cymbal : .db $00,$00,$00,$00,$00,$00
.dw metallic : .db $00,$00,$00,$80,$00,$00
.dw swell : .db $00,$00,$00,$24,$00,$00

; Give the pulses their own sustain level and keep the original triangle gate.
pulse:
.db $C0
.db $00,$C0,$FF
.db $00,$C0,$01
.db $C0,$00,$00
.db $FF,$FF
triangle:
.db $80
.db $00,$80,$FF
.db $00,$80,$01
.db $80,$00,$00
.db $FF,$FF
short_triangle:
.db $A0
.db $00,$A0,$01
.db $40,$00,$00
.db $FF,$FF
; Raise the noise attacks by two steps and rejoin the original decays.
closed_hat:
.db $AF
.db $00,$AF,$01
.db $38,$3F,$01
.db $28,$00,$00
.db $FF,$FF
open_hat:
.db $BF
.db $00,$BF,$01
.db $0D,$8B,$01
.db $05,$00,$00
.db $FF,$FF
snare:
.db $AF
.db $00,$AF,$01
.db $0B,$57,$01
.db $07,$00,$00
.db $FF,$FF
cymbal:
.db $CF
.db $00,$CF,$01
.db $08,$8F,$01
.db $04,$00,$00
.db $FF,$FF
metallic:
.db $9F
.db $00,$9F,$01
.db $10,$5F,$01
.db $08,$00,$00
.db $FF,$FF
; Keep the 16-tick rise, 8-tick hold and 40-tick decay to $30.
swell:
.db $10
.db $00,$10,$01
.db $0B,$C0,$08
.db $04,$60,$01
.db $03,$30,$FF
.db $FF,$FF

.include "song.inc"

.end
