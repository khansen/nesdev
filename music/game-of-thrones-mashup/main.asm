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
.include <common/sprite.h>
.include <common/fixedpoint.h>
.include <common/tablecall.h>
.include <common/joypad.h>
.include <common/ppu.h>
.include <common/ppubuffer.h>
.include <common/palette.h>
.include <common/ldc.h>
.include <common/ptr.h>
.include <sound/sound.h>

.struc object
kind .byte
x_pos .fp_8_8
y_pos .fp_8_8
x_speed .fp_8_8
y_speed .fp_8_8
y_accel .fp_8_8
next .ptr
.ends

.dataseg zeropage

pipe .byte
treat .byte
treat_count .byte
treat_debounce .byte

t0 .byte
t1 .byte

tp .ptr
current_object .ptr

belt_speed .fp_8_8
floor_speed .byte
floor_tick .byte
floor_phase .byte

minion_speed .byte
left_minion_tick .byte
left_minion_phase .byte

right_minion_tick .byte
right_minion_phase .byte

dragon_type .byte
dragon_speed .byte
dragon_tick .byte
dragon_phase .byte

kill_me .byte

timer_tick .byte
timer_speed .byte
timer_step .byte
timer_steps .byte
timer_data_ptr .ptr

.dataseg

MAX_OBJECTS .equ 16
objects_arena .object[MAX_OBJECTS]
objects_head .ptr
objects_free_head .ptr

.codeseg

.extrn sound_status:byte

.public genesis

.extrn write_ppu_data_at:proc
.extrn screen_on:proc
.extrn reset_sprites:proc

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

.proc genesis
    jsr screen_off
    jsr reset_screen
    lda #0
    jsr fill_all_nametables
    ldcay @@ppu_data
    jsr write_ppu_data_at
    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #(PPU_CTRL0_SPRITE_SIZE_8x16 | PPU_CTRL0_BG_TABLE_0000 | PPU_CTRL0_SPRITE_TABLE_1000)
    sta ppu.ctrl0
    lda #6 ; clip off
    sta ppu.ctrl1
    ldcay @@palette
    jsr set_palette
    jsr write_palette

    lda #$D
;    sta sound_status
    ldcay play_note_callback
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song

    lda #0
    sta dragon_type
    sta dragon_tick
    sta dragon_phase
    sta floor_tick
    sta floor_phase
    sta left_minion_tick
    sta left_minion_phase
    sta right_minion_tick
    sta right_minion_phase
    sta kill_me
    sta treat_count
    sta treat_debounce

    lda #8 : sta dragon_speed
    lda #8 : sta floor_speed
    lda #12 : sta minion_speed
    lda #0 : sta belt_speed.frac
    lda #-1 : sta belt_speed.int

    lda #0 : sta timer_tick : sta timer_step
    lda #1 : sta timer_speed : sta timer_steps
    jsr reset_timer_data

    jsr initialize_objects

    jsr screen_on
    progbuf_load world_main
    jmp progbuf_push

.charmap "song.tbl"
@@ppu_data:
; top left pipe
.db $21,$01,2,$61,$62
.db $21,$21,3,$71,$72,$73
.db $21,$41,3,$81,$82,$83
.db $21,$61,3,$91,$92,$93
.db $21,$80,3,$A0,$A1,$A2
.db $21,$A0,3,$B0,$B1,$B2
; bottom left pipe
.db $22,$01,2,$61,$62
.db $22,$21,3,$71,$72,$73
.db $22,$41,3,$81,$82,$83
.db $22,$61,3,$91,$92,$93
.db $22,$81,3,$91,$92,$93
.db $22,$A1,3,$91,$92,$93
.db $22,$C0,3,$A0,$A1,$A2
.db $22,$E0,3,$B0,$B1,$B2
; top right pipe
.db $21,$1D,2,$65,$66
.db $21,$3C,3,$74,$75,$76
.db $21,$5C,3,$84,$85,$86
.db $21,$7D,3,$95,$96,$97
.db $21,$9D,3,$A5,$A6,$A7
.db $21,$BD,3,$B5,$B6,$B7
; bottom right pipe
.db $22,$1D,2,$65,$66
.db $22,$3C,3,$74,$75,$76
.db $22,$5C,3,$84,$85,$86
.db $22,$7D,3,$95,$96,$97
.db $22,$9D,3,$95,$96,$97
.db $22,$BD,3,$95,$96,$97
.db $22,$DD,3,$A5,$A6,$A7
.db $22,$FD,3,$B5,$B6,$B7

.db $20,$88,15
.char "GAME OF THRONES"
.db $20,$CD,6
.char "VERSUS"
.db $21,$0A,11
.char "DEVIL WORLD"
.db $21,$4D,6
.char "VERSUS"
.db $21,$89,13
.char "BUBBLE BOBBLE"
.db $22,$08,16
.char "WHAT DO THEY ALL"
.db $22,$48,15
.char "HAVE IN COMMON?"
.db $22,$C9,14
.char "OH, I KNOW...."
.db $23,$0C,8
.char "DRAGONS!"
; moving floor
.db $23,$45,22
.db $C0,$C1,$C2,$C3,$C4,$C5,$C6,$C7,$C8
.db $C0,$C1,$C2,$C3,$C4,$C5,$C6,$C7,$C8
.db $C0,$C1,$C2,$C3

.db $23,$F1,$46,$F0
.db 0

@@palette:
.db $0F,$0A,$1A,$3A
.db $0F,$39,$39,$39
.db $0F,$39,$39,$39
.db $0F,$1C,$2C,$20
.db $0F,$30,$03,$24
.db $0F,$30,$29,$26
.db $0F,$22,$26,$20
.db $0F,$2A,$16,$28

.endp

.proc play_note_callback
    lda treat_debounce
    beq +
    rts
  + lda #42
    sta treat_debounce
    inc pipe
    lda pipe
    and #3
    tax
    tya ; period index
    clc
    adc treat
    inc treat
  - cmp #20
    bcc +
    sbc #20
    jmp -
  + jmp spawn_treat
.endp

; A = kind
; X = origin
.proc spawn_treat
    pha
    jsr allocate_object
    ldy #0
    ; kind
    pla
    sta [tp],y
    iny
    ; x_pos
    lda @@initial_x_pos,x
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; y_pos
    lda @@initial_y_pos,x
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; x_speed
    lda @@initial_x_speed_int,x
    sta [tp],y
    iny
    lda @@initial_x_speed_frac,x
    sta [tp],y
    iny
    ; y_speed
    lda @@initial_y_speed_int,x
    sta [tp],y
    iny
    lda @@initial_y_speed_frac,x
    sta [tp],y
    iny
    ; y_accel
    lda #0
    sta [tp],y
    iny
    lda #$20
    sta [tp],y
    ;
    inc treat_count
    rts

@@initial_x_pos:
.db 220
.db 24
.db 220
.db 20
@@initial_y_pos:
.db 60
.db 60
.db 124
.db 124
@@initial_x_speed_int:
.db -1
.db 2
.db -1
.db 3
@@initial_x_speed_frac:
.db $80
.db $40
.db $80
.db $00
@@initial_y_speed_int:
.db -3
.db -3
.db -3
.db -3
@@initial_y_speed_frac:
.db $80
.db $80
.db $80
.db $80
.endp

.proc update_floor
    inc floor_tick
    lda floor_tick
    cmp floor_speed
    beq +
    rts
  + lda #0
    sta floor_tick
    ldy #$3F
    lda #$0D
    ldx #3
    jsr begin_ppu_string
    inc floor_phase
    lda floor_phase
    cmp #3
    bne +
    lda #0
    sta floor_phase
  + tay
    lda @@floor_data+0,y
    jsr put_ppu_string_byte
    lda @@floor_data+1,y
    jsr put_ppu_string_byte
    lda @@floor_data+2,y
    jsr put_ppu_string_byte
    jmp end_ppu_string
@@floor_data:
.db $1C,$2C,$20,$1C,$2C
.endp

MINION_Y .equ 208

.proc update_left_minion
    inc left_minion_tick
    lda left_minion_tick
    cmp minion_speed
    bne +
    lda #0
    sta left_minion_tick
    inc left_minion_phase
    lda left_minion_phase
    cmp #2
    bne +
    lda #0
    sta left_minion_phase
  + lda left_minion_phase
    beq @@draw_frame_0
    ; draw frame 1
    jsr next_sprite_index
    tay
    lda #$07 : sta sprites.tile,y
    lda #SPRITE_ATTR_H_FLIP   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #32  : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$09 : sta sprites.tile,y
    lda #SPRITE_ATTR_H_FLIP   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #24  : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$0B : sta sprites.tile,y
    lda #SPRITE_ATTR_H_FLIP   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #16  : sta sprites._x,y
    rts
    @@draw_frame_0:
    jsr next_sprite_index
    tay
    lda #$01 : sta sprites.tile,y
    lda #SPRITE_ATTR_H_FLIP   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #32  : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$03 : sta sprites.tile,y
    lda #SPRITE_ATTR_H_FLIP   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #24  : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$05 : sta sprites.tile,y
    lda #SPRITE_ATTR_H_FLIP   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #16  : sta sprites._x,y
    rts
.endp

.proc update_right_minion
    inc right_minion_tick
    lda right_minion_tick
    cmp minion_speed
    bne +
    lda #0
    sta right_minion_tick
    inc right_minion_phase
    lda right_minion_phase
    cmp #2
    bne +
    lda #0
    sta right_minion_phase
  + lda right_minion_phase
    beq @@draw_frame_0
    ; draw frame 1
    jsr next_sprite_index
    tay
    lda #$07 : sta sprites.tile,y
    lda #0   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #216 : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$09 : sta sprites.tile,y
    lda #0   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #224 : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$0B : sta sprites.tile,y
    lda #0   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #232 : sta sprites._x,y
    rts
    @@draw_frame_0:
    jsr next_sprite_index
    tay
    lda #$01 : sta sprites.tile,y
    lda #0   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #216 : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$03 : sta sprites.tile,y
    lda #0   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #224 : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$05 : sta sprites.tile,y
    lda #0   : sta sprites.attr,y
    lda #MINION_Y : sta sprites._y,y
    lda #232 : sta sprites._x,y
    rts
.endp

DRAGON_X .equ 64
DRAGON_Y .equ 191

.proc update_devil_dragon
    inc dragon_tick
    lda dragon_tick
    cmp dragon_speed
    bne +
    lda #0
    sta dragon_tick
    inc dragon_phase
    lda dragon_phase
    cmp #3
    bne +
    lda #0
    sta dragon_phase
  + lda dragon_phase
    beq @@draw_frame_0
    cmp #2
    bne @@draw_frame_1
    ; draw frame 2
    jsr next_sprite_index
    tay
    lda #$17 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$15 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1)  : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X+8 : sta sprites._x,y
    rts
    @@draw_frame_1:
    jsr next_sprite_index
    tay
    lda #$13 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$11 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1)  : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X+8 : sta sprites._x,y
    rts
    @@draw_frame_0:
    jsr next_sprite_index
    tay
    lda #$0F : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$0D : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X+8 : sta sprites._x,y
    rts
.endp

.proc update_bubble_dragon
    inc dragon_tick
    lda dragon_tick
    cmp dragon_speed
    bne +
    lda #0
    sta dragon_tick
    inc dragon_phase
    lda dragon_phase
    cmp #3
    bne +
    lda #0
    sta dragon_phase
  + lda dragon_phase
    beq @@draw_frame_0
    cmp #2
    bne @@draw_frame_1
    ; draw frame 2
    jsr next_sprite_index
    tay
    lda #$CB : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$C9 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1)  : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X+8 : sta sprites._x,y
    rts
    @@draw_frame_1:
    jsr next_sprite_index
    tay
    lda #$C7 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$C5 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1)  : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X+8 : sta sprites._x,y
    rts
    @@draw_frame_0:
    jsr next_sprite_index
    tay
    lda #$C3 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X : sta sprites._x,y
    jsr next_sprite_index
    tay
    lda #$C1 : sta sprites.tile,y
    lda #(SPRITE_ATTR_H_FLIP | 1) : sta sprites.attr,y
    lda #DRAGON_Y : sta sprites._y,y
    lda #DRAGON_X+8 : sta sprites._x,y
    rts
.endp

.proc update_dragon
    lda dragon_type
    bne +
    jmp update_devil_dragon
  + jmp update_bubble_dragon
.endp

; BE9B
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

.proc update_object
    jsr move_object
    jsr draw_object
    jsr check_if_object_eaten
    jmp check_if_bubble_evaporated
.endp

.proc check_if_bubble_evaporated
    ldy #object::kind
    lda [current_object],y
    cmp #20 ; is it a bubble?
    bcs @@is_bubble
    rts
    @@is_bubble:
    ldy #(object::y_pos + fp_8_8::int)
    lda [current_object],y
    cmp #174
    bcc @@evaporate
    cmp #184
    bcc @@set_small_burst
    rts
    @@set_small_burst:
    ldy #0
    lda #21
    sta [current_object],y
    rts
    @@evaporate:
    inc kill_me
    rts
.endp

.proc check_if_object_eaten
    ldy #(object::x_speed + fp_8_8::int)
    lda [current_object],y
    bpl +
    ldy #(object::x_pos + fp_8_8::int)
    lda [current_object],y
    cmp #DRAGON_X + 10
    bcs +
    ; BF06
    dec treat_count
    inc kill_me
    jsr spawn_bubble
  + rts
.endp

.proc spawn_bubble
    jsr allocate_object
    ldy #0
    lda #20
    sta [tp],y ; kind
    iny
    ; x_pos
    lda [current_object],y
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; y_pos
    lda [current_object],y
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; x_speed
    lda 0
    sta [tp],y
    iny
    sta [tp],y
    iny
    ; y_speed
    lda #-2
    sta [tp],y
    iny
    lda #$80
    sta [tp],y
    iny
    ; y_accel
    lda #0
    sta [tp],y
    iny
    sta [tp],y
    rts
.endp

.proc move_object
; apply X speed
    ldy #(object::x_speed + fp_8_8::frac)
    lda [current_object],y
    clc
    ldy #(object::x_pos + fp_8_8::frac)
    adc [current_object],y
    sta [current_object],y
    ldy #(object::x_speed + fp_8_8::int)
    lda [current_object],y
    ldy #(object::x_pos + fp_8_8::int)
    adc [current_object],y
    sta [current_object],y
; apply Y acceleration
    ldy #(object::y_accel + fp_8_8::frac)
    lda [current_object],y
    clc
    ldy #(object::y_speed + fp_8_8::frac)
    adc [current_object],y
    sta [current_object],y
    ldy #(object::y_accel + fp_8_8::int)
    lda [current_object],y
    ldy #(object::y_speed + fp_8_8::int)
    adc [current_object],y
    sta [current_object],y
; apply Y speed
    ldy #(object::y_speed + fp_8_8::frac)
    lda [current_object],y
    clc
    ldy #(object::y_pos + fp_8_8::frac)
    adc [current_object],y
    sta [current_object],y
    ldy #(object::y_speed + fp_8_8::int)
    lda [current_object],y
    ldy #(object::y_pos + fp_8_8::int)
    adc [current_object],y
    cmp #DRAGON_Y
    bcc +
    ; hit the floor. Set y speed to zero, and x speed to speed to conveyor belt
    lda belt_speed.frac
    ldy #(object::x_speed + fp_8_8::frac)
    sta [current_object],y
    ldy #(object::x_speed + fp_8_8::int)
    lda belt_speed.int
    sta [current_object],y
    lda #0
    ldy #(object::y_speed + fp_8_8::frac)
    sta [current_object],y
    ldy #(object::y_speed + fp_8_8::int)
    sta [current_object],y
    ldy #(object::y_pos + fp_8_8::int)
    lda #DRAGON_Y
  + sta [current_object],y
    rts
.endp

.proc draw_object
    ldy #0
    lda [current_object],y ; kind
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
    lda @@treat_left_tile,x
    sta sprites.tile,y
    lda @@treat_left_attr,x
    sta sprites.attr,y
    lda t1
    sta sprites._y,y
    lda t0
    sta sprites._x,y
    jsr next_sprite_index
    tay
    lda @@treat_right_tile,x
    sta sprites.tile,y
    lda @@treat_right_attr,x
    sta sprites.attr,y
    lda t1
    sta sprites._y,y
    lda t0
    clc
    adc #8
    sta sprites._x,y
    rts
@@treat_left_tile:
.db $83 ; 0 candy
.db $7B ; 1 sylteagurk
.db $77 ; 2 cake
.db $73 ; 3 mushroom
.db $71 ; 4 ice cream
.db $6F ; 5 drink
.db $63 ; 6 popsicle
.db $61 ; 7 pretzel
.db $5F ; 8 burger
.db $5D ; 9 kålrot?
.db $5B ; 10 gulrot
.db $59 ; 11 grapes
.db $57 ; 12 apple?
.db $55 ; 13 yoghurt?
.db $53 ; 14 cherries
.db $51 ; 15 fries
.db $4F ; 16 watermelon
.db $4D ; 17
.db $4B ; 18
.db $49 ; 19 peppers
.db $1F ; 20 big burst
.db $1D ; 21 small burst
@@treat_right_tile:
.db $83
.db $7D
.db $79
.db $73
.db $71
.db $6F
.db $63
.db $61
.db $5F
.db $5D
.db $5B
.db $59
.db $57
.db $55
.db $53
.db $51
.db $4F
.db $4D
.db $4B
.db $49
.db $1F ; big burst
.db $1D ; small burst
@@treat_left_attr:
.db 2
.db 3
.db 2
.db 2
.db 2
.db 2
.db 2
.db 2
.db 3
.db 3
.db 3
.db 3
.db 3
.db 2
.db 3
.db 2
.db 3
.db 3
.db 3
.db 3
.db 2
.db 2
.db 2
.db 2
@@treat_right_attr:
.db SPRITE_ATTR_H_FLIP | 2
.db 3
.db 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 3
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.db SPRITE_ATTR_H_FLIP | 2
.endp

.proc update_treat_debounce
    lda treat_debounce
    beq +
    dec treat_debounce
  + rts
.endp

.proc update_timer
    inc timer_tick
    lda timer_tick
    cmp timer_speed
    beq +
    rts
  + lda #0
    sta timer_tick
    inc timer_step
    lda timer_step
    cmp timer_steps
    beq +
    rts
  + lda #0
    sta timer_step
    @@10:
    jsr fetch_timer_data_byte
    cmp #$FF
    beq +
    jsr call_timer_command
    jmp @@10
  + rts
.endp

.proc call_timer_command
    jsr table_call
TC_SLOT set_timer_speed ; 0
TC_SLOT set_timer_steps ; 1
TC_SLOT set_floor_speed ; 2
TC_SLOT set_dragon_speed ; 3
TC_SLOT set_minion_speed ; 4
TC_SLOT set_dragon_type ; 5
TC_SLOT set_belt_speed ; 6
TC_SLOT reset_timer_data ; 7
.endp

.proc fetch_timer_data_byte
    ldy #0
    lda [timer_data_ptr],y
    inc timer_data_ptr.lo
    bne +
    inc timer_data_ptr.hi
  + rts
.endp

; slow down: 2:24

.proc set_belt_speed
    jsr fetch_timer_data_byte
    sta belt_speed.int
    jsr fetch_timer_data_byte
    sta belt_speed.frac
    rts
.endp

.proc set_dragon_type
    jsr fetch_timer_data_byte
    sta dragon_type
    lda #0
    sta dragon_tick
    rts
.endp

.proc set_timer_speed
    jsr fetch_timer_data_byte
    sta timer_speed
    lda #0
    sta timer_tick
    rts
.endp

.proc set_timer_steps
    jsr fetch_timer_data_byte
    sta timer_steps
    lda #0
    sta timer_step
    rts
.endp

.proc reset_timer_data
    ldcay @@timer_data
    sta timer_data_ptr.lo
    sty timer_data_ptr.hi
    rts
@@timer_data:
.db 0,40
.db 1,2
.db 2,200
.db 3,200
.db 4,200
.db 6,0,0
.db 5,0
.db $FF
.db 1,130
.db 2,8
.db 3,8
.db 4,12
.db 6,-1,$00
.db $FF
.db 1,2
.db 2,10
.db 3,10
.db 4,14
.db 6,-1,$10
.db $FF
.db 2,12
.db 3,12
.db 4,16
.db 6,-1,$20
.db $FF
.db 2,14
.db 3,14
.db 4,18
.db 6,-1,$30
.db $FF
.db 2,16
.db 3,16
.db 4,20
.db 6,-1,$40
.db $FF
.db 2,18
.db 3,18
.db 4,22
.db 6,-1,$50
.db $FF
.db 2,20
.db 3,20
.db 4,24
.db 6,-1,$60
.db $FF
.db 2,22
.db 3,22
.db 4,26
.db 6,-1,$70
.db $FF
.db 2,24
.db 3,24
.db 4,28
.db 6,-1,$80
.db $FF
.db 2,26
.db 3,26
.db 4,30
.db 6,-1,$70
.db $FF
.db 0,8
.db 1,1
.db 5,1
.db $FF
.db 5,0
.db $FF
.db 5,1
.db $FF
.db 5,0
.db $FF
.db 5,1
.db $FF
.db 5,0
.db $FF
.db 5,1
.db 0,40
.db 1,66
.db 2,8
.db 3,8
.db 4,12
.db 6,-1,$00
.db $FF
.db 5,0
.db 1,11
.db 2,14
.db 3,14
.db 4,18
.db 6,-1,$80
.db $FF
.db 5,1
.db 1,10
.db 2,8
.db 3,8
.db 4,12
.db 6,-1,$00
db $FF
.db 5,0
.db 1,8
.db 2,7
.db 3,7
.db 4,10
.db 6,-2,$80
.db $FF
.db 5,1
.db 1,6
.db 2,6
.db 3,6
.db 4,8
.db 6,-2,$00
.db $FF
.db 5,0
.db 1,5
.db 2,4
.db 3,4
.db 4,6
.db 6,-3,$80
.db $FF
.db 5,1
.db 1,3
.db 2,2
.db 3,2
.db 4,3
.db 6,-3,$00
.db $FF
.db 5,0
.db 1,9
.db 2,8
.db 3,8
.db 4,12
.db 6,-1,$00
.db $FF
.db 5,0
.db 1,80
.db 2,8
.db 3,8
.db 4,12
.db 6,-1,$00
.db $FF
.db 1,2
.db 2,10
.db 3,10
.db 4,14
.db 6,-1,$10
.db $FF
.db 2,12
.db 3,12
.db 4,16
.db 6,-1,$20
.db $FF
.db 2,14
.db 3,14
.db 4,18
.db 6,-1,$30
.db $FF
.db 2,16
.db 3,16
.db 4,20
.db 6,-1,$40
.db $FF
.db 2,18
.db 3,18
.db 4,22
.db 6,-1,$50
.db $FF
.db 2,20
.db 3,20
.db 4,24
.db 6,-1,$60
.db $FF
.db 2,22
.db 3,22
.db 4,26
.db 6,-1,$70
.db $FF
.db 2,24
.db 3,24
.db 4,28
.db 6,-1,$80
.db $FF
.db 2,26
.db 3,26
.db 4,30
.db 6,-1,$70
.db $FF
.db 0,40
.db 1,10
.db 2,200
.db 3,200
.db 4,200
.db 6,0,0
.db $FF
.db 7
.db $FF
.endp

.proc set_floor_speed
    jsr fetch_timer_data_byte
    sta floor_speed
    lda #0
    sta floor_tick
    rts
.endp

.proc set_minion_speed
    jsr fetch_timer_data_byte
    sta minion_speed
    lda #0
    sta left_minion_tick
    sta right_minion_tick
    rts
.endp

.proc set_dragon_speed
    jsr fetch_timer_data_byte
    sta dragon_speed
    lda #0
    sta dragon_tick
    rts
.endp

.proc world_main
    jsr reset_sprites
    jsr update_timer
    jsr update_floor
    jsr update_left_minion
    jsr update_right_minion
    jsr update_dragon
    jsr update_objects
    jsr update_treat_debounce
    progbuf_load world_main
    jmp progbuf_push
.endp

.end
