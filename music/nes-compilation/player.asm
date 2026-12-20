; Fixed bank 63. Reset owns the mapper until PPU NMI is enabled.
; The foreground then idles. Only NMI writes either mapper port.
.include <common/ldc.h>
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
pad_sample    .equ $F4
pad_previous  .equ $F5
redraw        .equ $F6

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
    sta requested
    lda #$80
    sta $2000
  - jmp -
.endp
initial_banks:
.db 0,2,4,5,6,7,0,0

nmi:
    jsr draw_screen
video_done:
    jsr poll_pad
    lda draining
    bne activate
    lda requested
    bne silence
    jsr music_frame
nmi_done:
    rti
irq:
    rti

; Stop the reader, then leave the old window alone for one complete frame.
; Even at 428 cycles/bit, the output shift register and one buffered byte
; need at most 16 * 428 cycles. New requests during this interval coalesce.
silence:
    lda #0
    sta $4015
    inc draining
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
    jsr prepare_screen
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
    ; Pilot mode loops the selection even when the full-pass clock expires.
    lda remaining
    bne +
    lda remaining+1
    beq check_part
    dec remaining+1
  + dec remaining
check_part:
    lda end_first
    beq noop
    jmp handoff
.proc handoff
    part_handoff end_first, end_second, start_part
.endp

; Accept two consecutive matching reads, including zero. After four
; inconsistent polls keep the last stable state for edge detection.
.proc poll_pad
    jsr read_pad
    ldx #3
  - sta pad_previous
    jsr read_pad
    cmp pad_previous
    beq @@stable
    dex
    bne -
    rts
@@stable:
    eor pad_last
    and pad_sample
    ldy pad_sample
    sty pad_last
    and #$93                ; A, Start, Left, Right
    beq @@done
    ldy requested
    bne +
    ldy selection
  + lsr
    bcs @@next
    lsr
    bcc @@request
    dey
    bne @@request
    ldy catalog
    bne @@request
@@next:
    cpy catalog
    bne +
    ldy #0
  + iny
@@request:
    sty requested
@@done:
    rts
.endp

.proc read_pad
    lda #1
    sta $4016
    sta pad_sample
    lsr
    sta $4016
  - lda $4016
    lsr
    rol pad_sample
    bcc -
    lda pad_sample
    rts
.endp

.include "screen.inc"
.end
