.codeseg

.public song_song

song_instrument_table:
.dw env2 : .db $00,$00,$00,$40 : .db $00,$00 ; 0
.dw env6 : .db $00,$00,$00,$80 : .db $00,$00 ; 1
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env6 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)
.dw env4 : .db $00,$00,$00,$80 : .db $00,$00 ; 9 metallic noise

; Loop through levels 10, 9, 7, 6, 5, 6. Keep the hold at 5 in its
; own point so a release during the decay adds one more tick at 5.
env0:
.db $AF
.db $00,$AF,$01
.db $18,$50,$00
.db $00,$50,$01
.db $18,$80,$00
.db $F0,$AF,$01
.db $FF,$04
env1:
.db $D0
.db $00,$D0,$01
.db $10,$00,$00
.db $FF,$FF
env3:
.db $60
.db $00,$60,$01
.db $20,$00,$00
.db $FF,$FF
env4:
.db $BF
.db $00,$BF,$01
.db $0F,$00,$00
.db $FF,$FF
env5:
.db $8F
.db $00,$8F,$01
.db $09,$00,$00
.db $FF,$FF
env6:
.db $80
.db $00,$80,$FF
.db $00,$80,$01
.db $80,$00,$00
.db $FF,$FF
env2:
.db $70
.db $00,$70,$FF
.db $00,$70,$01
.db $70,$00,$00
.db $FF,$FF

.include "song.inc"

.end
