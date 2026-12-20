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

; TODO:
; adjust volume?
; stars have intensity based on age
; stars are emitted on note callback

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
x_pos .fp_8_8 ; 0
y_pos .fp_8_8 ; 2
x_speed .fp_8_8 ; 4
y_speed .fp_8_8 ; 6
x_accel .fp_8_8 ; 8
y_accel .fp_8_8 ; 10
age .db ; 12
next .ptr ; 13
.ends

.dataseg zeropage

spotlight_phase .db
spotlight_tick .db

spotlight_pos_x .fp_8_8
spotlight_pos_y .fp_8_8
spotlight_speed_x .fp_8_8
spotlight_speed_y .fp_8_8
spotlight_accel_x .fp_8_8
spotlight_accel_y .fp_8_8

t0 .db
t1 .db
t2 .db
t3 .db
t4 .db
tp .ptr

current_object .ptr
kill_me .byte

timer_tick .byte
timer_speed .byte
timer_step .byte
timer_steps .byte
timer_data_ptr .ptr

target_palette .byte[32]
palette_tick .byte
palette_speed .byte

text_ptr .ptr
text_column .ptr
text_tick .byte
text_speed .byte
text_suspend_counter .byte
text_state .byte ; 0 = plotting, 1 = suspending, 2 = erasing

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

.proc spawn_star
; BFFD
;  - jmp -
    jsr allocate_object
    ldy #0
    ; x_pos - 43A
    lda spotlight_pos_x.int,x
    sta [tp],y
    iny
    lda #0
    sta [tp],y
    iny
    ; y_pos - 43C
    lda spotlight_pos_y.int,x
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
    lda #0
    sta [tp],y
    iny
    sta [tp],y
    iny
    ; x_accel
    lda #0
    sta [tp],y
    iny
    sta [tp],y
    iny
    ; y_accel
    lda #0
    sta [tp],y
    iny
    sta [tp],y
    iny
    ; age
    lda #0
    sta [tp],y
    rts
.endp

.proc draw_background
    lda #$20
    sta tp.hi
    lda #$00
    sta tp.lo
    lda #15
    sta t0
 -- ldy tp.hi
    lda tp.lo
    ldx #$20
    jsr begin_ppu_string
    ldy #16
  - lda #$CC
    sta ppu_buffer,x
    inx
    lda #$CE
    sta ppu_buffer,x
    inx
    dey
    bne -
    jsr end_ppu_string
    jsr flush_ppu_buffer
    lda #$40
    clc
    adc tp.lo
    sta tp.lo
    lda tp.hi
    adc #0
    sta tp.hi
    dec t0
    bne --

    lda #$20
    sta tp.hi
    lda #$20
    sta tp.lo
    lda #15
    sta t0
 -- ldy tp.hi
    lda tp.lo
    ldx #$20
    jsr begin_ppu_string
    ldy #16
  - lda #$CD
    sta ppu_buffer,x
    inx
    lda #$CF
    sta ppu_buffer,x
    inx
    dey
    bne -
    jsr end_ppu_string
    jsr flush_ppu_buffer
    lda #$40
    clc
    adc tp.lo
    sta tp.lo
    lda tp.hi
    adc #0
    sta tp.hi
    dec t0
    bne --
    rts
.endp

.proc genesis
    jsr screen_off
    jsr reset_screen
    lda #0
    jsr fill_all_nametables
    jsr draw_background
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
    jsr init_text
    jsr init_spotlight
    jsr init_timer
    jsr init_objects

    jsr screen_on
    progbuf_load world_main
    jmp progbuf_push

@@ppu_data:
.db $21,$C4,$18,$01,$02,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$03,$04,$05
.db $21,$E4,$18,$11,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$15
.db $22,$04,$18,$21,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$25
.db $22,$24,$18,$31,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$00,$35
.db $22,$44,$18,$41,$42,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$43,$44,$45

.db 0
.endp

.proc init_timer
    lda #0 : sta timer_tick : sta timer_step
    lda #1 : sta timer_speed : sta timer_steps
    jmp reset_timer_data
.endp

.proc init_palette
    lda #0
    sta palette_tick
    lda #16
    sta palette_speed

    ldy #31
    lda #$0F
  - sta palette,y
    sta target_palette,y
    dey
    bpl -
    jmp write_palette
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

.proc update_text
    inc text_tick
    lda text_tick
    cmp text_speed
    beq +
    rts
  + lda #0
    sta text_tick
    lda text_state
    beq @@plot
    cmp #1
    beq @@suspend
    ; erase
    lda text_column
    cmp #20
    bne @@erase
    ; done erasing
    lda #0
    sta text_state
    sta text_column
    rts
    @@erase:
    ldy #$22
    lda #$06
    clc
    adc text_column
    inc text_column
    ldx #1
    jsr begin_ppu_string
    lda #0
    sta ppu_buffer,x
    inx
    jmp end_ppu_string
    rts
    @@plot:
    jsr fetch_text_data_byte
    cmp #13
    beq @@carriage_return
    ; draw character
    pha
    ldy #$22
    lda #$06
    clc
    adc text_column
    inc text_column
    ldx #1
    jsr begin_ppu_string
    pla
    sta ppu_buffer,x
    inx
    jmp end_ppu_string
    @@carriage_return:
    lda #0
    sta text_column
    sta text_suspend_counter
    lda #1
    sta text_state
    rts
    @@suspend:
    inc text_suspend_counter
    lda text_suspend_counter
    cmp #18
    bne +
    lda #2
    sta text_state
  + rts
.endp

.proc init_text
    lda #0
    sta text_state
    sta text_tick
    sta text_column
    lda #3
    sta text_speed
    ldcay @@text_data
    sta text_ptr.lo
    sty text_ptr.hi
    rts
.charmap "song.tbl"
@@text_data:
.db 13
.db 13
.char "HELLO, AND WELCOME" : .db 13
.char "TO THIS RENDITION OF" : .db 13
.char "`ONWARD RIDE`." : .db 13
.char "THE ORIGINAL SONG" : .db 13
.char "WAS MADE BY" : .db 13
.char "JUGI / COMPLEX, AKA" : .db 13
.char "JUKKA KAARTINEN." : .db 13
.char "IT WAS FEATURED IN" : .db 13
.char "THE DEMO `DOPE`," : .db 13
.char "WHICH WAS RELEASED" : .db 13
.char "AT THE DEMO PARTY" : .db 13
.char "`THE GATHERING`" : .db 13
.char "IN NORWAY, 1995." : .db 13
.char "IT'S THE SONG THAT" : .db 13
.char "JUST KEEPS ON GIVING" : .db 13
.char "AND GIVING," : .db 13
.char "FOREVER!" : .db 13
.char "I CAN LISTEN TO THE" : .db 13
.char "ORIGINAL ON REPEAT" : .db 13
.char "FOR HOURS ON END." : .db 13
.char "THERE'S THAT" : .db 13
.char "IRRESISTIBLE HOOK," : .db 13
.char "AND THE MELODY" : .db 13
.char "MANAGES TO EVOKE" : .db 13
.char "FEELINGS OF HOPE" : .db 13
.char "AND SADNESS IN ME." : .db 13
.char "     (SOB) # #" : .db 13
.char "HERE'S A TOAST TO" : .db 13
.char "YOU, JUGI, FOR" : .db 13
.char "MATERIALIZING" : .db 13
.char "SUCH A PIECE! % $ %" : .db 13
.char "I HEARD A RUMOR THAT" : .db 13
.char "IT CAME TO YOU WHILE" : .db 13
.char "YOU WERE VISITING" : .db 13
.char "ANOTHER DIMENSION." : .db 13
.char "ANYWAY..." : .db 13
.char "BE SURE TO CHECK" : .db 13
.char "OUT `DOPE`!" : .db 13
.char "ALSO CHECK OUT THE" : .db 13
.char "C=64 REMIX OF" : .db 13
.char "`ONWARD RIDE` BY" : .db 13
.char "FLEX/ARTLINE DESIGNS" : .db 13
.char "OK, TIME TO GET" : .db 13
.char "UPLIFTED... @ @ @" : .db 13
.char "% $ % $ % $ % $ % $" : .db 13
.char "I LOVE ARPEGGIOS. $" : .db 13
.char "DUM, DUM, DU-DUM, .." : .db 13
.char "WHAT MORE IS THERE" : .db 13
.char "TO SAY, OR SING?" : .db 13
.char "UNFORTUNATELY," : .db 13
.char "NOT MUCH... BUT WE" : .db 13
.char "MUST STILL FILL THIS" : .db 13
.char "SPACE WITH MORE TEXT" : .db 13
.char "UNTIL THE END." : .db 13
.char "HEARD ANY COOL RETRO" : .db 13
.char "STYLE MUSIC LATELY?" : .db 13
.char "I COULDN'T GET THE" : .db 13
.char "THEME FROM" : .db 13
.char "HTTPS://Y-N10.COM" : .db 13
.char "OUT OF MY HEAD!" : .db 13
.char "SEEN ANY COOL RETRO" : .db 13
.char "THEMED TV SHOWS" : .db 13
.char "LATELY?" : .db 13
.char "I CAN RECOMMEND" : .db 13
.char "`HIGH SCORE`" : .db 13
.char "ON NETFLIX." : .db 13
.char "LOOKING FOR A BOOK" : .db 13
.char "TO READ? HOW ABOUT" : .db 13
.char "`MASTERS OF DOOM`?" : .db 13
.char "HEARD ANY COOL RETRO" : .db 13
.char "THEMED PODCASTS" : .db 13
.char "LATELY?" : .db 13
.char "I CAN RECOMMEND THE" : .db 13
.char "`NINTENDO VS SONY`" : .db 13
.char "EPISODE OF" : .db 13
.char "`BUSINESS WARS`." : .db 13
.char "% $ % $ % $ % $ % $" : .db 13
.char "OK, THAT'S ALL THE" : .db 13
.char "RECOMMENDATIONS" : .db 13
.char "WE HAVE TIME FOR" : .db 13
.char "IN THIS PRESENTATION" : .db 13
.char "... ... ... ... ..." : .db 13
.char "NOW IT'S TIME FOR" : .db 13
.char "SOME GREETINGS!" : .db 13
.char "I WOULD LIKE TO" : .db 13
.char "THANK ..." : .db 13
.char "(IN RANDOM ORDER)" : .db 13
.char "MOTHER EARTH" : .db 13
.char "MOTHER BRAIN" : .db 13
.char "EGGPLANT WIZARD" : .db 13
.char "BABY METROID" : .db 13
.char "BORIS KARLOFFICE" : .db 13
.char "GENE PACKMAN" : .db 13
.char "HUGH PACKMAN" : .db 13
.char "GEORGE PIKACHOONEY" : .db 13
.char "TONY SQUAWK" : .db 13
.char "ETHAN SQUAWKE" : .db 13
.char "LARA CRUFT" : .db 13
.char "HALF BERRY" : .db 13
.char "STEVE CAROUSEL" : .db 13
.char "THE ICE CLIMBERS" : .db 13
.char "JAMIE WOLFF" : .db 13
.char "SEAN PUN" : .db 13
.char "AXL ROSEGARDEN" : .db 13
.char "JOHN BADMAN" : .db 13
.char "AND, OF COURSE, THE" : .db 13
.char "HERO OF THIS STORY:" : .db 13
.char "    !!! YOU !!!    " : .db 13
.char "THANKS FOR LISTENING" : .db 13
.char "AND SEE YOU IN THE" : .db 13
.char "NEXT ADVENTURE..." : .db 13
.char "      THE END      " : .db 13
.char "% $ % $ % $ % $ % $" : .db 13
.db 13
.char "% $ % $ % $ % $ % $" : .db 13
.db 13,13,13,13,13,13,13,13
.db 13,13,13,13,13,13,13,13
.endp

.proc fetch_text_data_byte
    ldy #0
    lda [text_ptr],y
    inc text_ptr.lo
    bne +
    inc text_ptr.hi
  + rts
.endp

; hotspor_addr = $23C0 + (y/32 * 8) + x/32
; quadrant_index = ((y / 16) & 1)* 2 + (x/16 & 1)
; table_index = quadrant_index * 4
; table_offset = table_index * 2

; hotspot attribute table offset
; abcdefgh / 32 = 00000abc
; 00000abc * 8 = 00abc000
; abcdefgh & $E0 >> 2

; table offset
; abcdefgh / 16 = 0000abcd
; 0000abcd & 1 = 0000000d
; 0000000d * 2 = 000000d0

; 000000dx * 8 = 000dx000

.proc on_play_note
    cpx #0
    bne +
    jmp spawn_star
  + rts
.endp

.proc write_quadrant
    asl
    tax
    lda @@ptrs+1,x
    tay
    lda @@ptrs+0,x
    jmp copy_string_to_ppu_buffer
@@ptrs:
.dw @@upper_left
.dw @@upper_right
.dw @@lower_left
.dw @@lower_right
@@upper_left:
.db $20,$42,11
.char "UPPER LEFT "
@@upper_right:
.db $20,$42,11
.char "UPPER RIGHT"
@@lower_left:
.db $20,$42,11
.char "LOWER LEFT "
@@lower_right:
.db $20,$42,11
.char "LOWER RIGHT"
.endp

.proc init_spotlight
    lda #0
    sta spotlight_tick
    sta spotlight_pos_x.frac
    sta spotlight_pos_y.frac
    sta spotlight_speed_x.frac
    sta spotlight_speed_y.frac
    sta spotlight_speed_x.int
    sta spotlight_speed_y.int
    lda #128
    sta spotlight_pos_x.int
    lda #64
    sta spotlight_pos_y.int

    lda #$14
    sta spotlight_accel_x.frac
    lda #0
    sta spotlight_accel_x.int
    lda #$08
    sta spotlight_accel_y.frac
    lda #0
    sta spotlight_accel_y.int
    rts
.endp

.proc update_spotlight
    lda spotlight_accel_x.int
    bmi @@check_left_collision
    lda spotlight_pos_x.int
    cmp #160
    bcc @@check_vertical_collision
    @@invert_x_accel:
    lda spotlight_accel_x.frac
    eor #$FF
    sec
    adc #0
    sta spotlight_accel_x.frac
    lda spotlight_accel_x.int
    eor #$FF
    adc #0
    sta spotlight_accel_x.int
    jmp @@check_vertical_collision
    @@check_left_collision:
    lda spotlight_pos_x.int
    cmp #96
    bcc @@invert_x_accel

    @@check_vertical_collision:
    lda spotlight_accel_y.int
    bmi @@check_top_collision
    lda spotlight_pos_y.int
    cmp #136
    bcc @@apply_x_accel
    @@invert_y_accel:
    lda spotlight_accel_y.frac
    eor #$FF
    sec
    adc #0
    sta spotlight_accel_y.frac
    lda spotlight_accel_y.int
    eor #$FF
    adc #0
    sta spotlight_accel_y.int
    jmp @@apply_x_accel
    @@check_top_collision:
    lda spotlight_pos_y.int
    cmp #96
    bcc @@invert_y_accel

    @@apply_x_accel:
    lda spotlight_accel_x.frac
    clc
    adc spotlight_speed_x.frac
    sta spotlight_speed_x.frac
    lda spotlight_accel_x.int
    adc spotlight_speed_x.int
    sta spotlight_speed_x.int
    bmi @@clip_negative_x_speed
    cmp #3
    bcc @@apply_x_speed
    lda #3
    sta spotlight_speed_x.int
    lda #0
    sta spotlight_speed_x.frac
    beq @@apply_x_speed
    @@clip_negative_x_speed:
    cmp #$FD
    bcs @@apply_x_speed
    lda #$FD
    sta spotlight_speed_x.int
    lda #0
    sta spotlight_speed_x.frac

    @@apply_x_speed:
    lda spotlight_pos_x.frac
    clc
    adc spotlight_speed_x.frac
    sta spotlight_pos_x.frac
    lda spotlight_pos_x.int
    adc spotlight_speed_x.int
    sta spotlight_pos_x.int

    ; apply y accel and speed
    lda spotlight_accel_y.frac
    clc
    adc spotlight_speed_y.frac
    sta spotlight_speed_y.frac
    lda spotlight_accel_y.int
    adc spotlight_speed_y.int
    sta spotlight_speed_y.int
    bmi @@clip_negative_y_speed
    cmp #2
    bcc @@apply_y_speed
    lda #2
    sta spotlight_speed_y.int
    lda #0
    sta spotlight_speed_y.frac
    beq @@apply_y_speed
    @@clip_negative_y_speed:
    cmp #$FE
    bcs @@apply_y_speed
    lda #$FE
    sta spotlight_speed_y.int
    lda #0
    sta spotlight_speed_y.frac

    @@apply_y_speed:
    lda spotlight_pos_y.frac
    clc
    adc spotlight_speed_y.frac
    sta spotlight_pos_y.frac
    lda spotlight_pos_y.int
    adc spotlight_speed_y.int
    sta spotlight_pos_y.int

    lda spotlight_pos_y.int
    and #$E0
    lsr
    lsr
    sta t0
    lda spotlight_pos_x.int
    lsr
    lsr
    lsr
    lsr
    lsr
    ora t0 ; byte offset of hotspot (0..63)
    ora #$C0 ; low PPU address of hotspot
    sta t0

    lda spotlight_pos_y.int
    and #$10
    sta t1
    lda spotlight_pos_x.int
    and #$10
    lsr
    ora t1
    sta t1 ; table offset

    ; draw sprite
    ; left
    jsr next_sprite_index
    tax
    lda spotlight_pos_y.int
    sec
    sbc #8
    sta sprites._y,x
    lda spotlight_pos_x.int
    sec
    sbc #8
    sta sprites._x,x
    lda #1
    sta sprites.tile,x
    lda #3
    sta sprites.attr,x
    ; right
    jsr next_sprite_index
    tax
    lda spotlight_pos_y.int
    sec
    sbc #8
    sta sprites._y,x
    lda spotlight_pos_x.int
    sta sprites._x,x
    lda #3
    sta sprites.tile,x
    lda #3
    sta sprites.attr,x

    ;jsr write_quadrant

    lda #4
    sta t4
    @@row_loop:
    ldx t1
    lda @@spotlight_pointers+0,x
    sta tp.lo
    lda @@spotlight_pointers+1,x
    sta tp.hi

    ldy #0
    lda [tp],y ; relative offset from hotspot
    clc
    adc t0
    pha ; low PPU address
    iny
    lda [tp],y ; count
    sta t2
    tax
    sty t3
    pla
    ldy #$23
    jsr begin_ppu_string
    ldy t3
    @@column_loop:
    iny
    lda [tp],y
    sta ppu_buffer,x : inx
    dec t2
    bne @@column_loop
    jsr end_ppu_string

    dec t4
    beq @@done
    inc t1
    inc t1
    bne @@row_loop
    @@done:
    rts

@@spotlight_pointers:
.dw @@spot0_0
.dw @@spot0_1
.dw @@spot0_2
.dw @@spot0_3
.dw @@spot1_0
.dw @@spot1_1
.dw @@spot1_2
.dw @@spot1_3
.dw @@spot2_0
.dw @@spot2_1
.dw @@spot2_2
.dw @@spot2_3
.dw @@spot3_0
.dw @@spot3_1
.dw @@spot3_2
.dw @@spot3_3

; spotlight in upper left quadrant
@@spot0_0:
.db -17,$02,$00,$00 ; hotspot - 17
@@spot0_1:
.db -10,$04,$00,$40,$61,$00 ; hotspot - 10
@@spot0_2:
.db -2,$04,$00,$49,$6B,$01 ; hotspot - 2
@@spot0_3:
.db 7,$03,$00,$01,$00 ; hotspot + 7
; spotlight in upper right quadrant
@@spot1_0:
.db -16,$02,$00,$00 ; hotspot - 16
@@spot1_1:
.db -9,$04,$00,$94,$10,$00 ; hotspot - 9
@@spot1_2:
.db -1,$04,$04,$9E,$16,$00 ; hotspot - 1
@@spot1_3:
.db 7,$04,$00,$04,$00,$00 ; hotspot + 7
; spotlight in lower left quadrant
@@spot2_0:
.db -9,$03,$00,$10,$00 ; hotspot - 9
@@spot2_1:
.db -2,$04,$00,$94,$B6,$10 ; hotspot - 2
@@spot2_2:
.db 6,$04,$00,$04,$16,$00 ; hotspot + 6
@@spot2_3:
.db 15,$03,$00,$00,$00 ; hotspot + 15
; spotlight in lower right quadrant
@@spot3_0:
.db -9,$03,$00,$40,$00 ; hotspot - 9
@@spot3_1:
.db -1,$04,$40,$E9,$61,$00 ; hotspot - 1
@@spot3_2:
.db 7,$04,$00,$49,$01,$00 ; hotspot + 7
@@spot3_3:
.db 16,$02,$00,$00 ; hotspot + 16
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

.proc update_object
    ldy #object::age
    lda [current_object],y
    clc
    adc #1
    sta [current_object],y
    cmp #192
    bcc +
    inc kill_me
    rts

    ; calculate distance to spotlight
  + ldy #(object::x_pos + fp_8_8::int)
    lda [current_object],y
    cmp spotlight_pos_x.int
    bcs +
    lda spotlight_pos_x.int
    sec
    sbc [current_object],y
    jmp ++
  + sbc spotlight_pos_x.int
 ++ lsr
    lsr
    lsr
    lsr
    sta t0

    ldy #(object::y_pos + fp_8_8::int)
    lda [current_object],y
    cmp spotlight_pos_y.int
    bcs +
    lda spotlight_pos_y.int
    sec
    sbc [current_object],y
    jmp ++
  + sbc spotlight_pos_y.int
 ++ lsr
    lsr
    lsr
    lsr
    clc
    adc t0
    cmp #4
    bcc +
    lda #3
  + eor #3
    sta t0

    ldy #(object::x_pos + fp_8_8::int)
    lda [current_object],y
    cmp spotlight_pos_x.int
    bcs @@accelerate_left
    ldy #(object::x_accel + fp_8_8::int)
    lda #0
    sta [current_object],y
    ldy #(object::x_accel + fp_8_8::frac)
    lda #$18
    sta [current_object],y
    bpl @@apply_x_accel
    @@accelerate_left:
    ldy #(object::x_accel + fp_8_8::int)
    lda #$FF
    sta [current_object],y
    ldy #(object::x_accel + fp_8_8::frac)
    lda #$E8
    sta [current_object],y

    @@apply_x_accel:
    ldy #(object::x_accel + fp_8_8::frac)
    lda [current_object],y
    clc
    ldy #(object::x_speed + fp_8_8::frac)
    adc [current_object],y
    sta [current_object],y
    ldy #(object::x_accel + fp_8_8::int)
    lda [current_object],y
    ldy #(object::x_speed + fp_8_8::int)
    adc [current_object],y
    sta [current_object],y
    bmi @@clip_negative_x_speed
    cmp #2
    bcc @@apply_x_speed
    ldy #(object::x_speed + fp_8_8::int)
    lda #2
    sta [current_object],y
    ldy #(object::x_speed + fp_8_8::frac)
    lda #0
    sta [current_object],y
    bpl @@apply_x_speed
    @@clip_negative_x_speed:
    cmp #$FE
    bcs @@apply_x_speed
    ldy #(object::x_speed + fp_8_8::int)
    lda #$FE
    sta [current_object],y
    ldy #(object::x_speed + fp_8_8::frac)
    lda #0
    sta [current_object],y

    @@apply_x_speed:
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

    ldy #(object::y_pos + fp_8_8::int)
    lda [current_object],y
    cmp spotlight_pos_y.int
    bcs @@accelerate_up
    ldy #(object::y_accel + fp_8_8::int)
    lda #0
    sta [current_object],y
    ldy #(object::y_accel + fp_8_8::frac)
    lda #$18
    sta [current_object],y
    bpl @@apply_y_accel
    @@accelerate_up:
    ldy #(object::y_accel + fp_8_8::int)
    lda #$FF
    sta [current_object],y
    ldy #(object::y_accel + fp_8_8::frac)
    lda #$E8
    sta [current_object],y

    @@apply_y_accel:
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
    bmi @@clip_negative_y_speed
    cmp #2
    bcc @@apply_y_speed
    ldy #(object::y_speed + fp_8_8::int)
    lda #2
    sta [current_object],y
    ldy #(object::y_speed + fp_8_8::frac)
    lda #0
    sta [current_object],y
    bpl @@apply_y_speed
    @@clip_negative_y_speed:
    cmp #$FE
    bcs @@apply_y_speed
    ldy #(object::y_speed + fp_8_8::int)
    lda #$FE
    sta [current_object],y
    ldy #(object::y_speed + fp_8_8::frac)
    lda #0
    sta [current_object],y

    @@apply_y_speed:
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
    ldy #object::age
    lda [current_object],y
    and #$F8
    lsr
    lsr
    lsr
    tay
    lda @@star_size_by_age,y
    clc
    adc #$41
    sta t1
    sta sprites.tile,x
    lda t0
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
    lda t0
    sta sprites.attr,x
    rts
@@star_size_by_age:
.db 0,4,8,12,16,20,24,28
.db 28,28,24,24,20,20,16,16
.db 12,12,8,8,4,4,4,0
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
TC_SLOT set_target_palette ; 2
TC_SLOT reset_timer_data ; 3
.endp

.proc fetch_timer_data_byte
    ldy #0
    lda [timer_data_ptr],y
    inc timer_data_ptr.lo
    bne +
    inc timer_data_ptr.hi
  + rts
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

.proc set_target_palette
    jsr fetch_timer_data_byte
    sta tp.lo
    jsr fetch_timer_data_byte
    sta tp.hi
    ldy #31
  - lda [tp],y
    sta target_palette,y
    dey
    bpl -
    rts
.endp

.proc reset_timer_data
    ldcay @@timer_data
    sta timer_data_ptr.lo
    sty timer_data_ptr.hi
    rts
@@timer_data:
.db 0,50
.db 1,20
.db 2 : .dw @@green_palette
.db $FF
.db 2 : .dw @@red_palette
.db $FF
.db 2 : .dw @@cyan_palette
.db $FF
.db 2 : .dw @@blue_palette
.db $FF
.db 2 : .dw @@gold_palette
.db $FF
.db 2 : .dw @@purple_palette
.db $FF
.db 2 : .dw @@other_other_green_palette
.db $FF
.db 2 : .dw @@other_blue_palette
.db $FF
.db 2 : .dw @@brown_palette
.db $FF
.db 2 : .dw @@pink_palette
.db $FF
.db 2 : .dw @@other_green_palette
.db $FF
.db 2 : .dw @@other_pink_palette
.db $FF
.db 3
.db $FF

; https://www.freevector.com/psychedelic-pattern-with-circles-28590#
; https://www.freepik.com/free-vector/cute-hamster-holding-cheek-cartoon-illustration_13037994.htm#page=2&query=Cartoon&position=27

@@blue_palette:
.db $0F,$0F,$01,$11
.db $0F,$01,$11,$21
.db $0F,$11,$21,$31
.db $0F,$21,$31,$20
.db $0F,$0F,$01,$11
.db $0F,$01,$11,$21
.db $0F,$11,$21,$31
.db $0F,$21,$31,$20

@@other_blue_palette:
.db $0F,$0F,$02,$12
.db $0F,$02,$12,$22
.db $0F,$12,$22,$32
.db $0F,$22,$32,$20
.db $0F,$0F,$02,$12
.db $0F,$02,$12,$22
.db $0F,$12,$22,$32
.db $0F,$22,$32,$20

@@purple_palette:
.db $0F,$0F,$03,$13
.db $0F,$03,$13,$23
.db $0F,$13,$23,$33
.db $0F,$23,$33,$20
.db $0F,$0F,$03,$13
.db $0F,$03,$13,$23
.db $0F,$13,$23,$33
.db $0F,$23,$33,$20

@@pink_palette:
.db $0F,$0F,$04,$14
.db $0F,$04,$14,$24
.db $0F,$14,$24,$34
.db $0F,$24,$34,$20
.db $0F,$0F,$04,$14
.db $0F,$04,$14,$24
.db $0F,$14,$24,$34
.db $0F,$24,$34,$20

@@other_pink_palette:
.db $0F,$0F,$05,$15
.db $0F,$05,$15,$25
.db $0F,$15,$25,$35
.db $0F,$25,$35,$20
.db $0F,$0F,$05,$15
.db $0F,$05,$15,$25
.db $0F,$15,$25,$35
.db $0F,$25,$35,$20

@@red_palette:
.db $0F,$0F,$06,$16
.db $0F,$06,$16,$26
.db $0F,$16,$26,$36
.db $0F,$26,$36,$20
.db $0F,$0F,$06,$16
.db $0F,$06,$16,$26
.db $0F,$16,$26,$36
.db $0F,$26,$36,$20

@@brown_palette:
.db $0F,$0F,$07,$17
.db $0F,$07,$17,$27
.db $0F,$17,$27,$37
.db $0F,$27,$37,$20
.db $0F,$0F,$07,$17
.db $0F,$07,$17,$27
.db $0F,$17,$27,$37
.db $0F,$27,$37,$20

@@gold_palette:
.db $0F,$0F,$08,$18
.db $0F,$08,$18,$28
.db $0F,$18,$28,$38
.db $0F,$28,$38,$20
.db $0F,$0F,$08,$18
.db $0F,$08,$18,$28
.db $0F,$18,$28,$38
.db $0F,$28,$38,$20

@@other_green_palette:
.db $0F,$0F,$09,$19
.db $0F,$09,$19,$29
.db $0F,$19,$29,$39
.db $0F,$29,$39,$20
.db $0F,$0F,$09,$19
.db $0F,$09,$19,$29
.db $0F,$19,$29,$39
.db $0F,$29,$39,$20

@@green_palette:
.db $0F,$0F,$0A,$1A
.db $0F,$0A,$1A,$2A
.db $0F,$1A,$2A,$3A
.db $0F,$2A,$3A,$20
.db $0F,$0F,$0A,$1A
.db $0F,$0A,$1A,$2A
.db $0F,$1A,$2A,$3A
.db $0F,$2A,$3A,$20

@@other_other_green_palette:
.db $0F,$0F,$0B,$1B
.db $0F,$0B,$1B,$2B
.db $0F,$1B,$2B,$3B
.db $0F,$2B,$3B,$20
.db $0F,$0F,$0B,$1B
.db $0F,$0B,$1B,$2B
.db $0F,$1B,$2B,$3B
.db $0F,$2B,$3B,$20

@@cyan_palette:
.db $0F,$0F,$0C,$1C
.db $0F,$0C,$1C,$2C
.db $0F,$1C,$2C,$3C
.db $0F,$2C,$3C,$20
.db $0F,$0F,$0C,$1C
.db $0F,$0C,$1C,$2C
.db $0F,$1C,$2C,$3C
.db $0F,$2C,$3C,$20
.endp

.proc update_palette
    lda palette_tick
    cmp #8
    bcc @@check_palette_changed
    jmp @@next_tick

    @@check_palette_changed:
    asl
    asl
    tax
    lda palette+0,x
    cmp target_palette+0,x
    bne @@update_palette
    lda palette+1,x
    cmp target_palette+1,x
    bne @@update_palette
    lda palette+2,x
    cmp target_palette+2,x
    bne @@update_palette
    lda palette+3,x
    cmp target_palette+3,x
    beq @@next_tick

    @@update_palette:
    ldy #3
    @@update_loop:
    lda palette,x
    eor target_palette,x
    and #$30
    beq @@same_intensity
    lda palette,x
    cmp target_palette,x
    bcc @@increase_intensity
    ; decrease intensity
    sbc #$10
    sta palette,x
    bpl @@next_iteration
    @@increase_intensity:
    cmp #$0F
    bne @@not_black
    @@copy_target_of_lowest_intensity:
    lda target_palette,x
    and #$0F
    sta palette,x
    bpl @@next_iteration
    @@not_black:
    clc
    adc #$10
    sta palette,x
    bpl @@next_iteration
    @@same_intensity:
    lda target_palette,x
    cmp #$0F
    beq @@copy_target
    cmp #$20
    beq @@copy_target
    cmp #$30
    beq @@copy_target
    cmp palette,x
    beq @@next_iteration
    bcs @@increase_color
    lda palette,x
    cmp #$0F
    beq @@copy_target_of_lowest_intensity
    ; decrease color
    dec palette,x
    bpl @@next_iteration
    @@increase_color:
    inc palette,x
    bpl @@next_iteration
    @@copy_target:
    sta palette,x

    @@next_iteration:
    inx
    dey
    bpl @@update_loop

    ; copy to PPU buffer
    ldy #$3F
    lda palette_tick
    asl
    asl
    pha
    ldx #4
    jsr begin_ppu_string
    pla
    tay
    lda palette+0,y
    sta ppu_buffer,x : inx
    lda palette+1,y
    sta ppu_buffer,x : inx
    lda palette+2,y
    sta ppu_buffer,x : inx
    lda palette+3,y
    sta ppu_buffer,x : inx
    jsr end_ppu_string

    @@next_tick:
    inc palette_tick
    lda palette_tick
    cmp palette_speed
    bne @@exit
    lda #0
    sta palette_tick
    @@exit:
    rts
.endp

; D0AF
.proc world_main
    jsr reset_sprites
    jsr update_timer
    jsr update_text
    jsr update_spotlight
    jsr update_objects
    jsr update_palette
    progbuf_load world_main
    jmp progbuf_push
.endp

.end
