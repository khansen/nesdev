; Minimal transport display. Prepare text outside VBlank, upload once
; on the next NMI. The title comes from the fixed catalog.
text_rows .equ $400
index_text .equ $440
title_len .equ $F7
line_len .equ $F8
second_line .equ $F9
line_half .equ $FA

.proc init_screen
    bit $2002
    lda #$3F
    sta $2006
    lda #0
    sta $2006
    tax
  - lda palette,x
    sta $2007
    inx
    cpx #16
    bne -
    lda #$20
    sta $2006
    lda #0
    sta $2006
    ldx #0
    ldy #4
  - sta $2007
    inx
    bne -
    dey
    bne -
    ; Palette bands for the heading, counter, title and controls.
    lda #$23
    sta $2006
    lda #$D0
    sta $2006
    ldx #0
@@band:
    lda bands,x
    ldy #8
  - sta $2007
    dey
    bne -
    inx
    cpx #4
    bne @@band
    lda #$21
    sta $2006
    lda #$2A
    sta $2006
    ldx #0
  - lda heading,x
    sta $2007
    inx
    cpx #12
    bne -
    lda #$22
    sta $2006
    lda #$83
    sta $2006
    ldx #0
  - lda controls,x
    sta $2007
    inx
    cpx #26
    bne -
    lda #0
    sta $2005
    sta $2005
    rts
.endp
palette:
.db $0F,$21,$21,$21, $0F,$2C,$2C,$2C, $0F,$30,$30,$30, $0F,$27,$27,$27
bands:
.db $F5,$AA,$AA,$00
heading:
.db "NOW  PLAYING"
controls:
.db "< PREV   A REPLAY   NEXT >"

; Write two decimal digits to index_text at offset Y.
.proc digits
    ldx #$30
  - cmp #10
    bcc +
    sbc #10
    inx
    bne -
  + ora #$30
    sta index_text+1,y
    txa
    sta index_text,y
    rts
.endp

.proc prepare_screen
    lda selection
    ldy #0
    jsr digits
    lda #$2F
    sta index_text+3
    lda catalog
    ldy #5
    jsr digits
    lda #0
    ldx #63
  - sta text_rows,x
    dex
    bpl -
    ldy #0
  - lda [title_ptr],y
    beq +
    iny
    bne -
  + sty title_len
    cpy #29
    bcc @@first
    ; Split at the last space that fits, or between columns 28 and 29.
    ldy #28
  - lda [title_ptr],y
    cmp #$20
    beq @@space
    dey
    bne -
@@split:
    ldy #28
    sty second_line
    jmp @@first
@@space:
    iny
    sty second_line
    dey
    lda title_len
    sec
    sbc second_line
    cmp #29
    bcs @@split
@@first:
    tya
    ldy #0
    ldx #16
    jsr center
    lda title_len
    cmp #29
    bcc +
    ldy second_line
    sec
    sbc second_line
    ldx #48
    jsr center
  + inc redraw
    rts
.endp

; A = length, X = midpoint in text_rows, Y = source offset.
.proc center
    cmp #0
    beq +
    sta line_len
    lsr
    bcc @@even
    dex
@@even:
    sta line_half
    txa
    sec
    sbc line_half
    tax
  - lda [title_ptr],y
    sta text_rows,x
    iny
    inx
    dec line_len
    bne -
  + rts
.endp

.proc draw_screen
    lda redraw
    beq +
    dec redraw
    bit $2002
    lda #$21
    sta $2006
    lda #$6C
    sta $2006
    ldx #0
  - lda index_text,x
    sta $2007
    inx
    cpx #7
    bne -
    lda #$21
    sta $2006
    lda #$C0
    sta $2006
    ldx #0
  - lda text_rows,x
    sta $2007
    inx
    cpx #64
    bne -
    lda #0
    sta $2005
    sta $2005
    lda #$0A
    sta $2001
  + rts
.endp
