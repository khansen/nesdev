.codeseg

.public song_song

song_instrument_table:
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 0
.dw pulse_env0 : .db $00,$00,$00,$28 : .db $00,$00 ; 1
.dw env3 : .db $00,$00,$00,$88 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3
.dw env2 : .db $00,$00,$00,$00 : .db $00,$00 ; 4
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 5
.dw pulse_env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 6

pulse_env0:
.db $E0
.db $F0,$E0,$01
.db $F0,$E0,$FF
.db $F0,$E0,$01
.db $F0,$00,$00
.db $FF,$FF
env0:
.db $C0
.db $F0,$C0,$01
.db $F0,$C0,$FF
.db $F0,$C0,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $DF
.db $00,$DF,$01
.db $0F,$00,$00
.db $FF,$FF
env2:
.db $EF
.db $00,$EF,$01
.db $0A,$00,$00
.db $FF,$FF
env3:
.db $10
.db $F0,$10,$04
.db $F0,$20,$03
.db $F0,$40,$03
.db $F0,$50,$03
.db $F0,$60,$03
.db $F0,$70,$04
.db $F0,$80,$03
.db $F0,$90,$03
.db $F0,$B0,$03
.db $F0,$C0,$03
.db $F0,$D0,$FF
.db $F0,$D0,$01
.db $F0,$00,$00
.db $FF,$FF

.include "song.inc"

.end
