; One-based song IDs in the catalog and bag. Cursors and pages are zero-based.
.proc input
    inc entropy
    jsr update_click
    lda state
    cmp #PLAY
    bne +
    jmp playing
  + cmp #LIST
    bne +
    jmp singles
  + cmp #PAUSE
    beq paused
    lda buttons
    and #$90
    beq @@move
    lda root_cursor
    sta mode
    cmp #SINGLE
    bne @@start
    lda #1
    sta highlighted
    sta state
    jsr locate
    jmp refresh
@@start:
    lda #1
    sta requested
    lda mode
    beq @@done
    lda entropy
    sta random
    jmp shuffle
@@move:
    lda root_cursor
    ldx #3
    jsr navigate
    sta root_cursor
@@done:
    rts
.endp

paused:
    lda buttons
    and #$40
    bne resume
    lda buttons
    and #$90
    beq move_pause
    lda pause_cursor
    beq resume
.ifdef AUTO_GAP_FRAMES
    ; Restart, previous, next and quit cancel any paused automatic gap.
    ldx #0
    stx gap_remaining
.endif
    cmp #1
    beq restart
    cmp #2
    beq previous
    cmp #3
    beq following
    jsr stop_click
    jsr visual_exit
    lda #0
    sta selection
    sta state
    lda mode
    cmp #SINGLE
    bne refresh
    inc state
    jsr locate
    jmp refresh

move_pause:
    lda pause_cursor
    ldx #5
    jsr navigate
    cmp pause_cursor
    beq +
    sta pause_cursor
    inc overlay
  + rts

resume:
    jsr stop_click
    lda #$0F
    sta $4015
    lda #PLAY
    sta state
    inc overlay
    jmp mixer_invalidate_period_save

refresh:
    jsr stop_click
    lda #1
    sta redraw
    rts

restart:
    lda selection
    sta requested
    rts

previous:
    lda mode
    cmp #SHUFFLE
    bne +
    ldx position
    bne @@dec
    ldx catalog
@@dec:
    dex
    jmp use_slot
  + lda selection
    sec
    sbc #1
    bne request
    lda catalog
    bne request

following:
    lda mode
    cmp #SHUFFLE
    bne +
    ldx position
    inx
    cpx catalog
    beq shuffle
    bne use_slot
  + lda selection
    jsr next_id
request:
    sta requested
    lda mode
    cmp #SINGLE
    bne +
    lda requested
    sta highlighted
  + rts

.proc next_id
    cmp catalog
    bcc +
    lda #0
  + clc
    adc #1
    rts
.endp

; Fisher-Yates. Scale an eight-bit draw to 0..X by taking the high
; byte of its product with X+1. Fixed eight steps, no retry loop.
shuffle:
    ldx catalog
  - txa
    sta bag-1,x
    dex
    bne -
    ldx catalog
    dex
    beq use_slot
@@swap:
    lda random
    asl
    asl
    sec
    adc random
    sta random
    sta product
    txa
    clc
    adc #1
    sta factor
    lda #0
    ldy #8
    lsr product
@@multiply:
    bcc +
    clc
    adc factor
  + ror
    ror product
    dey
    bne @@multiply
    tay
    lda bag,y
    pha
    lda bag,x
    sta bag,y
    pla
    sta bag,x
    dex
    bne @@swap
    lda bag
    cmp selection
    bne use_slot
    ldy bag+1
    sty bag
    sta bag+1
use_slot:
    stx position
    lda bag,x
    sta requested
    rts

; A = current row, X = row count.
.proc navigate
    sta new_row
    lda buttons
    and #$24
    beq +
    inc new_row
    cpx new_row
    bne @@moved
    lda #0
    sta new_row
    beq @@moved
  + lda buttons
    and #8
    beq @@done
    lda new_row
    bne +
    stx new_row
  + dec new_row
@@moved:
    jsr click
@@done:
    lda new_row
    rts
.endp

; Compute the containing page and row from the highlighted ID.
.proc locate
    lda highlighted
    sec
    sbc #1
    ldx #0
  - cmp #12
    bcc +
    sbc #12
    inx
    bne -
  + stx page
    sta row
    lda highlighted
    sec
    sbc row
    sta first_id
    rts
.endp

singles:
    lda buttons
    and #$90
    beq +
    lda highlighted
    sta requested
    rts
  + lda buttons
    and #$40
    beq +
    dec state
    jmp refresh
  + lda buttons
    and #$24
    beq +
    lda highlighted
    jsr next_id
    jmp highlight
  + lda buttons
    and #8
    beq +
    lda highlighted
    sec
    sbc #1
    bne highlight
    lda catalog
    bne highlight
  + lda catalog
    cmp #13
    bcc stationary
    lda buttons
    lsr
    bcc left_page
    lda first_id
    clc
    adc #12
    cmp catalog
    bcc add_row
    beq add_row
    lda #1
    bne add_row
left_page:
    lsr
    bcc stationary
    lda first_id
    cmp #1
    bne +
    lda #1
  - clc
    adc #12
    cmp catalog
    bcc -
    beq -
  + sec
    sbc #12
add_row:
    clc
    adc row
    cmp catalog
    bcc highlight
    lda catalog
highlight:
    cmp highlighted
    beq stationary
    sta highlighted
    lda page
    pha
    jsr locate
    pla
    cmp page
    beq +
    inc redraw
  + jmp click
stationary:
    rts

.proc playing
    lda buttons
    and #$10
    beq @@volume
    lda #0
    sta $4015
    sta pause_cursor
    lda #PAUSE
    sta state
    inc overlay
    rts
@@volume:
    lda buttons
    and #$C0
    beq @@mute
    cmp #$40
    beq @@down
    jsr mixer_get_master_vol
    cmp #$F0
    beq @@mute
    clc
    adc #$10
    bne @@set
@@down:
    jsr mixer_get_master_vol
    beq @@mute
    sec
    sbc #$10
    bne @@set
    jsr halt_sample
    lda #0
@@set:
    jsr mixer_set_master_vol
@@mute:
    lda buttons
    and #$2F
    beq @@done
    and #$0F
    tax
    lda reversed,x
    sta changes
    lda buttons
    and #$20
    lsr
    ora changes
    sta changes
    jsr mixer_get_muted_channels
    eor changes
    jsr mixer_set_muted_channels
    and changes
    and #$10
    bne halt_sample
@@done:
    rts
.endp
; Up, Down, Left, Right map to bits 0, 1, 2, 3 respectively.
reversed:
.db 0,8,4,12,2,10,6,14,1,9,5,13,3,11,7,15
halt_sample:
    lda #$0F
    sta $4015
    rts

; One independent pulse. No song or mixer state is touched.
.proc click
    lda #1
    sta $4015
    lda #$78
    sta $4000
    lda #8
    sta $4001
    lda #$70
    sta $4002
    lda #0
    sta $4003
    lda #4
    sta ringing
    rts
.endp

.proc update_click
    lda ringing
    beq @@done
    dec ringing
    beq stop_click
    lda #$50
    sta $4002
@@done:
    rts
.endp
stop_click:
    lda #0
    sta ringing
    lda #$30
    sta $4000
    rts
