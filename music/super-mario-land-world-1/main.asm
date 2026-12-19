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
.include <common/palette.h>
.include <common/ppubuffer.h>
.include <common/ldc.h>
.include <common/sprite.h>
.include <common/ptr.h>
.include <sound/sound.h>

.struc object
x_pos .byte
y_pos .byte
frame .byte
state .byte ; bits 7..6: source color, bits 5..4: target color, bits 3..0: timer
next .ptr
.ends

.dataseg zeropage

t0 .db
t1 .db
t2 .db
t3 .db
t4 .db
t5 .db
t6 .db
tp .ptr

current_object .ptr
kill_me .byte
star_counter .byte

objects_head .ptr
objects_free_head .ptr

cursor_x .byte
cursor_y .byte
source_image .ptr
target_image .ptr
image_flipflop .byte
source_image_pixel .byte
target_image_pixel .byte
source_image_pixel_palette_index .byte
target_image_pixel_palette_index .byte
image_index .byte
timer .byte

image_attribute_table .byte[8*8]
source_image_palette .byte[4]
target_image_palette .byte[4]

.dataseg

MAX_OBJECTS .equ 42
objects_arena .object[MAX_OBJECTS]

.codeseg

.public genesis

.extrn screen_on:proc
.extrn reset_sprites:proc

.proc genesis
    jsr screen_off
    lda #0
    sta cursor_x : sta cursor_y
    sta image_index
    sta source_image.lo : sta source_image.hi
    ldy #(sizeof image_attribute_table) - 1
  - sta image_attribute_table,y
    dey
    bpl -
    jsr fill_all_nametables

    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #(PPU_CTRL0_SPRITE_SIZE_8x16 | PPU_CTRL0_BG_TABLE_0000 | PPU_CTRL0_SPRITE_TABLE_1000)
    sta ppu.ctrl0
    lda #6 ; clip off
    sta ppu.ctrl1

    lda #$0F
    sta source_image_palette+0
    sta source_image_palette+1
    sta source_image_palette+2
    sta source_image_palette+3
    jsr set_black_palette
    jsr init_objects

    lda image_table+0
    sta target_image.lo
    lda image_table+1
    sta target_image.hi
    lda #1
    sta image_flipflop
    jsr load_target_image_palette

    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song

    jsr screen_on
    progbuf_load process_pixels
    jmp progbuf_push

.charmap "song.tbl"
.char "MADE BY KENT HANSEN" : .db 0

.endp

.proc noop
  rts
.endp

.proc set_black_palette
    ldy #$3F
    lda #$00
    ldx #$60
    jsr begin_ppu_string
    lda #$0F
    sta ppu_buffer,x
    inx
    jsr end_ppu_string
    jmp flush_ppu_buffer
.endp

angrystar_image:
.db $0F,$38,$38,$18 ; palette
.incbin "angrystar.bin" ; pixel data

spiky_image:
.db $0F,$36,$25,$04 ; palette
.incbin "spiky.bin" ; pixel data

ghost1_image:
.db $0F,$30,$16,$12 ; palette
.incbin "ghost1.bin" ; pixel data

coin_image:
.db $0F,$37,$27,$17 ; palette
.incbin "coin.bin" ; pixel data

mushroom_image:
.db $0F,$39,$19,$08 ; palette
.incbin "mushroom.bin" ; pixel data

question_image:
.db $0F,$38,$27,$06 ; palette
.incbin "question.bin" ; pixel data

star_image:
.db $0F,$28,$18,$08 ; palette
.incbin "star.bin" ; pixel data

frog_image:
.db $0F,$39,$29,$19 ; palette
.incbin "frog.bin" ; pixel data

enemy_image:
.db $0F,$32,$22,$12 ; palette
.incbin "enemy.bin" ; pixel data

fire_image:
.db $0F,$37,$27,$17 ; palette
.incbin "fire.bin" ; pixel data

mario_image:
.db $0F,$38,$27,$03 ; palette
.incbin "mario.bin" ; pixel data

signright_image:
.db $0F,$38,$18,$01 ; palette
.incbin "signright.bin" ; pixel data

plant_image:
.db $0F,$30,$16,$09 ; palette
.incbin "plant.bin" ; pixel data

question2_image:
.db $0F,$38,$17,$03 ; palette
.incbin "question2.bin" ; pixel data

image_table:
.dw signright_image
.dw mario_image
.dw question2_image
.dw spiky_image
.dw plant_image
.dw ghost1_image
.dw mushroom_image
.dw angrystar_image
.dw coin_image
.dw frog_image
.dw fire_image
.dw enemy_image
.dw question_image
.dw star_image

.proc load_target_image_palette
    ldy #3
  - lda [target_image],y
    sta target_image_palette,y
    dey
    bpl -
    jmp copy_target_image_palette_to_ppu
.endp

.proc copy_target_image_palette_to_ppu
    lda image_flipflop
    asl
    asl
    pha
    ldy #$3F
    ldx #4
    jsr begin_ppu_string
    lda target_image_palette+0
    sta ppu_buffer,x
    inx
    lda target_image_palette+1
    sta ppu_buffer,x
    inx
    lda target_image_palette+2
    sta ppu_buffer,x
    inx
    lda target_image_palette+3
    sta ppu_buffer,x
    inx
    jsr end_ppu_string
    pla
    ora #$10
    ldy #$3F
    ldx #4
    jsr begin_ppu_string
    lda target_image_palette+0
    sta ppu_buffer,x
    inx
    lda target_image_palette+1
    sta ppu_buffer,x
    inx
    lda target_image_palette+2
    sta ppu_buffer,x
    inx
    lda target_image_palette+3
    sta ppu_buffer,x
    inx
    jmp end_ppu_string
.endp

; X = x, Y = y
.proc draw_target_image_pixel
    sty t0
    stx t1
    pha
    ; PPU address calculation: $2000 + y*64 + x*2
    ; %001000yyyy0xxxx0
    ; high address
    lda t0
    and #$0C
    lsr : lsr
    ora #$20
    sta t2
    tay
    ; low address
    lda t0
    and #3
    asl : asl : asl : asl : asl
    ora t1
    asl
    sta t3
    ; row 0
    ldx #2
    jsr begin_ppu_string
    pla
    sta ppu_buffer,x
    inx
    sta ppu_buffer,x
    inx
    pha
    jsr end_ppu_string
    ; row 1
    ldy t2
    lda t3
    ora #$20
    ldx #2
    jsr begin_ppu_string
    pla
    sta ppu_buffer,x
    inx
    sta ppu_buffer,x
    inx
    jsr end_ppu_string
    ; attribute data:
    ; if image_flipflop == 1, set palette to 1
    ; if image_flipflop == 0, set palette t0 0
    ; PPU address calculation: $23C0 + (y/2)*8 + x/2
    lda t0
    and #$0E
    asl
    asl
    sta t2
    lda t1
    lsr
    ora t2
    sta t2
    ora #$C0
    ldy #$23
    ldx #1
    jsr begin_ppu_string
    ldy t2
    lda image_attribute_table,y
    sta t3
    ; quadrant of tile (0-3): (y & 1)*2 + (x & 1)
    lda t0
    and #1
    asl
    sta t4
    lda t1
    and #1
    ora t4
    tay
    lda @@quadrant_not_bitmasks,y
    and t3
    sta t3
    lda image_flipflop
    beq +
    lda t3
    ora @@quadrant_palette1_bits,y
    sta t3
  + lda t3
    ldy t2
    sta image_attribute_table,y
    sta ppu_buffer,x
    inx
    jsr end_ppu_string
    rts
    @@quadrant_not_bitmasks:
    .db %11111100, %11110011, %11001111, %00111111
    @@quadrant_palette1_bits:
    .db %00000001, %00000100, %00010000, %01000000
.endp

.proc erase_cursor_tiles
    ; high PPU address
    lda cursor_y
    and #$0C
    lsr : lsr
    ora #$20
    pha
    tay
    ; low PPU address
    lda cursor_y
    and #3
    asl : asl : asl : asl : asl
    ora cursor_x
    asl
    ; row 0
    ldx #2
    jsr begin_ppu_string
    lda #0 ; blank tile
    sta ppu_buffer,x
    inx
    sta ppu_buffer,x
    inx
    jsr end_ppu_string
    ; row 1
    pla
    tay ; high address
    lda ppu_buffer-4,x ; low address
    ora #$20
    ldx #2
    jsr begin_ppu_string
    lda #0 ; blank tile
    sta ppu_buffer,x
    inx
    sta ppu_buffer,x
    inx
    jmp end_ppu_string
.endp

.proc process_pixels
    jsr reset_sprites
    @@scan_pixel:
    ldx cursor_x : ldy cursor_y
    jsr get_source_image_pixel
    sta source_image_pixel
    ldx cursor_x : ldy cursor_y
    jsr get_target_image_pixel
    sta target_image_pixel
    ; if source and target pixel palette indices are the same, nothing to.
    jsr map_target_image_pixel_to_palette_index
    sta target_image_pixel_palette_index
    lda source_image_pixel
    jsr map_source_image_pixel_to_palette_index
    cmp target_image_pixel_palette_index
    bne @@flip_pixel
    inc cursor_y
    lda cursor_y
    cmp #15
    bcc @@scan_pixel
    lda #0
    sta cursor_y
    inc cursor_x
    lda cursor_x
    cmp #16
    bcc @@scan_pixel

    ; done all pixels
    jsr update_objects
    lda #100
    sta timer
    progbuf_load delay_after_process_pixels
    jmp progbuf_push

    @@flip_pixel:
    jsr spawn_pixel_flip
    jsr erase_cursor_tiles
    jsr update_objects
    lda #2
    sta timer
    progbuf_load delay_after_flip_pixel
    jmp progbuf_push
.endp

.proc delay_after_flip_pixel
    jsr reset_sprites
    jsr update_objects
    dec timer
    beq @@timeout
    progbuf_load delay_after_flip_pixel
    jmp progbuf_push
    @@timeout:
    inc cursor_y
    lda cursor_y
    cmp #15
    bcc @@process_next_pixel
    lda #0
    sta cursor_y
    inc cursor_x
    lda cursor_x
    cmp #16
    bcc @@process_next_pixel
    ; done all pixels
    lda #100
    sta timer
    progbuf_load delay_after_process_pixels
    jmp progbuf_push

    @@process_next_pixel:
    progbuf_load process_pixels
    jmp progbuf_push
.endp

.proc delay_after_process_pixels
    jsr reset_sprites
    jsr update_objects
    dec timer
    beq @@timeout
    progbuf_load delay_after_process_pixels
    jmp progbuf_push
    @@timeout:
    progbuf_load fade_to_gray
    jmp progbuf_push
.endp

.proc fade_to_gray
    jsr reset_sprites
    ldy #3
    ldx #0
  - lda target_image_palette,y
    and #$0F
    beq +
    cmp #$0F
    beq +
    lda target_image_palette,y
    sec
    sbc #1
    sta target_image_palette,y
    inx
  + dey
    bpl -
    cpx #0
    beq @@done
    jsr copy_target_image_palette_to_ppu
    lda #11
    sta timer
    progbuf_load delay_after_fade_step
    jmp progbuf_push

    @@done:
    lda #100
    sta timer
    progbuf_load delay_after_fade_to_gray
    jmp progbuf_push
.endp

.proc delay_after_fade_step
    jsr reset_sprites
    dec timer
    beq @@timeout
    progbuf_load delay_after_fade_step
    jmp progbuf_push
    @@timeout:
    progbuf_load fade_to_gray
    jmp progbuf_push
.endp

.proc delay_after_fade_to_gray
    jsr reset_sprites
    dec timer
    beq @@timeout
    progbuf_load delay_after_fade_to_gray
    jmp progbuf_push
    @@timeout:
    ; go to next image
    lda #0
    sta cursor_x
    sta cursor_y
    lda target_image.lo
    sta source_image.lo
    lda target_image.hi
    sta source_image.hi
    ldy #3
  - lda target_image_palette,y
    sta source_image_palette,y
    dey
    bpl -
    inc image_index
    lda image_index
    cmp #14 ; image count
    bcc +
    lda #0
    sta image_index
  + asl
    tay
    lda image_table+0,y
    sta target_image.lo
    lda image_table+1,y
    sta target_image.hi
    lda image_flipflop
    eor #1
    sta image_flipflop
    jsr load_target_image_palette
    progbuf_load process_pixels
    jmp progbuf_push
.endp

; A = pixel value (0..3)
; returns A = palette index (0..3F)
.proc map_source_image_pixel_to_palette_index
    tay
    lda source_image_palette,y
    rts
.endp

; A = pixel value (0..3)
; returns A = palette index (0..3F)
.proc map_target_image_pixel_to_palette_index
    tay
    lda target_image_palette,y
    rts
.endp

; X = x, Y = y
; returns A = pixel value (0..3)
.proc get_source_image_pixel
    lda source_image.lo
    sta tp.lo
    lda source_image.hi
    sta tp.hi
    jmp get_image_pixel
.endp

; X = x, Y = y
; returns A = pixel value (0..3)
.proc get_target_image_pixel
    lda target_image.lo
    sta tp.lo
    lda target_image.hi
    sta tp.hi
    jmp get_image_pixel
.endp

; tp = pointer to image
; X = x, Y = y
; returns A = pixel value (0..3)
.proc get_image_pixel
    lda tp.lo
    ora tp.hi
    bne +
    lda #0
    rts
  + sty t0
    stx t1
    ; pixel byte offset calculation: (y & 8)*2 + (x & 8)*4 + (y & 7)
    ; %00xy0yyy
    txa
    and #8
    asl
    sta t2
    lda t0
    and #8
    ora t2
    asl
    sta t2
    lda t0
    and #7
    ora t2
    sta t2
    adc #4 ; skip palette
    tay
    ; %01234567
    ; lower bit
    lda [tp],y
    sta t3
    lda t1
    and #7
    eor #7
    beq +
  - lsr t3
    sec
    sbc #1
    bne -
  + lda t3
    and #1
    sta t3
    ; upper bit
    lda t2
    clc
    adc #4+8 ; skip palette
    tay
    lda [tp],y
    sta t2
    lda t1
    and #7
    eor #7
    beq +
  - lsr t2
    sec
    sbc #1
    bne -
  + lda t2
    and #1
    asl
    ora t3
    sta t3
    rts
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
    jsr draw_object
    ldy #object::state
    lda [current_object],y
    and #$0F ; timer
    tax
    dex
    bmi @@timeout
    txa
    sta t0
    lda [current_object],y
    and #$F0
    ora t0
    sta [current_object],y
    rts
    @@timeout:
    lda [current_object],y
    and #%00110000 ; target pixel
    pha
    ldy #object::frame
    lda [current_object],y
    tax
    inx
    pla
    beq @@10
    cpx #16
    bcc @@20
    bcs @@done
    @@10:
    cpx #8
    bcs @@done
    @@20:
    txa
    sta [current_object],y
    ldy #object::state
    lda [current_object],y
    ora #1 ; reset timer
    sta [current_object],y
    rts
    @@done:
    ldy #object::state
    lda [current_object],y
    and #%00110000
    lsr : lsr : lsr : lsr
    pha
    ldy #object::x_pos
    lda [current_object],y
    lsr : lsr : lsr : lsr
    tax
    ldy #object::y_pos
    lda [current_object],y
    lsr : lsr : lsr : lsr
    tay
    pla
    jsr draw_target_image_pixel
    inc kill_me
    rts
.endp

.proc draw_object
    ; calculate base tile
    ldy #object::frame
    lda [current_object],y
    cmp #8
    ldy #object::state
    lda [current_object],y
    bcs @@use_target_tile
    and #%11000000
    lsr
    bpl @@10
    @@use_target_tile:
    and #%00110000
    asl
    @@10:
    clc
    adc #$80
    sta t0

    ldy #object::frame
    lda [current_object],y
    cmp #8
    lda #0
    rol ; 0 = front, 1 = back
    eor #1
    eor image_flipflop
    sta t1
    lda [current_object],y
    asl
    tay
    lda @@frame_table+0,y
    sta tp.lo
    lda @@frame_table+1,y
    sta tp.hi
    ldy #0
    lda [tp],y
    bpl @@draw_wide_object

    jsr next_sprite_index
    tax
    ldy #object::y_pos
    lda [current_object],y
    sta sprites._y,x
    ldy #object::x_pos
    lda [current_object],y
    clc
    adc #4
    sta sprites._x,x
    ldy #1
    lda [tp],y
    ora t0
    sta sprites.tile,x
    dey
    lda [tp],y
    and #$40
    ora t1
    sta sprites.attr,x
    rts

    @@draw_wide_object:
    ; draw left side
    jsr next_sprite_index
    tax
    ldy #object::y_pos
    lda [current_object],y
    sta sprites._y,x
    ldy #object::x_pos
    lda [current_object],y
    sta sprites._x,x
    ldy #1
    lda [tp],y
    ora t0
    sta sprites.tile,x
    dey
    lda [tp],y
    and #$40
    ora t1
    sta sprites.attr,x
    ; draw right side
    jsr next_sprite_index
    tax
    ldy #object::y_pos
    lda [current_object],y
    sta sprites._y,x
    ldy #object::x_pos
    lda [current_object],y
    clc
    adc #8
    sta sprites._x,x
    ldy #2
    lda [tp],y
    ora t0
    sta sprites.tile,x
    ldy #0
    lda [tp],y
    and #$40
    ora t1
    sta sprites.attr,x
    rts

@@frame_table:
.dw @@frame0 ; front
.dw @@frame1 ; front
.dw @@frame2 ; front
.dw @@frame3 ; front
.dw @@frame4 ; front
.dw @@frame5 ; front
.dw @@frame6 ; front
.dw @@frame7 ; front
.dw @@frame8 ; back
.dw @@frame9 ; back
.dw @@frameA ; back
.dw @@frameB ; back
.dw @@frameC ; back
.dw @@frameD ; back
.dw @@frameE ; back
.dw @@frameF ; back
@@frame0:
.db 0
.db $03,$05
@@frame1:
.db 0
.db $07,$09
@@frame2:
.db 0
.db $0B,$0D
@@frame3:
.db $80
.db $0F
@@frame4:
.db $80
.db $11
@@frame5:
.db $80
.db $13
@@frame6:
.db $80
.db $15
@@frame7:
.db $80
.db $17
@@frame8:
.db $C0
.db $17
@@frame9:
.db $C0
.db $15
@@frameA:
.db $C0
.db $13
@@frameB:
.db $C0
.db $11
@@frameC:
.db $C0
.db $0F
@@frameD:
.db $40
.db $0D,$0B
@@frameE:
.db $40
.db $09,$07
@@frameF:
.db $40
.db $05,$03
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

.proc spawn_pixel_flip
    jsr allocate_object
    ldy #0
    ; x_pos
    lda cursor_x
    asl
    asl
    asl
    asl
    sta [tp],y
    iny
    ; y_pos
    lda cursor_y
    asl
    asl
    asl
    asl
    sta [tp],y
    iny
    ; frame
    ; if source color is black (0), start on frame 8
    lda source_image_pixel
    beq +
    lda #0
    beq ++
  + lda #8
 ++ sta [tp],y
    iny
    ; state
    lda source_image_pixel
    clc
    ror : ror : ror
    sta t0
    lda target_image_pixel
    asl : asl : asl : asl
    ora t0
    ora #1 ; set timer
    sta [tp],y
    rts
.endp

.end
