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
; Functions for movement of objects.

; A straightforward physics scheme is used:
; - Each object has a 16x8 fixed-point location in the "world"
; - Each object has an 8x8 fixed-point speed which is added to the location
;   every "tick"
; - Each object has a 0x8 fixed-point acceleration which is added to the
;   speed every "tick"

; Naturally, object movement is tightly coupled with background collision
; detection: An object should only be allowed to move if it's not obstructed.
; See collision.asm.

.include "object.h"
.include "bgcollision.h"

.dataseg

.public collision_status    .byte

.codeseg

.public move_object

.extrn objects_1:object_1_state
.extrn objects_2:object_2_state
.extrn objects_3:object_3_state
.extrn can_object_move_right:proc
.extrn can_object_move_left:proc
.extrn can_object_move_down:proc
.extrn can_object_move_up:proc

;-----------------------------------------------------------------------------

; Moves an object right a fixed-point number of pixels.
; Params:   A = # of integer pixels to move
;           ZF = A == 0

.proc move_object_right
    beq +
    jsr move_object_pixels_right
    bcc +
    rts
    ; fractional part
  + lda objects_2.pos._x.frac,x
    adc objects_3.speed._x.frac,x
    bcc +
    pha
    lda #1
    jsr move_object_pixels_right
    pla
    bcc +
    rts
  + sta objects_2.pos._x.frac,x
    rts
.endp

; Moves an object right an integer amount of pixels.
; Params:   A = # of integer pixels to move

.proc move_object_pixels_right
    tay
  - lda objects_2.pos._x.int.lo,x
    sec
    adc objects_1.range.width,x
    and #$0F
    bne +   ; move OK if not at a 16-pixel border
    tya
    pha
    jsr can_object_move_right
    pla
    tay
    bcc +
    ; CRASH
    rts
  + inc objects_2.pos._x.int.lo,x
    bne +
    inc objects_2.pos._x.int.hi,x
  + dey
    bne -
    ; no crash
    clc
    rts
.endp

;-----------------------------------------------------------------------------

; Moves an object left a fixed-point number of pixels.
; Params:   A = # of integer pixels to move
;           ZF = A == 0

.proc move_object_left
    beq +
    jsr move_object_pixels_left
    bcc +
    rts
    ; fractional part
  + lda objects_2.pos._x.frac,x
    adc objects_3.speed._x.frac,x
    bcc +
    pha
    lda #1
    jsr move_object_pixels_left
    pla
    bcc +
    rts
  + sta objects_2.pos._x.frac,x
    rts
.endp

; Moves an object left an integer amount of pixels.
; Params:   A = # of integer pixels to move

.proc move_object_pixels_left
    tay
  - lda objects_2.pos._x.int.lo,x
    clc
    sbc objects_1.range.width,x
    and #$0F
    cmp #$0F
    bne +   ; move OK if not at a 16-pixel border
    tya
    pha
    jsr can_object_move_left
    pla
    tay
    bcc +
    ; CRASH
    rts
  + lda objects_2.pos._x.int.lo,x
    bne +
    dec objects_2.pos._x.int.hi,x
  + dec objects_2.pos._x.int.lo,x
    dey
    bne -
    ; no crash
    clc
    rts
.endp

;-----------------------------------------------------------------------------

; Moves an object down a fixed-point number of pixels.
; Params:   A = # of integer pixels to move
;           ZF = A == 0

.proc move_object_down
    beq +
    jsr move_object_pixels_down
    bcc +
    rts
    ; fractional part
  + lda objects_2.pos._y.frac,x
    adc objects_3.speed._y.frac,x
    bcc +
    pha
    lda #1
    jsr move_object_pixels_down
    pla
    bcc +
    rts
  + sta objects_2.pos._y.frac,x
    rts
.endp

; Moves an object down an integer amount of pixels.
; Params:   A = # of integer pixels to move

.proc move_object_pixels_down
    tay
  - lda objects_2.pos._y.int.lo,x
    sec
    adc objects_1.range.height,x
    and #$0F
    bne +   ; move OK if not at a 16-pixel border
    tya
    pha
    jsr can_object_move_down
    pla
    tay
    bcc +
    ; CRASH
    rts
  + inc objects_2.pos._y.int.lo,x
    bne +
    inc objects_2.pos._y.int.hi,x
  + dey
    bne -
    ; no crash
    clc
    rts
.endp

;-----------------------------------------------------------------------------

; Moves an object up a fixed-point number of pixels.
; Params:   A = # of integer pixels to move
;           ZF = A == 0

.proc move_object_up
    beq +
    jsr move_object_pixels_up
    bcc +
    rts
    ; fractional part
  + lda objects_2.pos._y.frac,x
    adc objects_3.speed._y.frac,x
    bcc +
    pha
    lda #1
    jsr move_object_pixels_up
    pla
    bcc +
    rts
  + sta objects_2.pos._y.frac,x
    rts
.endp

; Moves an object up an integer amount of pixels.
; Params:   A = # of integer pixels to move

.proc move_object_pixels_up
    tay
  - lda objects_2.pos._y.int.lo,x
    clc
    sbc objects_1.range.height,x
    and #$0F
    cmp #$0F
    bne +   ; move OK if not at a 16-pixel border
    tya
    pha
    jsr can_object_move_up
    pla
    tay
    bcc +
    ; CRASH
    rts
  + lda objects_2.pos._y.int.lo,x
    bne +
    dec objects_2.pos._y.int.hi,x
  + dec objects_2.pos._y.int.lo,x
    dey
    bne -
    rts
.endp

;-----------------------------------------------------------------------------

; Updates object location according to its speed.
; Updates object speed according to its acceleration.
; Returns:  A = collision status (COLLISION_*)

.proc move_object
    lda #0
    sta collision_status    ; reset collision status
; x direction
    lda objects_3.speed._x.frac,x
    ora objects_3.speed._x.int,x
    beq @@maybe_update_x_speed
    ; speed non-zero - move!
    lda objects_3.speed._x.int,x
    bmi @@neg_x_speed
    ; positive X speed - move right
    jsr move_object_right
    bcc @@update_x_speed
    ; collided!
    lda collision_status
    ora #COLLISION_RIGHT
    sta collision_status
    bcs @@maybe_update_x_speed
    @@neg_x_speed:
    ; negative X speed - move left
    eor #$FF
    clc
    adc #$01
    jsr move_object_left
    bcc @@update_x_speed
    ; collided!
    lda collision_status
    ora #COLLISION_LEFT
    sta collision_status

    @@maybe_update_x_speed:
    ; X speed is zero. only update speed if possible to move.
    lda objects_3.accel._x,x
    beq @@move_y_dir
    bmi +
    ; positive X acceleration - OK if can move right
    jsr can_object_move_right
    bcs @@move_y_dir
    bcc @@update_x_speed
  + ; negative X acceleration - OK if can move left
    jsr can_object_move_left
    bcs @@move_y_dir

    @@update_x_speed:
    lda objects_3.accel._x,x
    clc
    bmi @@neg_x_accel
    ; positive X acceleration
    adc objects_3.speed._x.frac,x
    sta objects_3.speed._x.frac,x
    bcc @@move_y_dir
    inc objects_3.speed._x.int,x
    bcs @@move_y_dir
    @@neg_x_accel:
    ; negative X acceleration
    adc objects_3.speed._x.frac,x
    sta objects_3.speed._x.frac,x
    lda objects_3.speed._x.int,x
    adc #$FF
    sta objects_3.speed._x.int,x

    @@move_y_dir:
    lda objects_3.speed._y.frac,x
    ora objects_3.speed._y.int,x
    beq @@maybe_update_y_speed
    ; speed non-zero - move!
    lda objects_3.speed._y.int,x
    bmi @@neg_y_speed
    ; positive Y speed - move down
    jsr move_object_down
    bcc @@update_y_speed
    ; collided!
    lda collision_status
    ora #COLLISION_DOWN
    sta collision_status
    bcs @@maybe_update_y_speed

    @@neg_y_speed:
    ; negative Y speed - move up
    eor #$FF
    clc
    adc #$01
    jsr move_object_up
    bcc @@update_y_speed
    ; collided!
    lda collision_status
    ora #COLLISION_UP
    sta collision_status

    @@maybe_update_y_speed:
    ; Y speed is zero. only update speed if possible to move.
    lda objects_3.accel._y,x
    beq @@done
    bmi +
    ; positive Y acceleration - OK if can move down
    jsr can_object_move_down
    bcs @@done
    bcc @@update_y_speed
  + ; negative Y acceleration - OK if can move up
    jsr can_object_move_up
    bcs @@done

    @@update_y_speed:
    lda objects_3.accel._y,x
    clc
    bmi @@neg_y_accel
    ; positive Y acceleration
    adc objects_3.speed._y.frac,x
    sta objects_3.speed._y.frac,x
    bcc @@done
    inc objects_3.speed._y.int,x
    bcs @@done
    @@neg_y_accel:
    ; negative Y acceleration
    adc objects_3.speed._y.frac,x
    sta objects_3.speed._y.frac,x
    lda objects_3.speed._y.int,x
    adc #$FF
    sta objects_3.speed._y.int,x

    @@done:
    lda collision_status
    rts
.endp

.end
