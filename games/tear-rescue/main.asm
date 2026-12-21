;
;    Copyright (C) 2009 Kent Hansen.
;
;    This program is free software; you can redistribute it and/or modify
;    it under the terms of the GNU General Public License as published by
;    the Free Software Foundation; either version 3 of the License, or
;    (at your option) any later version.
;
;    This program is distributed in the hope that it will be useful,
;    but WITHOUT ANY WARRANTY; without even the implied warranty of
;    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
;    GNU General Public License for more details.
;
;    You should have received a copy of the GNU General Public License
;    along with this program.  If not, see <http://www.gnu.org/licenses/>.
;

.include <common/progbuf.h>
.include <common/joypad.h>
.include <common/ppu.h>
.include <common/ppubuffer.h>
.include <common/palette.h>
.include <common/ldc.h>
.include <common/fixedpoint.h>
.include <common/ptr.h>
.include <common/sprite.h>
.include <common/tablecall.h>
.include <sound/sound.h>
.include <sound/mixer.h>

.dataseg zeropage

timer .db

t0 .db
t1 .db
px .db
py .db

tp .ptr
current_object .ptr
kill_me .byte
.public life_count .byte
last_tear_pos .byte
active_tears_count .byte
.public saved_tears_count .byte
time_remaining_tick .byte
.public time_remaining .word
speech_bubble_tick .byte
speech_bubble_pos .byte
frame_tick .byte
stage .byte[3]
score .byte[3]
saved_tear_score_addr .ptr

GRAVITATION equ $20
TEARS_PER_LEVEL equ 90
TIME_PER_LEVEL equ 400
TIME_REMAINING_RESOLUTION equ 40
EGO_VERTICAL_EXTENT equ 12

; division-related
; ### move to its own file
AC0 .db  ; initial dividend & resulting quotient
AC1 .db
AC2 .db
XTND0 .db  ; remainder
XTND1 .db
XTND2 .db
AUX0 .db  ; divisor
AUX1 .db
AUX2 .db
TMP0 .db
Count .db

EGO_STANDING equ 0
EGO_RUNNING equ 1
EGO_FALLING equ 2
EGO_JUMPING equ 3
EGO_DYING equ 4

.struc ego_type
x_pos .byte
y_pos .fp_16_8
y_speed .fp_8_8
direction .byte
state .byte
tick .byte
frame .byte
horizontal_extent .byte
.ends

ego .ego_type

.struc object
tick .byte
x_pos .fp_8_8
y_pos .fp_8_8
next .ptr
.ends

.dataseg

MAX_OBJECTS .equ 16
objects_arena .object[MAX_OBJECTS]
objects_head .ptr
objects_free_head .ptr

.codeseg

.public genesis

.extrn bitmasktable:byte
.extrn sound_status:byte

; The title fades to zero. Reset the mixer on each cue so the next song
; starts at full volume and any effect from the last scene is stopped.
.proc play_cue
    pha
    jsr sound_init
    pla
    jmp start_song
.endp

.proc on_note
    rts
.endp

.proc init_ppu
    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #(PPU_CTRL0_SPRITE_SIZE_8x8 | PPU_CTRL0_BG_TABLE_0000 | PPU_CTRL0_SPRITE_TABLE_1000)
    sta ppu.ctrl0
    lda #6 ; clip off
    sta ppu.ctrl1
    rts
.endp

.proc genesis
    ldcay on_note
    jsr set_play_note_callback
    jsr init_ppu
    jmp title_init
;    jmp level_init
.endp

.proc title_init
    jsr screen_off

    lda #0
    sta sound_status
    sta ppu.scroll_x
    jsr game_init

    lda #0
    jsr fill_all_nametables

    ldcay @@title_data
    jsr write_ppu_data_at
    ldcay @@title_palette
    jsr set_palette
    jsr write_palette

    lda #239
    sta ppu.scroll_y

    lda #1 : jsr play_cue

    jsr screen_on
    progbuf_load scroll_title
    jmp progbuf_push

.charmap "song.tbl"
@@title_data:
.incbin "title.dat"
.db $23,$25,21
.char "2022 SNOWBRO SOFTWARE"
.db $23,$69,14
.char "MADE IN NORWAY"

.db $23,$C0,$68,$55
.db 0

@@title_palette:
.db $0F,$08,$18,$39
.db $0F,$01,$11,$31
.db $0F,$0F,$21,$30
.db $0F,$11,$21,$31
.db $0F,$11,$21,$31
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28
.endp

push_start_button_data:
.db $22,$C7,17
.char "PUSH START BUTTON"
.db 0
erase_push_start_button_data:
.db $22,$C7,$51,$00
.db 0

.proc scroll_title
    jsr reset_sprites
    lda joypad0_posedge
    and #JOYPAD_BUTTON_START
    beq @@10
    lda #0 : sta ppu.scroll_y
    beq @@go_title
    @@10:
    dec ppu.scroll_y
    beq @@go_title
    progbuf_load scroll_title
    jmp progbuf_push
    @@go_title:
    ldcay push_start_button_data
    jsr copy_string_to_ppu_buffer
    progbuf_load title_main
    jmp progbuf_push
.endp

.proc title_main
    jsr reset_sprites
    lda joypad0_posedge
    and #JOYPAD_BUTTON_START
    bne @@start
    jsr update_title_palette
    progbuf_load title_main
    jmp progbuf_push
    @@start:
    lda #128 : sta timer
    lda #2 : ldx #4 : jsr start_sfx
    progbuf_load fade_out_title
    jmp progbuf_push
.endp

.proc update_title_palette
    inc frame_tick
    lda frame_tick
    and #$1F
    beq +
    rts
  + ldy #$3F
    lda #$07
    ldx #1
    jsr begin_ppu_string
    lda frame_tick
    lsr
    lsr
    lsr
    lsr
    lsr
    tay
    lda @@palette_color,y
    sta ppu_buffer,x
    inx
    jmp end_ppu_string
@@palette_color:
; The release took the last four entries from the code after the table.
; Keep that eight-color cycle independent of instruction layout.
.db $11,$13,$37,$35,$A5,$D0,$29,$A9
.endp

.proc fade_out_title
    lda timer
    and #$0F
    bne @@10
    lda timer
    and #$10
    bne @@20
    ldcay erase_push_start_button_data
    jsr copy_string_to_ppu_buffer
    jmp @@10
    @@20:
    ldcay push_start_button_data
    jsr copy_string_to_ppu_buffer
    @@10:
    dec timer
    beq @@done
    lda timer
    asl
    and #$F0
    jsr mixer_set_master_vol
    progbuf_load fade_out_title
    jmp progbuf_push
    @@done:
    progbuf_load start_game
    jmp progbuf_push
.endp

.proc start_game
    jsr screen_off
    jsr fill_nametable_0_0
    ldcay @@intro_data
    jsr write_ppu_data_at
    jsr screen_on
    lda #200 : sta timer
    progbuf_load intro_wait
    jmp progbuf_push

@@intro_data:
.db $21,$0A,11
.char "YOU ARE THE"
.db $21,$46,20
.char "EMPLOYEE OF THE TEAR"
.db $21,$C9,13
.char "YOUR MISSION:"
.db $22,$48,16
.char "SAVE THE TEARS!!"
.db $22,$AA,$82,$40,$50
.db $22,$AC,$82,$40,$50
.db $22,$AE,$82,$40,$50
.db $22,$B0,$82,$40,$50
.db $22,$B2,$82,$40,$50
.db $22,$B4,$82,$40,$50
.db $23,$E8,$48,$FF
.db 0
.endp

.proc intro_wait
    dec timer
    beq @@timer_done
    progbuf_load intro_wait
    jmp progbuf_push
    @@timer_done:
    jsr game_init
    jmp level_init
.endp

.proc game_init
    lda #1
    sta stage+0
    lda #0
    sta stage+1
    sta stage+2
    sta score+0
    sta score+1
    sta score+2
    lda #3
    sta life_count
    rts
.endp

.proc level_init
    jsr screen_off
    jsr fill_nametable_0_0

    lda #0
    sta ppu.scroll_x
    sta ppu.scroll_y
    sta time_remaining_tick
    sta active_tears_count
    sta saved_tears_count
    sta last_tear_pos
    sta speech_bubble_pos
    dec last_tear_pos
    dec speech_bubble_pos

    lda #<TIME_PER_LEVEL : sta time_remaining+0
    lda #>TIME_PER_LEVEL : sta time_remaining+1

    ldcay @@level_data
    jsr write_ppu_data_at
    ldcay @@level_palette
    jsr set_palette
    jsr write_palette

    lda #128 : sta ego.x_pos
    lda #1 : sta ego.y_pos.int.hi
    lda #160 : sta ego.y_pos.int.lo
    lda #0
    sta ego.y_pos.frac
    sta ego.y_speed.int
    sta ego.y_speed.frac
    sta ego.direction
    lda #EGO_FALLING : sta ego.state
    lda #6 : sta ego.horizontal_extent

    jsr initialize_objects

    jsr print_time_remaining
    jsr print_saved_tears_count
    jsr print_stage
    jsr print_score

    lda #2 : jsr play_cue

    jsr screen_on
    lda #160 : sta timer
    progbuf_load get_ready
    jmp progbuf_push

@@level_palette:
.db $21,$20,$1A,$09
.db $21,$0F,$26,$06
.db $21,$0F,$35,$15
.db $21,$08,$18,$15
.db $21,$0F,$16,$18
.db $21,$0F,$30,$18
.db $21,$01,$22,$31
.db $21,$06,$16,$26

@@level_data:
.db $20,$E0,$4E,$02
.db $20,$F2,$4E,$02
.db $21,$C8,$50,$02
.db $21,$E0,$44,$02
.db $21,$FC,$44,$02
.db $22,$A0,$4C,$02
.db $22,$B4,$4C,$02
.db $23,$60,$60,$03
.db $23,$80,$60,$03
.db $23,$A0,$60,$03

.db $20,$4A,$06
.char "STAGE="
.db $20,$8A,$06
.char "SCORE="
.db $22,$2C,$06
.char "TEARS="
.db $22,$4C,$05
.char "TIME="

.db $23,$C0,$48,$AA
.db $23,$C8,$48,$0A
.db $23,$D0,$48,$AA
.db $23,$D8,$48,$0A
.db $23,$E0,$48,$AA
.db $23,$E8,$48,$A0

.db $23,$F0,$48,$5A
.db $23,$F8,$48,$55
.db 0

.char "MADE BY KENT HANSEN"
.endp

.proc get_ready
    jsr reset_sprites
    lda timer
    and #$07
    bne @@20
    lda timer
    and #$18
    beq @@30
    ldcay @@get_ready_data
    ldx #13
    jsr copy_bytes_to_ppu_buffer
    jmp @@20
    @@30:
    ldcay @@erase_get_ready_data
    ldx #4
    jsr copy_bytes_to_ppu_buffer
    @@20:
    lda timer
    beq @@10
    dec timer
    progbuf_load get_ready
    jmp progbuf_push
    @@10:
    progbuf_load level_main
    jmp progbuf_push
@@get_ready_data:
.db $21,$6B,10
.char "GET READY!"
@@erase_get_ready_data:
.db $21,$6B,$4A,$00
.endp

.proc initialize_objects
    lda #>objects_arena
    sta objects_free_head.hi
    sta tp.hi
    lda #<objects_arena
    sta objects_free_head.lo
    sta tp.lo
    ldy #object::next
    ldx #MAX_OBJECTS-1
    @@10:
    clc
    adc #sizeof object
    sta [tp],y ; next.lo
    iny
    pha ; next.lo
    lda tp.hi
    adc #0
    sta [tp],y ; next.hi
    sta tp.hi
    pla ; next.lo
    sta tp.lo
    dey
    dex
    bne @@10
    lda #0
    sta [tp],y ; next.lo
    iny
    sta [tp],y ; next.hi
    sta objects_head.lo
    sta objects_head.hi
    rts
.endp

.proc allocate_object
    ; take the first object from free list
    lda objects_free_head.lo
    sta tp.lo
    lda objects_free_head.hi
    sta tp.hi
    ora tp.lo
    bne @@10
    ; out of memory
    brk
    @@10:
    ldy #object::next
    ; make free next the new free head
    lda [tp],y ; next.lo
    iny
    sta objects_free_head.lo
    lda [tp],y ; next.hi
    sta objects_free_head.hi
    ; make old objects head the next object
    lda objects_head.hi
    sta [tp],y ; next.hi
    dey
    lda objects_head.lo
    sta [tp],y ; next.lo
    ; make allocated object the new objects head
    lda tp.lo
    sta objects_head.lo
    lda tp.hi
    sta objects_head.hi
    rts
.endp

.proc update_objects
    lda objects_head.hi
    sta current_object.hi
    lda objects_head.lo
    sta current_object.lo
    pha
    ; clear the objects list
    lda #0
    sta objects_head.lo
    sta objects_head.hi
    pla
    @@object_loop:
    ora current_object.hi
    beq @@exit

    jsr update_object

    ldy #object::next
    lda [current_object],y ; next.lo
    iny
    pha ; next.lo
    lda [current_object],y ; next.hi
    pha ; next.hi
    lsr kill_me
    bcc @@keep_object
  ; move to free list
    lda objects_free_head.hi
    sta [current_object],y ; next.hi
    dey
    lda objects_free_head.lo
    sta [current_object],y ; next.lo
    lda current_object.lo
    sta objects_free_head.lo
    lda current_object.hi
    sta objects_free_head.hi

    pla ; next.hi
    sta current_object.hi
    pla ; next.lo
    sta current_object.lo
    jmp @@object_loop

    @@keep_object:
    ; make current object new head of objects
    lda objects_head.hi
    sta [current_object],y ; next.hi
    dey
    lda objects_head.lo
    sta [current_object],y ; next.lo
    lda current_object.lo
    sta objects_head.lo
    lda current_object.hi
    sta objects_head.hi

    pla ; next.hi
    sta current_object.hi
    pla ; next.lo
    sta current_object.lo
    jmp @@object_loop

    @@exit:
    rts
.endp

.proc draw_object
    ldy #0
    lda [current_object],y ; tick
    clc : adc #1
    sta [current_object],y ; tick
    lsr
    lsr
    and #15
    tax
    iny
    lda [current_object],y ; pos_x.int
    sta t0
    iny
    iny
    lda [current_object],y ; pos_y.int
    sta t1
    jsr next_sprite_index
    tay
    lda @@tear_top_tile,x
    sta sprites.tile,y
    lda @@tear_top_attr,x
    sta sprites.attr,y
    lda t1
    sec
    sbc #8
    sta sprites._y,y
    lda t0
    sec
    sbc #4
    sta sprites._x,y
    jsr next_sprite_index
    tay
    lda @@tear_bottom_tile,x
    sta sprites.tile,y
    lda @@tear_bottom_attr,x
    sta sprites.attr,y
    lda t1
    sta sprites._y,y
    lda t0
    sec
    sbc #4
    sta sprites._x,y
    rts
@@tear_top_tile:
.db $90,$91,$92,$93,$94,$95,$96,$97,$97,$96,$95,$94,$93,$92,$91,$90
@@tear_bottom_tile:
.db $A0,$A1,$A2,$A3,$A4,$A5,$A6,$A7,$A7,$A6,$A5,$A4,$A3,$A2,$A1,$A0
@@tear_top_attr:
.db 2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2
@@tear_bottom_attr:
.db 2,2,2,2,2,2,2,2,2,2,2,2,2,2,2,2
.endp

.proc update_object
    ; check X collision
    ldy #(object::x_pos + fp_8_8::int)
    lda [current_object],y
    sec
    sbc ego.x_pos
    bcs @@10
    eor #$FF
    clc
    adc #1
    @@10:
    cmp ego.horizontal_extent
    bcs @@20
    ; check Y collision
    ldy #(object::y_pos + fp_8_8::int)
    lda [current_object],y
    sec
    sbc ego.y_pos.int.lo
    bcs @@30
    eor #$FF
    clc
    adc #1
    @@30:
    cmp #EGO_VERTICAL_EXTENT
    bcs @@20
    ; saved the tear!
    inc saved_tears_count
    dec active_tears_count
    tya
    pha
    lda #0 : sta speech_bubble_tick
    jsr update_speech_bubble ; erase bubble
    lda #10 : ldx #4 : jsr start_sfx
    jsr print_saved_tears_count
    jsr add_to_score
    pla
    tay
    inc kill_me
    rts
    @@20:
    jsr draw_object
    rts
.endp

.proc add_to_score
    lda #50
    clc
    adc score+0
    sta score+0
    lda score+1
    adc #0
    sta score+1
    lda score+2
    adc #0
    sta score+2
    jmp print_score
.endp

.proc print_saved_tears_count
    lda saved_tears_count : sta AC0
    lda #0 : sta AC1
    lda #0 : sta AC2
    ldx #2 : lda #$22 : ldy #$32
    jmp print_value
.endp

.proc print_stage
    lda stage+0 : sta AC0
    lda stage+1 : sta AC1
    lda stage+2 : sta AC2
    ldx #6 : lda #$20 : ldy #$50
    jmp print_value
.endp

.proc print_score
    lda score+0 : sta AC0
    lda score+1 : sta AC1
    lda score+2 : sta AC2
    ldx #6 : lda #$20 : ldy #$90
    jmp print_value
.endp

.proc print_time_remaining
    lda time_remaining+0 : sta AC0
    lda time_remaining+1 : sta AC1
    lda #0 : sta AC2
    ldx #3 : lda #$22 : ldy #$51
    jmp print_value
.endp

; AC0, AC1, AC2 = value to print
; X = # of digits to output
; A = PPU high address
; Y = PPU low address
.proc print_value
    stx     Count
    ldx     ppu_buffer_offset
    sta     ppu_buffer,x
    inx
    tya
    sta     ppu_buffer,x
    inx
    lda     Count
    sta     ppu_buffer,x
    inx
    lda     #10
    sta     AUX0
    lda     #0
    sta     AUX1
    sta     AUX2
    ldy     Count
    cpy     #0
    bne     +
    ; figure out how many digits to print
  - iny
    cpy     #7
    beq     +
    lda     AC0
    sec
    sbc     @@DecPos0-1,y
    lda     AC1
    sbc     @@DecPos1-1,y
    lda     AC2
    sbc     @@DecPos2-1,y
    bcs     -
  + sty     Count
  - jsr     divide
    lda     XTND0
    pha
    dey
    bne     -
  - pla
    ora     #$D0
    sta     ppu_buffer,x
    inx
    iny
    cpy     Count
    bne     -
    jmp     end_ppu_string
@@DecPos0:
.db $0A,$64,$E8,$10,$A0,$40
@@DecPos1:
.db $00,$00,$03,$27,$86,$42
@@DecPos2:
.db $00,$00,$00,$00,$01,$0F
.endp

.proc divide
    txa
    pha
    tya
    pha
    ldy #24      ; bitwidth
    lda #0
    sta XTND0
    sta XTND1
    sta XTND2
  - asl AC0      ;DIVIDEND/2, CLEAR QUOTIENT BIT
    rol AC1
    rol AC2
    rol XTND0
    rol XTND1
    rol XTND2
    lda XTND0    ;TRY SUBTRACTING DIVISOR
    sec
    sbc AUX0
    sta TMP0
    lda XTND1
    sbc AUX1
    tax
    lda XTND2
    sbc AUX2
    bcc +    ;TOO SMALL, QBIT=0
    stx XTND1    ;OKAY, STORE REMAINDER
    sta XTND2
    lda TMP0
    sta XTND0
    inc AC0      ;SET QUOTIENT BIT = 1
  + dey          ;NEXT STEP
    bne -
    pla
    tay
    pla
    tax
    rts
.endp

.if 0
.proc draw_ego_center
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda ego.x_pos
    sec
    sbc #4
    sta sprites._x,x
    lda #$8F
    sta sprites.tile,x
    lda #3
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_left_edge
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sta sprites._y,x
    lda ego.x_pos
    sec
    sbc ego.horizontal_extent
    sta sprites._x,x
    lda #$9F
    sta sprites.tile,x
    lda #3
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_right_edge
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sta sprites._y,x
    lda ego.x_pos
    clc
    adc ego.horizontal_extent
    sta sprites._x,x
    lda #$9F
    sta sprites.tile,x
    lda #3
    sta sprites.attr,x
    rts
.endp
.endif

.proc draw_ego
;    jsr draw_ego_center
;    jsr draw_ego_left_edge
;    jsr draw_ego_right_edge
    lda ego.state
    jsr table_call
TC_SLOT draw_ego_standing
TC_SLOT draw_ego_running
TC_SLOT draw_ego_jumping
TC_SLOT draw_ego_jumping
TC_SLOT draw_ego_dying
.endp

.proc draw_ego_dying
    lda ego.direction
    beq draw_ego_dying_right
    jmp draw_ego_dying_left
.endp

.proc draw_ego_dying_right
; upper left
    lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    bcc +
    sta sprites._y,x
    lda #$0D
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; top middle
    jsr next_sprite_index
    tax
    lda #$0C
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle left
  + lda ego.y_pos.int.hi
    bne ++
    jmp +
 ++ jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #5
    bcs ++
    jmp +
 ++ sta sprites._y,x
    lda #$1E
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #17
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$1D
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$1C
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle right right
    jsr next_sprite_index
    tax
    lda #$1E
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #5
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$2E
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #$41
    sta sprites.attr,x
; bottom left
  + jsr next_sprite_index
    tax
    lda #$2D
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$2C
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$50
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom bottom left
    jsr next_sprite_index
    tax
    lda #$0E
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_dying_left
; upper left
    lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    bcc +
    sta sprites._y,x
    lda #$0C
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda #0
    sta sprites.attr,x
; top middle
    jsr next_sprite_index
    tax
    lda #$0D
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle left
  + lda ego.y_pos.int.hi
    bne ++
    jmp +
 ++ jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #5
    bcs ++
    jmp +
 ++ sta sprites._y,x
    lda #$1E
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #17
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$1C
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$1D
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle right right
    jsr next_sprite_index
    tax
    lda #$1E
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #5
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$2E
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #6
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #1
    sta sprites.attr,x
; bottom left
  + jsr next_sprite_index
    tax
    lda #$2C
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$2D
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom left left
    jsr next_sprite_index
    tax
    lda #$50
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #17
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom bottom right
    jsr next_sprite_index
    tax
    lda #$0E
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #3
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_jumping
    lda ego.direction
    beq draw_ego_jumping_right
    jmp draw_ego_jumping_left
.endp

.proc draw_ego_jumping_right
; upper left
    lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    bcc +
    sta sprites._y,x
    lda #$32
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; top middle
    jsr next_sprite_index
    tax
    lda #$31
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$30
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; left hand
    jsr next_sprite_index
    tax
    lda #$30
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #17
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #11
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle middle
  + lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #4
    bcc +
    sta sprites._y,x
    lda #$42
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$41
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$2F
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #$41
    sta sprites.attr,x
; bottom left
  + jsr next_sprite_index
    tax
    lda #$52
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$51
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$50
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; left foot
    jsr next_sprite_index
    tax
    lda #$40
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #9
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_jumping_left
; upper left
    lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    bcc +
    sta sprites._y,x
    lda #$30
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #15
    sta sprites._x,x
    lda #0
    sta sprites.attr,x
; top middle
    jsr next_sprite_index
    tax
    lda #$31
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$32
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; right hand
    jsr next_sprite_index
    tax
    lda #$30
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #9
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #11
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle middle
  + lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #4
    bcc +
    sta sprites._y,x
    lda #$41
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #7
    sta sprites._x,x
    lda #0
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$42
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$2F
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #1
    sta sprites.attr,x
; bottom left
  + jsr next_sprite_index
    tax
    lda #$50
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #15
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$51
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #7
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$52
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; right foot
    jsr next_sprite_index
    tax
    lda #$40
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #1
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_running
    lda ego.direction
    beq draw_ego_running_right
    jmp draw_ego_running_left
.endp

.proc draw_ego_running_right
    jsr draw_ego_running_right_frame
    inc ego.tick
    lda ego.tick
    cmp #10
    bcc @@10
    lda #0
    sta ego.tick
    inc ego.frame
    lda ego.frame
    cmp #4
    bcc @@10
    lda #0
    sta ego.frame
    @@10:
    rts
.endp

.proc draw_ego_running_right_frame
    lda ego.frame
    jsr table_call
TC_SLOT draw_ego_running_right_frame_0 ; 0
TC_SLOT draw_ego_running_right_frame_1 ; 1
TC_SLOT draw_ego_running_right_frame_0 ; 2
TC_SLOT draw_ego_running_right_frame_2 ; 3
.endp

.proc draw_ego_running_right_frame_0
; upper left
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$08
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$07
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle left left
    jsr next_sprite_index
    tax
    lda #$06
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #16
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle left
    jsr next_sprite_index
    tax
    lda #$18
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$17
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$28
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$27
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$00
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #3
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #$41
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_running_right_frame_1
; upper left
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$05
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$01
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle left
    jsr next_sprite_index
    tax
    lda #$16
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #16
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$15
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$14
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$26
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #16
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$25
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$24
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$00
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #3
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$41
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_running_right_frame_2
; upper left
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$02
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$01
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle left
    jsr next_sprite_index
    tax
    lda #$13
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #16
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$12
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$11
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$10
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$23
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #16
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$22
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$21
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$00
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #3
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$41
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_running_left
    jsr draw_ego_running_left_frame
    inc ego.tick
    lda ego.tick
    cmp #10
    bcc @@10
    lda #0
    sta ego.tick
    inc ego.frame
    lda ego.frame
    cmp #4
    bcc @@10
    lda #0
    sta ego.frame
    @@10:
    rts
.endp

.proc draw_ego_running_left_frame
    lda ego.frame
    jsr table_call
TC_SLOT draw_ego_running_left_frame_0 ; 0
TC_SLOT draw_ego_running_left_frame_1 ; 1
TC_SLOT draw_ego_running_left_frame_0 ; 2
TC_SLOT draw_ego_running_left_frame_2 ; 3
.endp

.proc draw_ego_running_left_frame_0
; upper left
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$07
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda #0
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$08
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle left
    jsr next_sprite_index
    tax
    lda #$17
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$18
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle right right
    jsr next_sprite_index
    tax
    lda #$06
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$27
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$28
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$00
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #5
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #1
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_running_left_frame_1
; upper left
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$01
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda #0
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$05
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle left
    jsr next_sprite_index
    tax
    lda #$14
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$15
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$16
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$24
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$25
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$26
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$00
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #5
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #1
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_running_left_frame_2
; upper left
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$01
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda #0
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$02
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle left
    jsr next_sprite_index
    tax
    lda #$10
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #16
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$11
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$12
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$13
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$21
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$22
    sta sprites.tile,x
    lda ego.x_pos
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$23
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #8
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    lda #$00
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #5
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #1
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_standing
    lda ego.direction
    beq draw_ego_standing_right
    jmp draw_ego_standing_left
.endp

.proc draw_ego_standing_right
; upper left
    lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    bcc +
    sta sprites._y,x
    lda #$0B
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #11
    sta sprites._x,x
    lda #$40
    sta sprites.attr,x
; top middle
    jsr next_sprite_index
    tax
    lda #$0A
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #3
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$09
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #5
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle left
  + jsr next_sprite_index
    tax
    lda #$1B
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #11
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$1A
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #3
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$19
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #5
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$2B
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #11
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$2A
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #3
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$29
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #5
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #$40
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    inc ego.tick
    lda ego.tick
    cmp #100
    bcc @@eyes_open
    cmp #130
    bcc @@eyes_closed
    lda #0 : sta ego.tick
    beq @@eyes_open
    @@eyes_closed:
    lda #$20
    bne @@draw_eyes
    @@eyes_open:
    lda #$00
    @@draw_eyes:
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #2
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #$41
    sta sprites.attr,x
    rts
.endp

.proc draw_ego_standing_left
; upper left
    lda ego.y_pos.int.hi
    beq +
    jsr next_sprite_index
    tax
    lda ego.y_pos.int.lo
    sec
    sbc #12
    bcc +
    sta sprites._y,x
    lda #$09
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #12
    sta sprites._x,x
    lda #0
    sta sprites.attr,x
; top middle
    jsr next_sprite_index
    tax
    lda #$0A
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; upper right
    jsr next_sprite_index
    tax
    lda #$0B
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #12
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle left
  + jsr next_sprite_index
    tax
    lda #$19
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #12
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle middle
    jsr next_sprite_index
    tax
    lda #$1A
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; middle right
    jsr next_sprite_index
    tax
    lda #$1B
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom left
    jsr next_sprite_index
    tax
    lda #$29
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #12
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom middle
    jsr next_sprite_index
    tax
    lda #$2A
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; bottom right
    jsr next_sprite_index
    tax
    lda #$2B
    sta sprites.tile,x
    lda ego.x_pos
    clc
    adc #4
    sta sprites._x,x
    lda ego.y_pos.int.lo
    clc
    adc #4
    sta sprites._y,x
    lda #0
    sta sprites.attr,x
; face
    jsr next_sprite_index
    tax
    inc ego.tick
    lda ego.tick
    cmp #100
    bcc @@eyes_open
    cmp #130
    bcc @@eyes_closed
    lda #0 : sta ego.tick
    beq @@eyes_open
    @@eyes_closed:
    lda #$20
    bne @@draw_eyes
    @@eyes_open:
    lda #$00
    @@draw_eyes:
    sta sprites.tile,x
    lda ego.x_pos
    sec
    sbc #5
    sta sprites._x,x
    lda ego.y_pos.int.lo
    sec
    sbc #6
    sta sprites._y,x
    lda #1
    sta sprites.attr,x
    rts
.endp

.proc check_ego_jump
    lda joypad0_posedge
    and #JOYPAD_BUTTON_A
    bne @@jump
    rts
    @@jump:
    lda #EGO_JUMPING
    sta ego.state
    lda #-4 : sta ego.y_speed.int
    lda #0  : sta ego.y_speed.frac
    ldx #4 : lda #0 : jmp start_sfx
.endp

collision_data:
; 32x28 tiles, 1 bit per tile (0=passthrough, 1=solid)
; ==> (32*28)/8 = 112 bytes per level
; 32/8 = 4 bytes per row
; byte offset:
; (Y / 8) * 4 + (X / 8 / 8)
; bit offset:
; (X / 8) & 7
; %0yyyyy00 + %xx000000
; lda x : rol : rol : rol : and #3
; lda y : lsr : and #$7C
; lda x : lsr : lsr : lsr : and #7 : tax : lda bitmasktable,x
; lda [level_data],y : and bitmasktable,x
; bne @@solid
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $FF,$3F,$FC,$FF
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$FF,$FF,$00
.db $0F,$00,$00,$F0
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $FF,$0F,$F0,$FF
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $00,$00,$00,$00
.db $FF,$FF,$FF,$FF

.proc check_collision
    lda py
    and #%11111000
    lsr
    sta t0
    lda px
    and #%11000000
    rol : rol : rol
    ora t0
    tay
    lda collision_data,y
    sta t0
    lda px
    and #%00111000
    lsr : lsr : lsr
    tax
    lda bitmasktable,x
    and t0
    bne @@collide
    clc
    rts
    @@collide:
    sec
    rts
.endp

.proc check_collision_below
    jsr check_collision_below_left
    bcc @@10
    rts
    @@10:
    jmp check_collision_below_right
.endp

.proc check_collision_below_left
    lda ego.y_pos.int.lo
    clc
    adc #(EGO_VERTICAL_EXTENT+1)
    sta py
    lda ego.x_pos
    sec
    sbc ego.horizontal_extent
    sta px
    jmp check_collision
.endp

.proc check_collision_below_right
    lda ego.y_pos.int.lo
    clc
    adc #(EGO_VERTICAL_EXTENT+1)
    sta py
    lda ego.x_pos
    clc
    adc ego.horizontal_extent
    sta px
    jmp check_collision
.endp

.proc check_collision_above_left
    lda ego.y_pos.int.hi
    bne @@10
    clc
    rts
    @@10:
    lda ego.y_pos.int.lo
    sec
    sbc #EGO_VERTICAL_EXTENT
    bcs @@20
    rts
    @@20:
    sta py
    lda ego.x_pos
    sec
    sbc ego.horizontal_extent
    sta px
    jmp check_collision
.endp

.proc check_collision_above_right
    lda ego.y_pos.int.hi
    bne @@10
    clc
    rts
    @@10:
    lda ego.y_pos.int.lo
    sec
    sbc #EGO_VERTICAL_EXTENT
    bcs @@20
    rts
    @@20:
    sta py
    lda ego.x_pos
    clc
    adc ego.horizontal_extent
    sta px
    jmp check_collision
.endp

.proc check_collision_above
    jsr check_collision_above_left
    bcc @@10
    rts
    @@10:
    jmp check_collision_above_right
.endp

.proc update_ego
    jsr update_ego_state
    jmp draw_ego
.endp

.proc update_ego_state
    lda ego.state
    jsr table_call
TC_SLOT update_ego_standing
TC_SLOT update_ego_running
TC_SLOT update_ego_falling
TC_SLOT update_ego_jumping
TC_SLOT update_ego_dying
.endp

.proc update_ego_dying
    inc ego.tick
    rts
.endp

.proc update_ego_standing
    lda joypad0
    and #JOYPAD_BUTTON_LEFT
    bne @@run_left
    lda joypad0
    and #JOYPAD_BUTTON_RIGHT
    bne @@run_right
    beq @@check_jump

    @@run_left:
    lda #-1 : sta ego.direction
    dec ego.x_pos
    lda #0
    sta ego.tick
    sta ego.frame
    inc ego.state ; EGO_RUNNING
    bne @@check_jump

    @@run_right:
    lda #0 : sta ego.direction
    inc ego.x_pos
    inc ego.state ; EGO_RUNNING
    lda #0
    sta ego.tick
    sta ego.frame

    @@check_jump:
    lda joypad0_posedge
    and #JOYPAD_BUTTON_A
    beq @@check_fall
    ; jump!
    jmp start_jumping

    @@check_fall:
    jsr check_collision_below
    bcc @@start_falling
    rts
    @@start_falling:
    lda #6 : sta ego.horizontal_extent
    lda #EGO_FALLING: sta ego.state
    rts
.endp

.proc start_jumping
    lda #EGO_JUMPING : sta ego.state
    lda #6 : sta ego.horizontal_extent
    lda #-4 : sta ego.y_speed.int
    lda #0  : sta ego.y_speed.frac
    ldx #4 : lda #0
    jmp start_sfx
.endp

.proc update_ego_running
    lda joypad0
    and #JOYPAD_BUTTON_LEFT
    bne @@run_left
    lda joypad0
    and #JOYPAD_BUTTON_RIGHT
    bne @@run_right
    dec ego.state ; EGO_STANDING
    beq @@check_jump

    @@run_left:
    dec ego.x_pos
    lda #-1 : sta ego.direction
    bmi @@check_jump

    @@run_right:
    lda #0 : sta ego.direction
    inc ego.x_pos

    @@check_jump:
    lda joypad0_posedge
    and #JOYPAD_BUTTON_A
    beq @@check_fall
    ; jump!
    jmp start_jumping

    @@check_fall:
    jsr check_collision_below
    bcc @@start_falling
    rts

    @@start_falling:
    lda #6 : sta ego.horizontal_extent
    inc ego.state ; EGO_FALLING
    rts
.endp

.proc update_ego_jumping
    lda joypad0
    and #JOYPAD_BUTTON_LEFT
    bne @@move_left
    lda joypad0
    and #JOYPAD_BUTTON_RIGHT
    bne @@move_right
    beq @@apply_gravity

    @@move_left:
    dec ego.x_pos
    lda #-1 : sta ego.direction
    bmi @@apply_gravity

    @@move_right:
    lda #0 : sta ego.direction
    inc ego.x_pos

    @@apply_gravity:
    lda #GRAVITATION
    clc
    adc ego.y_speed.frac
    sta ego.y_speed.frac
    lda ego.y_speed.int
    adc #0
    sta ego.y_speed.int
    bmi @@not_falling
    ; start falling
    dec ego.state ; EGO_FALLING
    bpl apply_y_speed

    @@not_falling:
    lda ego.y_speed.frac
    clc
    adc ego.y_pos.frac
    sta ego.y_pos.frac
    lda ego.y_speed.int
    adc ego.y_pos.int.lo
    sta ego.y_pos.int.lo
    lda #$FF
    adc ego.y_pos.int.hi
    sta ego.y_pos.int.hi
    jsr check_collision_above
    bcs @@hit_the_ceiling
    rts

    @@hit_the_ceiling:
    lda #0
    sta ego.y_speed.int
    sta ego.y_speed.frac
    sta ego.y_pos.frac
    dec ego.state ; EGO_FALLING
    @@align_y_pos:
    inc ego.y_pos.int.lo
    jsr check_collision_above
    bcs @@align_y_pos
    dec ego.y_pos.int.lo
    rts
.endp

.proc update_ego_falling
    lda joypad0
    and #JOYPAD_BUTTON_LEFT
    bne @@move_left
    lda joypad0
    and #JOYPAD_BUTTON_RIGHT
    bne @@move_right
    beq @@apply_gravity

    @@move_left:
    dec ego.x_pos
    lda #-1 : sta ego.direction
    bmi @@apply_gravity

    @@move_right:
    lda #0 : sta ego.direction
    inc ego.x_pos

    @@apply_gravity:
    lda #GRAVITATION
    clc
    adc ego.y_speed.frac
    sta ego.y_speed.frac
    lda ego.y_speed.int
    adc #0
    sta ego.y_speed.int
    cmp #4
    bcc apply_y_speed
    ; clamp vertical speed
    lda #4 : sta ego.y_speed.int
    lda #0 : sta ego.y_speed.frac
    apply_y_speed:
    lda ego.y_speed.frac
    clc
    adc ego.y_pos.frac
    sta ego.y_pos.frac
    lda ego.y_speed.int
    adc ego.y_pos.int.lo
    sta ego.y_pos.int.lo
    lda #0
    adc ego.y_pos.int.hi
    sta ego.y_pos.int.hi
    bne @@check_collision
    rts
    @@check_collision:
    jsr check_collision_below
    bcs @@hit_the_ground
    rts

    @@hit_the_ground:
    lda #0
    sta ego.y_speed.int
    sta ego.y_speed.frac
    sta ego.y_pos.frac
    sta ego.tick
    lda #EGO_STANDING : sta ego.state
    lda #9 : sta ego.horizontal_extent
    lda joypad0
    and #(JOYPAD_BUTTON_LEFT | JOYPAD_BUTTON_RIGHT)
    beq @@align_y_pos
    inc ego.state ; EGO_RUNNING
    @@align_y_pos:
    dec ego.y_pos.int.lo
    jsr check_collision_below
    bcs @@align_y_pos
    inc ego.y_pos.int.lo
    rts
.endp

.proc maybe_spawn_tear
    lda active_tears_count
    beq @@spawn_tear
    rts
    @@spawn_tear:
    lda frame_tick
    eor saved_tears_count
    and #15
    @@30:
    cmp #9
    bcc @@10
    sbc #9
    @@10:
    cmp last_tear_pos
    bne @@20
    clc
    adc #1
    bne @@30
    @@20:
    sta last_tear_pos
    sta speech_bubble_pos
    jsr allocate_object
    ldy #0
    sty speech_bubble_tick
    ldx last_tear_pos
    ; tick
    lda #0
    sta [tp],y
    iny
    ; x_pos
    lda @@initial_x_pos,x
    sta [tp],y ; int
    iny
    lda #0
    sta [tp],y ; frac
    iny
    ; y_pos
    lda @@initial_y_pos,x
    sta [tp],y ; int
    iny
    lda #0
    sta [tp],y ; frac
    ;
    inc active_tears_count
    rts

@@initial_x_pos:
.db 56
.db 200
.db 16
.db 128
.db 240
.db 48
.db 208
.db 48
.db 208
@@initial_y_pos:
.db 48
.db 48
.db 112
.db 104
.db 112
.db 160
.db 160
.db 208
.db 208
.endp

.proc draw_speech_bubble
    lda speech_bubble_tick
    and #$40
    bne @@20
    ldcay @@erase_speech_bubble_data
    jmp @@30
    @@20:
    ldcay @@speech_bubble_data
    @@30:
    sta tp.lo
    sty tp.hi
    lda speech_bubble_pos
    asl : asl : asl : asl
    clc
    adc tp.lo
    sta tp.lo
    lda tp.hi
    adc #0
    sta tp.hi
    tay
    lda tp.lo
    ldx #16
    jmp copy_bytes_to_ppu_buffer
@@speech_bubble_data:
; 0
.db $20,$44,$03,$10,$11,$12
.db $20,$64,$03,$20,$21,$22
.db $20,$85,$01,$31
; 1
.db $20,$59,$03,$10,$11,$12
.db $20,$79,$03,$20,$21,$22
.db $20,$9A,$01,$30
; 2
.db $21,$42,$03,$10,$11,$12
.db $21,$62,$03,$20,$21,$22
.db $21,$83,$01,$30
; 3
.db $21,$30,$03,$10,$11,$12
.db $21,$50,$03,$20,$21,$22
.db $21,$71,$01,$30
; 4
.db $21,$5B,$03,$10,$11,$12
.db $21,$7B,$03,$20,$21,$22
.db $21,$9C,$01,$31
; 5
.db $22,$06,$03,$10,$11,$12
.db $22,$26,$03,$20,$21,$22
.db $22,$47,$01,$30
; 6
.db $22,$17,$03,$10,$11,$12
.db $22,$37,$03,$20,$21,$22
.db $22,$58,$01,$31
; 7
.db $22,$C3,$03,$10,$11,$12
.db $22,$E3,$03,$20,$21,$22
.db $23,$04,$01,$31
; 8
.db $22,$DA,$03,$10,$11,$12
.db $22,$FA,$03,$20,$21,$22
.db $23,$1B,$01,$30

@@erase_speech_bubble_data:
; 0
.db $20,$44,$03,$00,$00,$00
.db $20,$64,$03,$00,$00,$00
.db $20,$85,$01,$00
; 1
.db $20,$59,$03,$00,$00,$00
.db $20,$79,$03,$00,$00,$00
.db $20,$9A,$01,$00
; 2
.db $21,$42,$03,$00,$00,$00
.db $21,$62,$03,$00,$00,$00
.db $21,$83,$01,$00
; 3
.db $21,$30,$03,$00,$00,$00
.db $21,$50,$03,$00,$00,$00
.db $21,$71,$01,$00
; 4
.db $21,$5B,$03,$00,$00,$00
.db $21,$7B,$03,$00,$00,$00
.db $21,$9C,$01,$00
; 5
.db $22,$06,$03,$00,$00,$00
.db $22,$26,$03,$00,$00,$00
.db $22,$47,$01,$00
; 6
.db $22,$17,$03,$00,$00,$00
.db $22,$37,$03,$00,$00,$00
.db $22,$58,$01,$00
; 7
.db $22,$C3,$03,$00,$00,$00
.db $22,$E3,$03,$00,$00,$00
.db $23,$04,$01,$00
; 8
.db $22,$DA,$03,$00,$00,$00
.db $22,$FA,$03,$00,$00,$00
.db $23,$1B,$01,$00
.endp

.proc update_speech_bubble
    lda speech_bubble_pos
    bpl @@30
    rts
    @@30:
    lda speech_bubble_tick
    inc speech_bubble_tick
    and #$3F
    beq @@10
    rts
    @@10:
    jmp draw_speech_bubble
.endp

.proc level_main
    inc frame_tick
    jsr reset_sprites
    jsr maybe_spawn_tear
    jsr update_speech_bubble
    jsr update_ego
    jsr update_objects
    jsr update_time_remaining
    jsr hurry_up

    ; won the level?
    lda saved_tears_count
    cmp #TEARS_PER_LEVEL
    bcc @@not_won
    ; won the level!
    ldcay @@won_data : jsr copy_string_to_ppu_buffer
    lda #3 : jsr play_cue
    lda #0 : sta frame_tick
    lda #50 : sta timer
    progbuf_load wait_for_level_fanfare
    jmp progbuf_push

    @@not_won:
    ; time up?
    lda time_remaining+0
    ora time_remaining+1
    bne @@not_time_up
    ; time up!
    lda #0 : sta speech_bubble_tick
    jsr update_speech_bubble ; erase bubble
    ldcay @@time_up_data : jsr copy_string_to_ppu_buffer
    lda #5 : jsr play_cue
    ldx #4 : lda #1 : jsr start_sfx
    lda #0 : sta frame_tick
    sta ego.tick
    lda #25 : sta timer
    lda #EGO_DYING : sta ego.state
    progbuf_load wait_for_death_fanfare
    jmp progbuf_push

    @@not_time_up:
    lda joypad0_posedge
    and #JOYPAD_BUTTON_START
    beq @@not_pause
    ; pause!
    jsr pause_music
    lda #0 : jsr mixer_set_master_vol
    progbuf_load paused
    jmp progbuf_push

    @@not_pause:
    progbuf_load level_main
    jmp progbuf_push

@@time_up_data:
.db $21,$6B,10
.char " TIME UP! "

@@won_data:
.db $21,$6B,10
.char " HOORAY!! "
.endp

.proc paused
    jsr reset_sprites
    lda joypad0_posedge
    and #JOYPAD_BUTTON_START
    bne @@unpause
    progbuf_load paused
    jmp progbuf_push

    @@unpause:
    jsr unpause_music
    lda #$F0 : jsr mixer_set_master_vol
    progbuf_load level_main
    jmp progbuf_push
.endp

.proc hurry_up
    lda time_remaining_tick
    beq +
    rts
  + lda time_remaining+1
    beq +
    rts
  + lda time_remaining+0
    bne +
    rts
  + cmp #21
    bcc +
    rts
  + lsr
    bcs +
    ldcay @@hurry_up_data
    ldx #13
    jmp copy_bytes_to_ppu_buffer
  + ldcay @@erase_hurry_up_data
    ldx #4
    jmp copy_bytes_to_ppu_buffer
@@hurry_up_data:
.db $21,$6B,10
.char "HURRY UP!!"
@@erase_hurry_up_data:
.db $21,$6B,$4A,$00
.endp

.proc update_time_remaining
    inc time_remaining_tick
    lda time_remaining_tick
    cmp #TIME_REMAINING_RESOLUTION
    bcs @@30
    rts
    @@30:
    lda #0 : sta time_remaining_tick
    lda time_remaining+0
    bne @@10
    lda time_remaining+1
    bne @@20
    rts
    @@20:
    dec time_remaining+1
    @@10:
    dec time_remaining+0
    jmp print_time_remaining
.endp

.proc wait_for_death_fanfare
    jsr reset_sprites
    jsr update_ego
    inc frame_tick
    lda frame_tick
    and #7
    beq @@10
    progbuf_load wait_for_death_fanfare
    jmp progbuf_push
    @@10:
    dec timer
    beq @@20
    progbuf_load wait_for_death_fanfare
    jmp progbuf_push
    @@20:
    dec life_count
    beq @@game_over
    progbuf_load level_init
    jmp progbuf_push
    @@game_over:
    progbuf_load game_over_init
    jmp progbuf_push
.endp

.proc game_over_init
    jsr screen_off
    jsr fill_nametable_0_0
    lda #4 : jsr play_cue
    ldcay @@ppu_data
    jsr write_ppu_data_at
    ldcay @@palette_data
    jsr set_palette
    jsr write_palette
    lda #60 : sta timer
    jsr screen_on
    progbuf_load game_over_main
    jmp progbuf_push

@@ppu_data:
.db $21,$EB,9
.char "GAME OVER"
.db 0
@@palette_data:
.db $0F,$08,$18,$39
.db $0F,$06,$16,$36
.db $0F,$0F,$21,$30
.db $0F,$08,$18,$28
.db $0F,$11,$21,$31
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28
.endp

.proc game_over_main
    jsr reset_sprites
    inc frame_tick
    lda frame_tick
    and #7
    beq @@10
    progbuf_load game_over_main
    jmp progbuf_push
    @@10:
    dec timer
    beq @@20
    progbuf_load game_over_main
    jmp progbuf_push
    @@20:
    progbuf_load title_init
    jmp progbuf_push
.endp

.proc wait_for_level_fanfare
    inc frame_tick
    lda frame_tick
    and #7
    beq @@10
    progbuf_load wait_for_level_fanfare
    jmp progbuf_push
    @@10:
    dec timer
    beq @@20
    progbuf_load wait_for_level_fanfare
    jmp progbuf_push
    @@20:
    progbuf_load score_card_init
    jmp progbuf_push
.endp

.proc score_card_init
    jsr screen_off
    jsr fill_nametable_0_0
    lda #5 : jsr play_cue
    ldcay @@ppu_data
    jsr write_ppu_data_at
    ldcay @@palette_data
    jsr set_palette
    jsr write_palette
    lda #60 : sta timer
    lda #0 : sta saved_tears_count
    lda #$20 : sta saved_tear_score_addr.hi
    lda #$C1 : sta saved_tear_score_addr.lo
    jsr screen_on
    progbuf_load score_card_main
    jmp progbuf_push

@@ppu_data:
.db $20,$47,17
.char "SAVING YOUR TEARS"
.db $20,$87,18
.char "FOR ANOTHER DAY..."

.db $23,$C8,$48,$F0
.db $23,$D0,$60,$FF
.db 0

@@palette_data:
.db $0F,$08,$18,$39
.db $0F,$06,$16,$36
.db $0F,$0F,$21,$30
.db $0F,$11,$21,$31
.db $0F,$11,$21,$31
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28
.endp

.proc score_card_main
    jsr reset_sprites
    dec timer
    beq @@10
    progbuf_load score_card_main
    jmp progbuf_push
    @@10:
    lda saved_tears_count
    cmp #TEARS_PER_LEVEL
    beq @@20
    jsr print_score_card_tear
    inc saved_tears_count
    ldx #4 : lda #12 : jsr start_sfx
    lda #16 : sta timer
    progbuf_load score_card_main
    jmp progbuf_push
    @@20:
    ldcay @@ppu_data_0 : jsr copy_string_to_ppu_buffer
    ldcay @@ppu_data_1 : jsr copy_string_to_ppu_buffer
    lda #3 : jsr play_cue
    lda #0 : sta frame_tick
    lda #50 : sta timer
    progbuf_load wait_for_score_card_fanfare
    jmp progbuf_push

@@ppu_data_0:
.db $23,$06,18
.char "PERFECT! NOW GO ON"
.db 0
@@ppu_data_1:
.db $23,$46,18
.char "TO THE NEXT STAGE."
.db 0
.endp

.proc wait_for_score_card_fanfare
    inc frame_tick
    lda frame_tick
    and #7
    beq @@10
    progbuf_load wait_for_score_card_fanfare
    jmp progbuf_push
    @@10:
    dec timer
    beq @@20
    progbuf_load wait_for_score_card_fanfare
    jmp progbuf_push
    @@20:
    inc stage+0
    bne @@30
    inc stage+1
    bne @@30
    inc stage+2
    @@30:
    progbuf_load level_init
    jmp progbuf_push
.endp

.proc print_score_card_tear
    ldy saved_tear_score_addr.hi
    lda saved_tear_score_addr.lo
    ldx #$82
    jsr begin_ppu_string
    lda #$40 : sta ppu_buffer,x : inx
    lda #$50 : sta ppu_buffer,x : inx
    jsr end_ppu_string

    ; advance saved tear cursor
    lda saved_tear_score_addr.lo
    clc
    adc #2
    sta saved_tear_score_addr.lo
    and #$1F
    cmp #$1F
    bne @@10
    lda saved_tear_score_addr.lo
    and #$E0
    clc
    adc #$61
    sta saved_tear_score_addr.lo
    bcc @@10
    inc saved_tear_score_addr.hi
    @@10:
    rts
.endp

.end
