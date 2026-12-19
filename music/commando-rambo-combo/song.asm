.codeseg

.public song_song

song_instrument_table:
.dw env0 : .db $00,$00,$00,$14 : .db $00,$00 ; 0
.dw env0 : .db $00,$00,$00,$28 : .db $00,$00 ; 1
;.dw env6 : .db $00,$00,$00,$80 : .db $00,$00 ; 1
.dw env0 : .db $00,$00,$00,$88 : .db $00,$00 ; 2
.dw env1 : .db $00,$02,$01,$00 : .db $00,$00 ; 3 triangle (short)
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)
.dw env1 : .db $00,$02,$18,$80 : .db $00,$00 ; 9 weird noise (closed) - reduce
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 10 noise (infinite)
.dw env11 : .db $00,$02,$48,$00 : .db $00,$00 ; 11 triangle megaman bass
.dw env12 : .db $00,$02,$10,$00 : .db $00,$00 ; 12 triangle snare
.dw env1 : .db $00,$02,$01,$88 : .db $00,$00 ; 13

; 1000
; 0110

env0:
.db $F0
.db $F0,$F0,$01
.db $F0,$F0,$FF
.db $F0,$F0,$01
.db $F0,$00,$00
.db $FF,$FF
env1:
.db $F0
.db $F0,$F0,$01
.db $F0,$00,$01
.db $FF,$01
env3:
.db $E0
.db $00,$E0,$01
.db $50,$00,$00
.db $FF,$FF
env4:
.db $F0
.db $F0,$F0,$01
.db $F0,$E0,$01
.db $F0,$D0,$01
.db $F0,$C0,$01
.db $F0,$B0,$01
.db $F0,$A0,$01
.db $F0,$90,$01
.db $F0,$80,$01
.db $F0,$60,$01
.db $F0,$50,$01
.db $F0,$40,$01
.db $F0,$30,$01
.db $F0,$20,$01
.db $F0,$10,$01
.db $F0,$00,$00
.db $FF,$FF
env5:
.db $F0
.db $F0,$F0,$01
.db $F0,$E0,$01
.db $F0,$D0,$01
.db $F0,$B0,$01
.db $F0,$A0,$01
.db $F0,$80,$01
.db $F0,$70,$01
.db $F0,$50,$01
.db $F0,$40,$01
.db $F0,$30,$01
.db $F0,$10,$01
.db $F0,$00,$00
.db $FF,$FF
env6:
.db $CF
.db $00,$CF,$01
.db $1A,$00,$00
.db $FF,$FF
;env2:
;.db $0C
;.db $00,$80,$00,$00
;.db $FF,$FF
env7:
.db $A0
.db $00,$A0,$01
.db $20,$00,$00
.db $FF,$FF
env11:
.db $AF
.db $00,$AF,$01
.db $28,$00,$00
.db $FF,$FF
env12:
.db $CF
.db $00,$CF,$01
.db $1E,$00,$00
.db $FF,$FF
env13:
.db $F0
.db $F0,$F0,$01
.db $F0,$D0,$01
.db $F0,$B0,$01
.db $F0,$90,$01
.db $F0,$70,$01
.db $F0,$50,$01
.db $F0,$30,$01
.db $F0,$20,$FF
.db $FF,$FF
;env14:
;.db $06
;.db $00,$40,$00,$00
;.db $FF,$FF

.include "song.inc"

.end
