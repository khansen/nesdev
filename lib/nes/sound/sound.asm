; Description:
; Top-level sound stuff.
; Call start_song to start playing a song.

.include <common/ptr.h>
.include <common/ldc.h>
.include "mixer.h"
.include "track.h"

.dataseg

.public current_song .byte
; bits 4..0: whether channel is muted (1=yes)
; bit 5: paused (1=yes)
.public sound_status .byte   

.codeseg

.public sound_init
.public start_song
.public maybe_start_song
.public update_sound
.public pause_music
.public unpause_music
.public is_music_paused
.public sound_get_current_song
.public sound_get_order_pos

.extrn sequencer_tick:proc
.extrn sequencer_load:proc
.extrn mixer_tick:proc
.extrn mixer_reset:proc
.extrn mixer_invalidate_period_save:proc
.extrn tracks:track_state

; The song table must be defined by each program that uses the sound
; engine. It must be a table of pointers to the songs that can be
; played.
.extrn song_table:ptr

; Initializes the sound engine once at startup.

.proc sound_init
    jmp mixer_reset
.endp

; Updates sound. Call once a frame.

.proc update_sound
    lda sound_status
    and #$20 ; paused?
    bne +
    jsr sequencer_tick
  + jmp mixer_tick
.endp

; Starts a song.
; Params:   A = song #

.proc start_song
    sta current_song
    asl
    tay
    lda song_table.lo,y
    pha
    lda song_table.hi,y
    tay
    pla
    jmp sequencer_load
.endp

.proc pause_music
    lda #$20
    ora sound_status
    sta sound_status
    rts
.endp

.proc unpause_music
    lda sound_status
    and #$DF ; zero bit 5
    sta sound_status
    jmp mixer_invalidate_period_save
.endp

.proc is_music_paused
    lda sound_status
    and #$20
    rts
.endp

; Starts song only if it's different from current song.
; Params:   A = song #

.proc maybe_start_song
    cmp current_song
    beq +
    jmp start_song
  + rts
.endp

.proc sound_get_current_song
    lda current_song
    rts
.endp

.proc sound_get_order_pos
    lda tracks.order.pos
    rts
.endp

.end
