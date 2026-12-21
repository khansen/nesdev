; The three game cues use the same instruments as each other. The main
; theme has its own instruments and exports song_song from music/.
.include <sound/song-header.h>

.codeseg

.public song_table
.extrn song_song:label

song_table:
.dw 0, title, level, fanfare, death, silence
title:
    emit_song_header title_song, 0, 0, SONG_FLAGS, 0
level:
    emit_song_header song_song, 0, 0, SONG_FLAGS, 0
fanfare:
    emit_song_header fanfare_song, 0, 0, SONG_FLAGS, 0
death:
    emit_song_header death_song, 0, 0, SONG_FLAGS, 0
silence:
    emit_song_header silent_song, 0, 0, SONG_FLAGS, 0

; Five disabled tracks replace the original preassembled mute object.
silent_song:
.db $FF,$FF,$FF,$FF,$FF
.dw 0,0

title_instrument_table:
fanfare_instrument_table:
death_instrument_table:
.dw env0 : .db $00,$00,$00,$14 : .db $00,$00 ; 0
.dw env0 : .db $00,$00,$00,$64 : .db $00,$00 ; 1
.dw env0 : .db $00,$00,$00,$84 : .db $00,$00 ; 2
.dw env1 : .db $00,$00,$00,$00 : .db $00,$00 ; 3 triangle (short)
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 4 triangle (infinite)
.dw env3 : .db $00,$00,$00,$00 : .db $00,$00 ; 5 noise (closed)
.dw env4 : .db $00,$00,$00,$00 : .db $00,$00 ; 6 noise (open)
.dw env5 : .db $00,$00,$00,$00 : .db $00,$00 ; 7 noise (snare)
.dw env7 : .db $00,$00,$00,$00 : .db $00,$00 ; 8 triangle (very short)
.dw env6 : .db $00,$00,$00,$80 : .db $00,$00 ; 9 weird noise (closed) - reduce
.dw env0 : .db $00,$00,$00,$00 : .db $00,$00 ; 10 noise (infinite)
.dw env11 : .db $00,$00,$00,$00 : .db $00,$00 ; 11 triangle megaman bass
.dw env12 : .db $00,$02,$18,$00 : .db $00,$00 ; 12 triangle snare
.dw env13 : .db $00,$00,$00,$88 : .db $00,$00 ; 13
.dw env14 : .db $00,$04,$A3,$64 : .db $00,$00 ; 14
.dw env2 : .db $00,$01,$28,$00 : .db $00,$00 ; 15

env0:
.db $B0
.db $00,$B0,$FF
.db $00,$B0,$01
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
.db $AF
.db $00,$AF,$01
.db $24,$00,$00
.db $FF,$FF
env12:
.db $CF
.db $00,$CF,$01
.db $14,$00,$00
.db $FF,$FF
env13:
.db $AF
.db $00,$AF,$01
.db $0C,$00,$00
.db $FF,$FF
env14:
.db $AF
.db $00,$AF,$01
.db $14,$10,$00
.db $18,$60,$00
.db $08,$00,$00
.db $FF,$FF

.include "title.inc"
.include "fanfare.inc"
.include "death.inc"

.end
