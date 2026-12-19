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
.include <sound/sound.h>
.include <common/sprite.h>
.include <common/tablecall.h>

.struc object
x_pos .byte
y_pos .byte
frame .byte
next .ptr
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
star_counter .byte

objects_head .ptr
objects_free_head .ptr

.dataseg

MAX_OBJECTS .equ 64
objects_arena .object[MAX_OBJECTS]

.codeseg


.public genesis

.extrn write_ppu_data_at:proc
.extrn screen_on:proc
.extrn sound_status:byte
.proc init_ppu
    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #(PPU_CTRL0_SPRITE_SIZE_8x16 | PPU_CTRL0_BG_TABLE_0000 | PPU_CTRL0_SPRITE_TABLE_1000)
    sta ppu.ctrl0
    lda #6 ; clip off
    sta ppu.ctrl1
    jmp fill_nametable_0_0
.endp

.proc genesis
    jsr init_ppu
    jmp title_init
.endp

.proc title_init
    jsr screen_off

    lda #0
    sta sound_status
    sta ppu.scroll_x
    sta ppu.scroll_y

    ldcay @@title_data
    jsr write_ppu_data_at
    ldcay @@title_palette
    jsr set_palette
    jsr write_palette

    jsr init_objects
    jsr init_sound

    jsr screen_on
    progbuf_load title_main
    jmp progbuf_push

.charmap "song.tbl"
@@title_data:
.db $20,$67,18
.char "Q: WHAT'S THE NAME"
.db $20,$AA,12
.char "OF THE GAME?"
.db $21,$08,17
.char "A: THE GOONIES II"
.db $21,$88,17
.char "ORIGINAL SONGS BY"
.db $21,$CE,4
.char "ABBA"
.db $22,$08,16
.char "HIDENORI MAEZAWA"
.db $22,$48,15
.char "SATOE TERASHIMA"
.db $22,$C8,17
.char "REMIXED IN NORWAY"
.db $23,$08,16
.char "IN THE YEAR 2022"

.db $23,$C0,$50,$55
.db $23,$D0,$48,$AA
.db $23,$D8,$50,$FF
.db 0

@@title_palette:
.db $0F,$08,$18,$39
.db $0F,$01,$11,$36
.db $0F,$0F,$21,$3A
.db $0F,$11,$21,$34
.db $0F,$15,$25,$35
.db $0F,$16,$26,$36
.db $0F,$17,$27,$37
.db $0F,$18,$28,$38
.endp

.proc title_main
    jsr reset_sprites
    jsr update_objects
    progbuf_load title_main
    jmp progbuf_push
.endp

.proc init_sound
    ldcay spawn_star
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
    ; draw left side
    jsr next_sprite_index
    tax
    ldy #object::y_pos
    lda [current_object],y
    sec
    sbc #8
    sta sprites._y,x
    ldy #object::x_pos
    lda [current_object],y
    sec
    sbc #8
    sta sprites._x,x
    ldy #object::frame
    lda [current_object],y
    pha
    and #%00011100
    eor #%00011100
    ora #1
    sta t0
    pla
    clc
    adc #1
    sta [current_object],y
    cmp #32
    bcc +
    inc kill_me
  + lda t0
    sta sprites.tile,x
    lsr : lsr : lsr
    sta sprites.attr,x
    ; draw right side
    jsr next_sprite_index
    tax
    ldy #object::y_pos
    lda [current_object],y
    sec
    sbc #8
    sta sprites._y,x
    ldy #object::x_pos
    lda [current_object],y
    sta sprites._x,x
    lda t0
    ora #2
    sta sprites.tile,x
    lsr : lsr : lsr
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

.proc spawn_star
    jsr allocate_object
    ldy #0
    ; x_pos
    lda star_counter
    inc star_counter
    tax
    lda @@start_x,x
    sta [tp],y
    iny
    ; y_pos
    lda @@start_y,x
    sta [tp],y
    iny
    ; frame
    lda #0
    sta [tp],y
    rts
@@start_x:
.db 183, 100, 101, 53, 116, 188, 11, 140, 76, 185, 73, 195, 161, 214, 104, 12
.db 62, 37, 72, 49, 219, 17, 95, 91, 198, 79, 8, 166, 231, 117, 134, 118
.db 19, 210, 69, 142, 129, 44, 193, 118, 133, 66, 22, 228, 31, 77, 213, 221
.db 118, 83, 157, 208, 29, 20, 168, 171, 44, 101, 137, 207, 28, 11, 166, 43
.db 28, 105, 112, 119, 171, 35, 202, 59, 90, 46, 151, 201, 238, 14, 35, 95
.db 146, 92, 135, 54, 52, 12, 201, 10, 12, 118, 167, 106, 16, 22, 214, 126
.db 194, 43, 91, 75, 179, 132, 81, 229, 213, 163, 115, 193, 231, 188, 114, 220
.db 64, 123, 60, 61, 40, 149, 159, 26, 26, 95, 237, 140, 156, 183, 207, 141
.db 85, 24, 230, 24, 25, 81, 159, 229, 34, 60, 235, 153, 78, 171, 67, 110
.db 198, 60, 175, 112, 88, 67, 170, 57, 36, 57, 60, 68, 178, 206, 77, 124
.db 161, 109, 53, 101, 51, 178, 36, 236, 182, 120, 201, 137, 19, 137, 94, 123
.db 68, 89, 217, 222, 53, 104, 78, 197, 77, 194, 152, 189, 195, 178, 27, 217
.db 176, 239, 178, 120, 227, 191, 56, 222, 132, 237, 158, 116, 203, 43, 36, 9
.db 23, 223, 106, 52, 15, 193, 91, 115, 154, 207, 175, 8, 27, 23, 88, 75
.db 116, 49, 148, 215, 232, 149, 232, 187, 110, 205, 69, 168, 117, 154, 34, 141
.db 53, 10, 153, 90, 16, 227, 60, 144, 100, 126, 211, 180, 105, 191, 61, 137
@@start_y:
.db 145, 198, 175, 118, 126, 118, 84, 176, 197, 96, 192, 62, 155, 133, 95, 27
.db 90, 171, 144, 44, 214, 132, 140, 76, 107, 113, 175, 16, 92, 176, 126, 165
.db 120, 203, 35, 177, 140, 21, 163, 67, 179, 194, 91, 78, 119, 143, 82, 200
.db 202, 206, 214, 160, 21, 43, 210, 188, 74, 156, 59, 93, 121, 72, 148, 104
.db 20, 26, 195, 120, 204, 38, 100, 210, 209, 133, 145, 36, 147, 124, 48, 147
.db 118, 185, 78, 104, 30, 170, 22, 216, 58, 109, 189, 193, 72, 133, 104, 164
.db 47, 40, 169, 149, 204, 35, 124, 202, 193, 54, 186, 132, 112, 205, 57, 127
.db 139, 190, 103, 95, 87, 30, 108, 74, 176, 140, 32, 29, 119, 83, 25, 106
.db 170, 86, 215, 166, 96, 33, 86, 118, 115, 117, 105, 187, 78, 69, 124, 154
.db 99, 41, 75, 29, 153, 80, 116, 93, 123, 125, 86, 69, 101, 90, 140, 138
.db 40, 200, 216, 125, 207, 155, 66, 206, 78, 80, 198, 129, 27, 203, 119, 154
.db 149, 156, 126, 16, 40, 114, 212, 43, 204, 162, 99, 201, 45, 194, 152, 120
.db 155, 174, 215, 197, 108, 214, 121, 125, 26, 177, 196, 109, 67, 110, 117, 77
.db 101, 24, 111, 175, 178, 211, 35, 106, 30, 166, 45, 51, 160, 85, 107, 81
.db 181, 142, 62, 212, 61, 27, 70, 38, 191, 151, 206, 126, 45, 71, 93, 138
.db 152, 112, 29, 106, 53, 80, 51, 125, 188, 174, 55, 102, 201, 109, 213, 52
.endp

.end
