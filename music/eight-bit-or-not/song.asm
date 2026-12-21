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
.dw sustain : .db $00,$00,$00,$94,$00,$00
.dw sustain : .db $00,$00,$00,$80,$00,$00
.dw sustain : .db $00,$00,$00,$44,$00,$00
.dw short_triangle : .db $00,$00,$00,$00,$00,$00
.dw sustain : .db $00,$00,$00,$00,$00,$00
.dw closed_hat : .db $00,$00,$00,$00,$00,$00
.dw open_hat : .db $00,$00,$00,$00,$00,$00
.dw snare : .db $00,$00,$00,$00,$00,$00
.dw cymbal : .db $00,$00,$00,$00,$00,$00
.dw metallic : .db $00,$00,$00,$80,$00,$00
.dw swell : .db $00,$00,$00,$24,$00,$00

; Keep the first whole-volume tick of the old player. Fractional
; downward ramps start at the top of the same volume step.
sustain:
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
closed_hat:
.db $8F
.db $00,$8F,$01
.db $28,$00,$00
.db $FF,$FF
open_hat:
.db $9F
.db $00,$9F,$01
.db $05,$00,$00
.db $FF,$FF
snare:
.db $8F
.db $00,$8F,$01
.db $07,$00,$00
.db $FF,$FF
cymbal:
.db $AF
.db $00,$AF,$01
.db $04,$00,$00
.db $FF,$FF
metallic:
.db $7F
.db $00,$7F,$01
.db $08,$00,$00
.db $FF,$FF
swell:
.db $10
.db $00,$10,$01
.db $07,$80,$08
.db $02,$30,$FF
.db $FF,$FF

.include "song.inc"

.end
