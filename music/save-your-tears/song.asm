.codeseg

.public song_song

song_instrument_table:
.dw pulse : .db $00,$00,$00,$14 : .db $00,$00 ; 0
.dw pulse : .db $00,$00,$00,$64 : .db $00,$00 ; 1
.dw pulse : .db $00,$00,$00,$84 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)
.dw env6 : .db $00,$00,$00,$80 : .db $00,$00 ; 9 weird noise (closed) - reduce
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 10 noise (infinite)
.dw env11 : .db $00,$02,$18,$00 : .db $00,$00 ; 11 triangle megaman bass
.dw env12 : .db $00,$02,$18,$00 : .db $00,$00 ; 12 triangle snare
.dw env13 : .db $00,$00,$00,$88 : .db $00,$00 ; 13
.dw env14 : .db $00,$04,$A3,$64 : .db $00,$00 ; 14
.dw env2 : .db $00,$01,$28,$00 : .db $00,$00 ; 15

; Keep the triangle and noise sustains on env0.
pulse:
.db $D0
.db $00,$D0,$FF
.db $D0,$00,$00
.db $FF,$FF

env0:
.db $B0
.db $00,$B0,$FF
.db $B0,$00,$00
.db $FF,$FF
env1:
.db $C0
.db $00,$C0,$01
.db $10,$00,$00
.db $FF,$FF
env3:
.db $E0
.db $00,$E0,$01
.db $50,$00,$00
.db $FF,$FF
env4:
.db $E0
.db $00,$E0,$01
.db $10,$00,$00
.db $FF,$FF
env5:
.db $EF
.db $00,$EF,$01
.db $18,$00,$00
.db $FF,$FF
env6:
.db $CF
.db $00,$CF,$01
.db $1A,$00,$00
.db $FF,$FF
env2:
.db $CF
.db $00,$CF,$01
.db $08,$00,$00
.db $FF,$FF
env7:
.db $A0
.db $00,$A0,$01
.db $20,$00,$00
.db $FF,$FF
env11:
.db $C0
.db $00,$C0,$01
.db $10,$00,$00
.db $FF,$FF
env12:
.db $CF
.db $00,$CF,$01
.db $14,$00,$00
.db $FF,$FF
; Both pulse attacks rejoin the original decay after four ticks.
env13:
.db $CF
.db $00,$CF,$01
.db $14,$7F,$01
.db $0C,$00,$00
.db $FF,$FF
env14:
.db $CF
.db $00,$CF,$01
.db $1C,$5F,$01
.db $14,$10,$00
.db $18,$60,$00
.db $08,$00,$00
.db $FF,$FF

.include "song.inc"

.end
