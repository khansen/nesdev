; Shared NTSC NSF v1 driver for the NES music projects.
; Linked first in the PRG bank so LOAD = INIT = bank origin and PLAY = LOAD + 3.

.include <common/ldc.h>
.include <sound/sound.h>

.ifdef SONG1_END_ORDER
.ifndef SONG2_END_ORDER
.error "SONG1_END_ORDER and SONG2_END_ORDER must be defined together"
.endif
.endif
.ifdef SONG2_END_ORDER
.ifndef SONG1_END_ORDER
.error "SONG1_END_ORDER and SONG2_END_ORDER must be defined together"
.endif
.endif

.codeseg

    jmp nsf_init
    jmp nsf_play

.proc nsf_init
    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jmp start_song
.endp

.proc noop
    rts
.endp

.proc nsf_play
.ifdef SONG1_END_ORDER
    jsr update_sound
    jmp maybe_switch_song
.else
    jmp update_sound
.endif
.endp

.ifdef SONG1_END_ORDER
.include <sound/song-switch.inc>
.endif

.end
