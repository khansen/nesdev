; Fixed bank 63. Reset owns the mapper until PPU NMI is enabled.
; The foreground then idles. Only NMI writes either mapper port.
.include <common/ldc.h>
.include <common/joypad.h>
.include <sound/meter.h>
.extrn mixer_invalidate_period_save:proc
.extrn mixer_get_master_vol:proc
.extrn mixer_set_master_vol:proc
.include <sound/sound.h>
.include <sound/song-switch.inc>

; Reserved outside both linker RAM pools. IDs are one-based, zero = no request.
catalog       .equ $E000
entry_ptr     .equ $E0
item          .equ $E2          ; copy of one 12-byte catalog record
end_first     .equ item+5
end_second    .equ item+6
title_ptr     .equ item+7
remaining     .equ item+9
selection     .equ $EE
requested     .equ $EF
draining      .equ $F0
mapped_r6     .equ $F1
mapped_r7     .equ $F2
pad_last      .equ $F3
buttons       .equ $F4
gap_remaining .equ $F5
redraw        .equ $F6
source        .equ $F7
text          .equ $F9

ROOT          .equ 0
LIST          .equ 1
PLAY          .equ 2
PAUSE         .equ 3
ALBUM         .equ 0
SHUFFLE       .equ 1
SINGLE        .equ 2

state         .equ $400
mode          .equ $401
root_cursor   .equ $402
highlighted   .equ $403
page          .equ $404
first_id      .equ $405
row           .equ $406
pause_cursor  .equ $407
position      .equ $408
entropy       .equ $409
random        .equ $40A
product       .equ $40B
factor        .equ $40C
new_row       .equ $40D
changes       .equ $40E
ringing       .equ $40F
overlay       .equ $410
bag           .equ $480

.codeseg
.public reset
.public irq
.public nmi
.public nmi_done
.public map_pattern_bank
.public silence
.public activate
.public start_part
.public music_frame
.public finish_frame
.public poll_pad
.public video_done

.proc reset
    sei
    cld
    ldx #$FF
    txs
    inx
    stx $2000
    stx $2001
    stx $4015
    stx $4010
    stx $E000                ; disable and acknowledge IRQ
    stx $A000                ; vertical mirroring
    stx $A001                ; PRG RAM disabled
    lda #$40
    sta $4017
    bit $2002
  - bit $2002
    bpl -
    lda #0
  - sta $0000,x
    sta $0100,x
    sta $0200,x
    sta $0300,x
    sta $0400,x
    sta $0500,x
    sta $0600,x
    sta $0700,x
    inx
    bne -
    ; PRG mode 1, CHR inversion off. Both software caches start at 0.
  - txa
    ora #$40
    sta $8000
    lda initial_banks,x
    sta $8001
    inx
    cpx #8
    bne -
  - bit $2002
    bpl -
    jsr init_screen
    lda #1
    sta redraw
    lda #$80
    sta $2000
  - jmp -
.endp
initial_banks:
.db 0,2,4,5,6,7,0,0

nmi:
    pha
    txa
    pha
    tya
    pha
    jsr draw_screen
video_done:
    jsr poll_pad
    lda draining
    bne activate
    lda redraw
    beq +
    jsr full_screen
  + jsr input
    lda requested
    bne silence
    lda state
    cmp #PLAY
    bne nmi_done
; Freeze the song clock during an automatic gap. Keep the volume and
; mute indicators in sync with input for the next VBlank.
.ifdef AUTO_GAP_FRAMES
    lda gap_remaining
    beq +
    dec gap_remaining
    jmp update_display
  +
.endif
    jsr music_frame
.ifdef AUTO_GAP_FRAMES
update_display:
.endif
    jsr snapshot
    jsr visual_frame
nmi_done:
    pla
    tay
    pla
    tax
    pla
    rti
irq:
    rti

; Stop the reader, then leave the old window alone for one complete frame.
; Even at 428 cycles/bit, the output shift register and one buffered byte
; need at most 16 * 428 cycles. New requests during this interval coalesce.
silence:
    lda #0
    sta $4015
    sta ringing
    sta overlay
    lda selection
    beq +
    jsr visual_exit
  + inc draining
    jmp nmi_done

activate:
    lda #0
    sta $4011
    sta draining
    ; Clear both complete engine pools, including helper scratch space.
    tax
  - sta $00,x
    inx
    cpx #$E0
    bne -
    ldx #0
  - sta $0300,x
    inx
    bne -
    ; Restart the APU frame sequencer so linear-counter clocks have the
    ; same phase relative to playback after skips and cold starts.
    lda #$40
    sta $4017
    jsr sound_init
    ldcay noop
    jsr set_play_note_callback

    ; Locate entry (requested - 1) * 12 + $E001 using 16-bit arithmetic.
    lda requested
    sta selection
    tax
    lda #0
    sta requested
    lda #<catalog
    sta entry_ptr
    lda #>catalog
    sta entry_ptr+1
    inc entry_ptr
    dex
    beq copy_entry
  - lda entry_ptr
    clc
    adc #12
    sta entry_ptr
    bcc +
    inc entry_ptr+1
  + dex
    bne -
copy_entry:
    ldy #11
  - lda [entry_ptr],y
    sta item,y
    dey
    bpl -
    ; Always write R6, even on restart. The first pattern read reloads R7.
    lda #$46
    sta $8000
    lda item
    sta $8001
    sta mapped_r6
    lda #$FF
    sta mapped_r7
    lda #1
    jsr start_part
    lda #PLAY
    sta state
    jsr visual_init
    jsr full_screen
    jmp nmi_done

noop:
    rts

.proc map_pattern_bank
    cmp mapped_r7
    beq +
    ldy #$47
    sty $8000
    sta $8001
    sta mapped_r7
  + rts
.endp

; Header offsets 1 and 3. Both parts live in the same R6 window.
.proc start_part
    tax
    asl
    tay
    lda item-1,y
    pha
    lda item,y
    tay
    pla
    jmp start_song_header
.endp

music_frame:
    jsr update_sound
finish_frame:
    ; Saturate in Singles, and request a change after the last active
    ; tick in Album and Shuffle. A medley shares this same clock.
    lda remaining
    bne +
    lda remaining+1
    beq check_part
    dec remaining+1
  + dec remaining
    lda remaining
    ora remaining+1
    bne check_part
    lda mode
    cmp #SINGLE
    beq check_part
.ifdef AUTO_GAP_FRAMES
    lda #AUTO_GAP_FRAMES
    sta gap_remaining
.endif
    jsr following
check_part:
    lda end_first
    beq noop
    jmp handoff
.proc handoff
    part_handoff end_first, end_second, start_part
.endp

.proc poll_pad
    poll_controller JOYPAD0_IO_REG, pad_last, buttons
    rts
.endp

.include "transport.inc"
.include "screen.inc"
.end
