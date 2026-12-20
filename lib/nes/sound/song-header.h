.ifndef SONG_HEADER_H
.define SONG_HEADER_H

; One little-endian header per part. The body is the unchanged xm2nes song.
.struc song_header
body          .word
dmc           .word
pattern_banks .word
flags         .byte
dmc_count     .byte
.ends

; Emit explicit words and bytes so the linker can resolve the cross-object
; sample count expression without inferring field sizes from external labels.
.macro emit_song_header song_body, samples, banks, timing, count
    .dw song_body, samples, banks
    .db timing, count
.endm

SONG_EXTRA_TICK .equ 1
SONG_GROOVE     .equ 2

.ifdef NO_SPEED_ADJUSTMENT
SONG_SPEED_FLAGS .equ 0
.else
SONG_SPEED_FLAGS .equ SONG_EXTRA_TICK
.endif
.ifdef SOUND_TICK_BIAS
SONG_FLAGS .equ SONG_SPEED_FLAGS | SONG_GROOVE
.else
SONG_FLAGS .equ SONG_SPEED_FLAGS
.endif

.endif
