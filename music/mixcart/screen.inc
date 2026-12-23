; PPU writes live here. Ordinary frames update either a cursor, the
; five fixed meter strips, or the pause overlay. Full screens are copied
; with rendering off and become visible on the next VBlank.
list_row   .equ $411
list_id    .equ $412
offset     .equ $413
channel    .equ $414
vol_digit  .equ $415
levels     .equ $420
mute_mask  .equ $425
credit_buf .equ $500
meter_buf  .equ $600
visual_id  .equ item+11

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
    rts
.endp
palette:
.db $0C,$30,$28,$11, $0C,$30,$2C,$21, $0C,$2C,$28,$11, $0C,$31,$28,$11

.proc draw_screen
    bit $2002
    lda draining
    ora redraw
    beq +
    lda #0
    sta $2001
    rts
  + lda state
    beq @@root
    cmp #LIST
    beq @@list
    lda overlay
    beq +
    jsr draw_overlay
    jmp @@show
  + lda state
    cmp #PLAY
    bne @@show
    jsr draw_meters
    jmp @@show
@@root:
    ldx #0
  - lda #$22
    sta $2006
    lda root_columns,x
    sta $2006
    lda #0
    cpx root_cursor
    bne +
    lda #1
  + sta $2007
    inx
    cpx #3
    bne -
    beq @@show
@@list:
    lda #$84                    ; increment by one tile row
    sta $2000
    lda #$20
    sta $2006
    lda #$82
    sta $2006
    ldx #0
  - lda #0
    cpx row
    bne +
    lda #1
  + sta $2007
    lda #0
    sta $2007
    inx
    cpx #12
    bne -
@@show:
    lda #$80                    ; nametable 0, horizontal increment
    sta $2000
    lda #0
    sta $2005
    sta $2005
    lda #$0A
    sta $2001
    rts
.endp
root_columns:
.db 11,107,203

; The three 1 KiB templates occupy $9000..$9BFF in fixed bank 62.
.proc full_screen
    lda #0
    sta redraw
    sta source
    bit $2002
    lda #$20
    sta $2006
    lda #0
    sta $2006
    lda state
    asl
    asl
    ora #$90
    sta source+1
    ldx #4
    ldy #0
@@copy:
.rept 8
    lda [source],y
    sta $2007
    iny
.endm
    bne @@copy
    inc source+1
    dex
    bne @@copy
    lda state
    beq @@done
    cmp #LIST
    beq draw_list
    jmp draw_title
@@done:
    rts
.endp

; Print one or two digits without a leading zero.
.proc number
    ldx #$30
  - cmp #10
    bcc +
    sbc #10
    inx
    bne -
  + cpx #$30
    beq +
    stx $2007
  + ora #$30
    sta $2007
    rts
.endp

.proc draw_list
    lda catalog
    cmp #13
    bcc @@rows
    lda #$20
    sta $2006
    lda #$54
    sta $2006
    ldx #0
  - lda page_text,x
    sta $2007
    inx
    cpx #5
    bne -
    lda page
    clc
    adc #1
    jsr number
    lda #$2F
    sta $2007
    lda catalog
    ldx #0
  - inx
    sec
    sbc #12
    beq +
    bcs -
  + txa
    jsr number
@@rows:
    ; Start at the first title pointer (offset 7) on this page.
    lda #8
    sta entry_ptr
    lda #$E0
    sta entry_ptr+1
    ldx first_id
    stx list_id
    dex
    beq @@ready
  - jsr advance
    dex
    bne -
@@ready:
    lda #0
    sta list_row
@@song:
    ldy #0
    lda [entry_ptr],y
    sta text
    iny
    lda [entry_ptr],y
    sta text+1
    ldx list_row
    lda title_high,x
    sta $2006
    lda title_low,x
    sta $2006
    jsr put_text
    lda list_id
    cmp catalog
    beq @@done
    inc list_id
    jsr advance
    inc list_row
    lda list_row
    cmp #12
    bne @@song
@@done:
    rts
.endp
page_text:
.db "PAGE "
title_high:
.db $20,$20,$21,$21,$21,$21,$22,$22,$22,$22,$23,$23
title_low:
.db $84,$C4,$04,$44,$84,$C4,$04,$44,$84,$C4,$04,$44

.proc advance
    lda entry_ptr
    clc
    adc #12
    sta entry_ptr
    bcc +
    inc entry_ptr+1
  + rts
.endp

.proc draw_title
    lda #$20
    sta $2006
    lda #$42
    sta $2006
    ldx mode
    ldy mode_offsets,x
  - lda mode_names,y
    sta $2007
    iny
    lda mode_names,y
    bne -
    lda mode
    bne @@title
    lda #$20
    sta $2006
    lda #$51
    sta $2006
    ldy #0
  - lda song_text,y
    sta $2007
    iny
    cpy #5
    bne -
    lda selection
    jsr number
  - lda song_text,y
    sta $2007
    iny
    cpy #9
    bne -
    lda catalog
    jsr number
@@title:
    lda #$20
    sta $2006
    lda #$82
    sta $2006
    lda title_ptr
    sta text
    lda title_ptr+1
    sta text+1
    jsr put_text
    jsr load_credits
    jmp draw_overlay
.endp
mode_offsets:
.db 0,6,14
mode_names:
.db "ALBUM",0,"SHUFFLE",0,"SINGLES",0
song_text:
.db "SONG ", " OF "
.proc put_text
    ldy #0
  - lda [text],y
    beq +
    sta $2007
    iny
    bne -
  + rts
.endp

; Rendering is off and the DMC reader is stopped during activation. Use
; the unused sprite half of CHR ROM for credits. Both address changes
; require a dummy PPUDATA read to prime the PPU read buffer.
.public load_credits
.public draw_overlay
.proc load_credits
    lda #0
    ldx #31
  - sta credit_buf,x
    sta credit_buf+32,x
    sta credit_buf+64,x
    sta credit_buf+96,x
    sta credit_buf+128,x
    sta credit_buf+160,x
    dex
    bpl -
    lda #$10
    sta $2006
    lda selection
    sec
    sbc #1
    asl
    sta $2006
    bit $2007
    lda $2007
    ldx $2007
    sta $2006
    stx $2006
    bit $2007
@@run:
    ldx $2007                 ; offset in the six-row buffer, zero ends
    beq @@done
    ldy $2007
  - lda $2007
    sta credit_buf,x
    inx
    dey
    bne -
    beq @@run
@@done:
    rts
.endp

; Upload 16 tiles per iteration. Both sources are page-aligned, so
; absolute indexed reads take four cycles throughout the six rows.
.macro copy_panel base
    ldy #0
@@chunk:
panel_column = 0
.rept 16
    lda base+panel_column,y
    sta $2007
panel_column = panel_column+1
.endm
    tya
    clc
    adc #16
    tay
    cpy #192
    bne @@chunk
.endm

; Replace the entire panel in one VBlank on pause/resume.
.proc draw_overlay
    lda #0
    sta overlay
    lda #$22
    sta $2006
    lda #$A0                  ; rows 21..26, below two blank rows
    sta $2006
    lda state
    cmp #PAUSE
    beq @@pause
    copy_panel credit_buf
    rts
@@pause:
    copy_panel $9C00
    ldx pause_cursor
    lda pause_hi,x
    sta $2006
    lda pause_lo,x
    sta $2006
    lda #1
    sta $2007
    rts
.endp
pause_hi:
.db $22,$22,$22,$23,$23
pause_lo:
.db $AA,$CA,$EA,$0A,$2A

; Supply a read-only snapshot to the selected visualizer. All currently
; unassigned visualizer IDs fall back to the generic five-strip renderer.
.public visual_init
.public visual_frame
.public visual_exit
.proc snapshot
    jsr mixer_get_muted_channels
    sta mute_mask
    jsr mixer_get_master_vol
    lsr
    lsr
    lsr
    lsr
    tax
    lda hex,x
    sta vol_digit
    lda #3
    sta channel
  - lda channel
    ; A note cut zeros a pulse or triangle period but leaves its volume
    ; envelope running. Noise uses its own pitch encoding.
    cmp #3
    beq @@volume
    jsr sound_get_channel_period
    sty offset
    ora offset
    beq @@store
    lda channel
@@volume:
    jsr sound_get_channel_volume
@@store:
    ldx channel
    sta levels,x
    dec channel
    bpl -
    lda $4015
    and #$10
    beq +
    lda #15
  + sta levels+4
    rts
.endp
hex:
.db "0123456789ABCDEF"

; Each resident entry has three pointers (init, frame, teardown).
; Unknown IDs select entry zero. Only draw_meters writes the PPU.
visual_init:
    jsr snapshot
    ldy #0
    beq dispatch
visual_frame:
    ldy #2
    bne dispatch
visual_exit:
    ldy #4
dispatch:
    ldx visual_id
    cpx #(hooks_end-hooks)/6
    bcc +
    ldx #0
  + tya
    clc
    adc hook_offsets,x
    tax
    lda hooks,x
    sta source
    lda hooks+1,x
    sta source+1
    jmp [source]
; Only the triangle strip changes. Keep all presets on the same cycle
; schedule. The renderer always stops at the fifteenth segment.
hook_offsets:
.db 0,6,12,18
hooks:
.dw generic_meters,generic_meters,noop
.dw triangle_x2,triangle_x2,noop
.dw triangle_x4,triangle_x4,noop
.dw triangle_x1_5,triangle_x1_5,noop
hooks_end:

generic_meters:
    lda levels+2
    nop
    nop
    jmp render_meters
triangle_x2:
    lda levels+2
    asl
    nop
    jmp render_meters
triangle_x4:
    lda levels+2
    asl
    asl
    jmp render_meters
triangle_x1_5:
    ldx levels+2
    lda triangle_scale,x
    jmp render_meters
triangle_scale:
.db 0,1,3,4,6,7,9,10,12,13,15,15,15,15,15,15
render_meters:
    pha
    ldx #0
    ldy #0
@@strip:
    lda masks,x
    and mute_mask
    beq +
    lda #2
  + sta meter_buf,y
    iny
    lda levels,x
    cpx #2
    bne +
    pla
  + sta offset
    lda #15
    sta channel
@@segment:
    lda channel
    cmp #4
    lda #5
    bcs +
    lda #6
  + dec offset
    ; Five cycles either way, independent of the displayed length.
    bmi @@empty
    jmp @@write
@@empty:
    lda #4
@@write:
    sta meter_buf,y
    iny
    dec channel
    bne @@segment
    inx
    cpx #5
    bne @@strip
    rts
masks:
.db 1,2,4,8,16

; Fixed size and destination for every strip. The final tile is on
; row 16. A visualizer cannot redirect an upload into the pause menu.
.proc draw_meters
    ldy #0
    ldx #0
@@display:
    lda meter_hi,x
    sta $2006
    lda meter_lo,x
    sta $2006
.rept 16
    lda meter_buf,y
    sta $2007
    iny
.endm
    inx
    cpx #5
    beq +
    jmp @@display
  + lda #$22
    sta $2006
    lda #$56
    sta $2006
    lda vol_digit
    sta $2007
    rts
.endp
meter_hi:
.db $21,$21,$21,$21,$22
meter_lo:
.db $0E,$4E,$8E,$CE,$0E
