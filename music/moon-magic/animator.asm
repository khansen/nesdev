;
;    Copyright (C) 2004, 2005 Kent Hansen.
;
;    This file is part of Neotoxin.
;
;    Neotoxin is free software; you can redistribute it and/or modify
;    it under the terms of the GNU General Public License as published by
;    the Free Software Foundation; either version 2 of the License, or
;    (at your option) any later version.
;
;    Neotoxin is distributed in the hope that it will be useful,
;    but WITHOUT ANY WARRANTY; without even the implied warranty of
;    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
;    GNU General Public License for more details.
;
;    You should have received a copy of the GNU General Public License
;    along with this program; if not, write to the Free Software
;    Foundation, Inc., 59 Temple Place, Suite 330, Boston, MA  02111-1307  USA
;

; Description:
; Animation-related stuff.

; An animation is called a "loop".
; A loop consists of one or more "cels".
; The loop format is as follows:
; Byte 0: Speed (# of ticks per cel increment)
; Byte 1: Cel 0 index
; Byte 2: Cel 1 index
; ....
; Byte X: $FF (loops backs to cel 0 again)

; Selecting a loop means setting the index into the "loop table", which is
; just an array of data in format described above.

; There is a "cel table" which contains pointers to the cels. This table is
; shared by all loops.
; The format of a cel is as follows:
; Byte 0: # of sprites
; Byte (1,2,3,4): (relative Y, tile #, attribs, relative X) of sprite 0
; ...
; The sprite coordinates are relative to the center of the object being
; animated. For instance, to draw a centered 32x32 cel made up of four 8x8
; sprites, the (X, Y) coordinates would be
; (-8, -8) [top left], (-8, 0) [top right], (0, -8) [bottom left], (0, 0) [bottom right]

.include "animator.h"
.include "object.h"
.include "common/sprite.h"

.dataseg zeropage

; The animator state must must be initialized from the outside in order for
; animations to work; it contains pointers to the actual animation data
; (loops + cels).
animator    .animator_state

; Temp variables
cel             .ptr
screen          .point
sprite_count    .byte

.codeseg

; exported API
.public set_animator_data
.public set_animator_loop_table
.public set_animator_cel_table
.public set_object_loop
.public advance_object_animation
.public render_object
.public render_cel_num

; external symbols that we need to read/write
.extrn objects_1:object_1_state
.extrn objects_2:object_2_state
.extrn objects_3:object_3_state
.extrn sprites:sprite_state
.extrn sprite_index:byte
.extrn chr_banks:byte

; Sets the loop for an object.
;
; Params:   A = start index
;           X = object index
; Returns:  Nothing
;
; Updates the object's animation state to prepare for playing the given loop.
; Must be called at least once before calling animator_tick().

.proc set_object_loop
    sta objects_3.animation.loop_start,x
    tay
    lda [animator.loop_table],y ; speed
    sta objects_3.animation.tick,x
    iny
    tya
    sta objects_3.animation.loop_pos,x  ; index of first cel #
    rts
.endp

; Does one "tick" of animation update for an object (i.e. advances by one frame).
; Params:   X = object index
; Returns:  Nothing

.proc advance_object_animation
    dec objects_3.animation.tick,x
    bne +       ; Exit if no new cel
    ldy objects_3.animation.loop_pos,x
    iny
    lda [animator.loop_table],y
    cmp #$FF    ; End of loop reached?
    bne ++      ; If not, next cel
    ldy objects_3.animation.loop_start,x
    iny         ; Index 1st cel again (loop loop)
 ++ tya
    sta objects_3.animation.loop_pos,x  ; Index of new cel
    ldy objects_3.animation.loop_start,x
    lda [animator.loop_table],y
    sta objects_3.animation.tick,x  ; reset tick
  + rts
.endp

; Renders one cel of animation for an object.
; Use the entrypoint render_cel_num() if the object does not use the standard
; animation engine variables.
; Params:  X = object index
; Returns: Nothing

.proc render_object
    ldy objects_3.animation.loop_pos,x
    lda [animator.loop_table],y ; cel index
    render_cel_num:
    asl
    tay
    lda [animator.cel_table],y
    iny
    sta cel.lo
    lda [animator.cel_table],y
    sta cel.hi
    ; get screen cordinates
    lda     objects_2.screen_pos._x,x
    sta     screen._x
    jmp     +
;    lda     objects_2.pos._x.frac,x
;    bpl     +
;    inc     screen._x
;    bne     +
  + lda     objects_2.screen_pos._y,x
    sta     screen._y

    ldy     #0
    lda     [cel],y           ; # of sprites in the cel
    iny
    sta     sprite_count
    ; save object index
    txa
    pha
    ;
    lda     objects_1.status,x
    ldx     sprite_index             ; X = index into sprite RAM
    lsr                             ; CF = object's direction
    bcc     draw_one_sprite

; Loop which draws all sprites that make up the cel FLIPPED, one at a time
; ... this should be as FAST as possible, since it might be executed
; up to 64 times per frame!! (not very likely though)

    draw_one_sprite_flipped:
; 1st byte [Y coord]
    lda     [cel],y   ; signed Y coord relative to obj's center
    php
    iny
    clc
    adc     screen._y       ; add obj's Y coord to get sprite's Y coord
    plp
    bmi     +               ; branch if relative Y coord was negative
    cmp     screen._y       ; RelY was positive: ScreenY+RelY should be >= ScreenY
    bcc     @@clip_sprite_y     ; otherwise, it wrapped around, don't display
    bcs     ++
  + cmp     screen._y       ; RelY was negative: ScreenY+RelY should be < ScreenY
    bcs     @@clip_sprite_y     ; otherwise, it wrapped around, don't display
 ++ sta     sprites._y,x
; 2nd byte [tile value]
    lda     [cel],y
    iny
    sta     sprites.tile,x
; 3rd byte [attributes]
    lda     [cel],y
    iny
    eor     #$40            ; toggle x flip
    sta     sprites.attr,x
; 4th byte [X coord]
    lda     [cel],y         ; signed X coord relative to obj's center
    eor     #$FF
    sbc     #$07
    php
    iny
    clc
    adc     screen._x
    plp
    bmi     +
    cmp     screen._x
    bcc     @@clip_sprite_x
    bcs     ++
  + cmp     screen._x
    bcs     @@clip_sprite_x
 ++ sta     sprites._x,x
    txa
    clc
    adc     #SPRITE_INDEX_INCR
    tax                     ; X is now ready to index next sprite
    @@next_sprite:
    dec     sprite_count    ; done all sprites?
    bne     draw_one_sprite_flipped
    stx     sprite_index    ; store new position in sprite RAM
    pla
    tax                     ; restore object index
    rts

    @@clip_sprite_x:
    lda     #$F4
    sta     sprites._y,x
    bmi     @@next_sprite

    @@clip_sprite_y:
    iny
    iny
    iny
    bne     @@next_sprite

; Loop which draws all sprites that make up the cel, one at a time
; ... this should be as FAST as possible, since it might be executed
; up to 64 times per frame!! (not very likely though)

    draw_one_sprite:
; 1st byte [Y coord]
    lda     [cel],y   ; signed Y coord relative to obj's center
    php
    iny
    clc
    adc     screen._y       ; add obj's Y coord to get sprite's Y coord
    plp
    bmi     +               ; branch if relative Y coord was negative
    cmp     screen._y       ; RelY was positive: ScreenY+RelY should be >= ScreenY
    bcc     @@clip_sprite_y     ; otherwise, it wrapped around, don't display
    bcs     ++
  + cmp     screen._y       ; RelY was negative: ScreenY+RelY should be < ScreenY
    bcs     @@clip_sprite_y     ; otherwise, it wrapped around, don't display
 ++ sta     sprites._y,x
; 2nd byte [tile value]
    lda     [cel],y
    iny
    sta     sprites.tile,x
; 3rd byte [attributes]
    lda     [cel],y
    iny
    sta     sprites.attr,x
; 4th byte [X coord]
    lda     [cel],y         ; signed X coord relative to obj's center
    php
    iny
    clc
    adc     screen._x
    plp
    bmi     +
    cmp     screen._x
    bcc     @@clip_sprite_x
    bcs     ++
  + cmp     screen._x
    bcs     @@clip_sprite_x
 ++ sta     sprites._x,x
    txa
    clc
    adc     #15*4
    tax                     ; X is now ready to index next sprite
    @@next_sprite:
    dec     sprite_count    ; done all sprites?
    bne     draw_one_sprite
    stx     sprite_index    ; store new position in sprite RAM
    pla
    tax                     ; restore object index
    rts

    @@clip_sprite_x:
    lda     #$F4
    sta     sprites._y,x
    bmi     @@next_sprite

    @@clip_sprite_y:
    iny
    iny
    iny
    bne     @@next_sprite
.endp

; Sets the animator loop table.
; Params:  A, Y = pointer to table
; Returns: Nothing
.proc set_animator_loop_table
    sta animator.loop_table.lo
    sty animator.loop_table.hi
    rts
.endp

; Sets the animator cel table.
; Params:  A, Y = pointer to table
; Returns: Nothing
.proc set_animator_cel_table
    sta animator.cel_table.lo
    sty animator.cel_table.hi
    rts
.endp

.proc set_animator_data
    ; use loop_table as temp pointer
    sta animator.loop_table.lo
    sty animator.loop_table.hi
    ldy #0
    ; loop table
    lda [animator.loop_table],y
    pha
    iny
    lda [animator.loop_table],y
    pha
    iny
    ; cel table
    lda [animator.loop_table],y
    pha
    iny
    lda [animator.loop_table],y
    tay
    pla
    jsr set_animator_cel_table
    pla
    tay
    pla
    jsr set_animator_loop_table
    rts
.endp

.end
