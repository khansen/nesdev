; Shared two-part song transition helper.
; Consumers must define SONG1_END_ORDER and SONG2_END_ORDER (decimal order
; positions returned by sound_get_order_pos) together via assembler flags.
.ifndef SONG1_END_ORDER
.error "SONG1_END_ORDER must be defined when including sound/song-switch.inc"
.endif
.ifndef SONG2_END_ORDER
.error "SONG2_END_ORDER must be defined when including sound/song-switch.inc"
.endif

.proc maybe_switch_song
    jsr sound_get_current_song
    cmp #1
    beq @@check_end_of_song1
    jsr sound_get_order_pos
    cmp #SONG2_END_ORDER
    beq @@play_song1
    rts
    @@play_song1:
    lda #1
    jmp start_song
    @@check_end_of_song1:
    jsr sound_get_order_pos
    cmp #SONG1_END_ORDER
    beq @@play_song2
    rts
    @@play_song2:
    lda #2
    jmp start_song
.endp
