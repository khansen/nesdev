.codeseg

.public song_song

song_instrument_table:
.dw env6 : .db $00,$00,$00,$40 : .db $00,$00 ; 0
.dw pulse_env0 : .db $00,$00,$00,$64 : .db $00,$00 ; 1
;.dw env6 : .db $00,$00,$00,$80 : .db $00,$00 ; 1
.dw env6 : .db $00,$00,$00,$84 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (not-so-short)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)
.dw env4 : .db $00,$00,$00,$80 : .db $00,$00 ; 9 weird noise (closed) - reduce
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 10 noise (infinite)
.dw env11 : .db $00,$00,$00,$00 : .db $00,$00 ; 11 triangle megaman bass
.dw env12 : .db $00,$02,$18,$00 : .db $00,$00 ; 12 triangle snare
.dw env13 : .db $00,$00,$00,$80 : .db $00,$00 ; 13
.dw env14 : .db $00,$04,$A3,$94 : .db $00,$00 ; 14
.dw env2 : .db $00,$01,$28,$00 : .db $00,$00 ; 15

pulse_env0:
.db $F0
.db $F0,$F0,$01
.db $F0,$F0,$FF
.db $F0,$F0,$01
.db $F0,$00,$00
.db $FF,$FF
env0:
.db $D0
.db $F0,$D0,$01
.db $F0,$D0,$FF
.db $F0,$D0,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $D0
.db $00,$D0,$01
.db $10,$00,$00
.db $FF,$FF
env3:
.db $A0
.db $00,$A0,$01
.db $50,$00,$00
.db $FF,$FF
env4:
.db $70
.db $00,$70,$01
.db $10,$00,$00
.db $FF,$FF
env5:
.db $90
.db $F0,$90,$01
.db $F0,$00,$01
.db $F0,$90,$02
.db $F0,$80,$01
.db $F0,$70,$01
.db $F0,$60,$01
.db $F0,$50,$01
.db $F0,$40,$01
.db $F0,$30,$01
.db $F0,$20,$02
.db $F0,$10,$01
.db $F0,$00,$00
.db $FF,$FF
env6:
.db $E0
.db $F0,$E0,$01
.db $F0,$E0,$FF
.db $F0,$E0,$01
.db $F0,$00,$00
.db $FF,$FF
env2:
.db $CF
.db $00,$CF,$01
.db $08,$00,$00
.db $FF,$FF
env7:
.db $A0
.db $00,$A0,$01
.db $10,$00,$00
.db $FF,$FF
env11:
.db $AF
.db $00,$AF,$01
.db $24,$00,$00
.db $FF,$FF
env12:
.db $CF
.db $00,$CF,$01
.db $1C,$00,$00
.db $FF,$FF
env13:
.db $AA
.db $00,$AA,$01
.db $09,$00,$00
.db $FF,$FF
env14:
.db $6F
.db $00,$6F,$01
.db $04,$00,$00
.db $FF,$FF

.include "song.inc"

.end
