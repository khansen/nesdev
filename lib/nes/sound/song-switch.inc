; Post-update decision shared by ROMs, NSFs and the compilation.
; Compare the current order with an immediate or resident threshold.
; Return unchanged on a miss. On a match tail-call the adapter with
; A = the next one-based part ID. Never reset the mixer here.
.macro part_handoff end1, end2, launch
    jsr sound_get_current_song
    cmp #1
    beq @@check_end_of_song1
    jsr sound_get_order_pos
.ifdef SOUND_HEADER_ONLY
    cmp end2
.else
    cmp #end2
.endif
    beq @@play_song1
    rts
    @@play_song1:
    lda #1
    jmp launch
    @@check_end_of_song1:
    jsr sound_get_order_pos
.ifdef SOUND_HEADER_ONLY
    cmp end1
.else
    cmp #end1
.endif
    beq @@play_song2
    rts
    @@play_song2:
    lda #2
    jmp launch
.endm

.ifndef SOUND_HEADER_ONLY
.ifndef SONG1_END_ORDER
.error "SONG1_END_ORDER must be defined when including sound/song-switch.inc"
.endif
.ifndef SONG2_END_ORDER
.error "SONG2_END_ORDER must be defined when including sound/song-switch.inc"
.endif

.proc maybe_switch_song
    part_handoff SONG1_END_ORDER, SONG2_END_ORDER, start_song
.endp
.endif
