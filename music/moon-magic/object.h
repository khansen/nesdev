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

.ifndef OBJECT_H
.define OBJECT_H

.include "common/ptr.h"
.include "common/dimension.h"
.include "common/fixedpoint.h"
.include "common/point.h"

.record object_status offscreen:1, invisible:1, pad0:3, bg_ignore:1, collision_mode:1, direction:1

OBJECT_STATUS_OFFSCREEN .equ mask object_status::offscreen
OBJECT_STATUS_INVISIBLE .equ mask object_status::invisible
OBJECT_STATUS_BG_IGNORE .equ mask object_status::bg_ignore
OBJECT_STATUS_COLL_MODE .equ mask object_status::collision_mode
OBJECT_STATUS_DIRECTION .equ mask object_status::direction

; Structure that describes an object's (world) location.
.struc object_location
_x  .fp_16_8
_y  .fp_16_8
.ends

; Structure that describes an object's speed.
.struc object_speed
_x  .fp_8_8
_y  .fp_8_8
.ends

; Structure that describes an object's acceleration.
; Only fractional: $80 = -0.5, $7F = 0.49609375
.struc object_accel
_x  .byte
_y  .byte
.ends

; Structure that describes an object's animation state.
.struc object_animation
    tick        .byte ; number of frames until next cel
    loop_pos    .byte ; current index in loop table
    loop_start  .byte ; start index in loop table
.ends

; Object state is so huge it must be split into several structures.
; Each structure has the same size, so they can be indexed interchangeably.

; Structure, first: Core stuff.

.struc object_1_state
status      .object_status      ; 1 - the status of the object
action      .byte               ; 1 - the object action
range       .dimension          ; 2 - the extent (in pixels) of the object
timer       .byte               ; 1
pad0        .byte               ; 1
pad1        .byte               ; 1
next        .byte               ; 1 - next object on list
prev        .byte               ; 1 - previous object on list
.ends

; Structure, second: Coordinates.

.struc object_2_state
pos         .object_location    ; 6 - fixed-point world coordinates of object
screen_pos  .point              ; 2 - screen coordinates
pad0        .byte
.ends

; Structure, third: Movement and animation.

.struc object_3_state
speed       .object_speed       ; 4 - fixed-point speed
accel       .object_accel       ; 2 - fixed-point acceleration
animation   .object_animation   ; 3
.ends

.endif  ; !OBJECT_H
