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
.include <common/joypad.h>
.include <common/ppu.h>
.include <common/ppubuffer.h>
.include <common/palette.h>
.include <common/ldc.h>
.include <common/ptr.h>
.include <sound/sound.h>

.struc object
x_pos .fp_8_8 ; 0
y_pos .fp_8_8 ; 2
x_speed .fp_8_8 ; 4
y_speed .fp_8_8 ; 6
frame .db
next .ptr ; 13
.ends

.dataseg zeropage

t0 .db
t1 .db
t2 .db
t3 .db
t4 .db
tp .ptr

current_object .ptr
kill_me .byte
heart_counter .byte

objects_head .ptr
objects_free_head .ptr

.dataseg

MAX_OBJECTS .equ 24
objects_arena .object[MAX_OBJECTS]

.codeseg

.extrn sound_status:byte

.public genesis

.extrn write_ppu_data_at:proc
.extrn screen_on:proc
.extrn reset_sprites:proc

.proc genesis
    jsr screen_off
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
    jsr init_palette
    jsr init_sound
    jsr init_objects
    jsr screen_on
    progbuf_load world_main
    jmp progbuf_push

.charmap "song.tbl"
@@ppu_data:
; Mario
.db $20,$E5,02
.db $10,$11
.db $21,$05,02
.db $20,$21
.db $21,$25,02
.db $30,$31
.db $23,$C9,$01,$AA
.db $23,$D1,$01,$AA

; Pauline
.db $20,$F8,02
.db $12,$13
.db $21,$18,02
.db $22,$23
.db $21,$38,02
.db $32,$33
.db $23,$CE,$01,$55
.db $23,$D6,$01,$55

.db $20,$CA,11
.char "SUPER MARIO"
.db $21,$0F,2
.char "VS"
.db $21,$4A,12
.char "LADY MADONNA"
.db $21,$C7,17
.char "ORIGINAL MUSIC BY"
.db $22,$0A,11
.char "THE BEATLES"
.db $22,$4B,10
.char "KOJI KONDO"
.db $22,$C7,17
.char "REMIXED IN NORWAY"
.db 0
.endp

.proc init_palette
    ldcay @@palette
    jsr set_palette
    jmp write_palette
@@palette:
.db $11,$08,$18,$30
.db $11,$24,$17,$20
.db $11,$12,$36,$16
.db $11,$08,$18,$28
.db $11,$06,$16,$36
.db $11,$08,$18,$28
.db $11,$08,$18,$28
.db $11,$08,$18,$28
.endp

.proc on_play_note
    cpx #0
    bne +
    jmp spawn_heart
  + rts
.endp

.proc init_sound
;    lda #$D
;    sta sound_status
    ldcay on_play_note
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jmp start_song
.endp

.proc init_objects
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

.proc update_object
    ldy #(object::y_pos + fp_8_8::int)
    lda [current_object],y
    cmp #8
    bcs +
    inc kill_me
    rts

; apply x speed
  + ldy #(object::x_speed + fp_8_8::frac)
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

; apply y speed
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
    sta [current_object],y

    ; draw left side
    jsr next_sprite_index
    tax
    ldy #(object::y_pos + fp_8_8::int)
    lda [current_object],y
    sec
    sbc #8
    sta sprites._y,x
    ldy #(object::x_pos + fp_8_8::int)
    lda [current_object],y
    sec
    sbc #8
    sta sprites._x,x
    ldy #object::frame
    lda [current_object],y
    clc
    adc #1
    sta [current_object],y
    lsr
    lsr
    lsr
    and #3
    asl
    asl
    ora #1
    sta t1
    sta sprites.tile,x
    lda #0
    sta sprites.attr,x
    ; draw right side
    jsr next_sprite_index
    tax
    ldy #(object::y_pos + fp_8_8::int)
    lda [current_object],y
    sec
    sbc #8
    sta sprites._y,x
    ldy #(object::x_pos + fp_8_8::int)
    lda [current_object],y
    sta sprites._x,x
    lda t1
    clc
    adc #2
    sta sprites.tile,x
    lda #0
    sta sprites.attr,x
    rts
.endp

.proc update_objects
; CC1C
;  - jmp -
    lda #0
    sta kill_me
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
;  - jmp -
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

.proc spawn_heart
    jsr allocate_object
    ldy #0
    ; x_pos
    lda heart_counter
    inc heart_counter
    and #15
    tax
    lda @@start_x,x
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; y_pos
    lda #232
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; x_speed
    lda #0
    sta [tp],y
    iny
    sta [tp],y
    iny
    ; y_speed
    lda #$FE
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; frame
    lda #0
    sta [tp],y
    rts
@@start_x:
.db 8
.db 168
.db 24
.db 200
.db 136
.db 40
.db 232
.db 56
.db 104
.db 216
.db 152
.db 72
.db 184
.db 88
.db 120
.db 248
.endp

.proc world_main
    jsr reset_sprites
    jsr update_objects
    progbuf_load world_main
    jmp progbuf_push
.endp

.end
