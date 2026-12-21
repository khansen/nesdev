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

.ifndef BGCOLLISION_H
.define BGCOLLISION_H

; possible flags returned by move_object()
COLLISION_LEFT  .equ    $01
COLLISION_RIGHT .equ    $02
COLLISION_UP    .equ    $04
COLLISION_DOWN  .equ    $08
COLLISION_PIXEL .equ    $10

TA_AIR          .equ    $8
TA_LADDER       .equ    $9
TA_DOOR         .equ    $A
TA_SOLIDONTOP   .equ    $B
TA_LADDERBELOW  .equ    $C
TA_SOLID        .equ    $D

.endif  ; !BGCOLLISION_H
