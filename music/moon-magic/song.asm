.codeseg

.public song_song

song_instrument_table:
.dw sustain12 : .db $00,$00,$00,$40,$00,$00
.dw sustain12 : .db $00,$00,$00,$80,$00,$00
.dw sustain15 : .db $00,$00,$00,$00,$00,$00
.dw sustain15 : .db $00,$00,$00,$00,$00,$00
.dw short_triangle : .db $00,$00,$00,$00,$00,$00
.dw closed_hat : .db $00,$00,$00,$00,$00,$00
.dw open_hat : .db $00,$00,$00,$00,$00,$00
.dw open_hat : .db $00,$00,$00,$00,$00,$00
.dw cymbal : .db $00,$00,$00,$00,$00,$00

sustain12:
.db $C0
.db $00,$C0,$FF
.db $C0,$00,$00
.db $FF,$FF
sustain15:
.db $F0
.db $00,$F0,$FF
.db $F0,$00,$00
.db $FF,$FF
short_triangle:
.db $F0
.db $00,$F0,14
.db $F0,$00,$00
.db $FF,$FF
closed_hat:
.db $C0
.db $00,$C0,$01
.db $30,$00,$00
.db $FF,$FF
open_hat:
.db $C0
.db $00,$C0,$01
.db $10,$00,$00
.db $FF,$FF
cymbal:
.db $CF
.db $00,$CF,$01
.db $07,$00,$00
.db $FF,$FF

.include "song.inc"

.end
