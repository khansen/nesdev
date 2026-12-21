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
; Core object stuff.

.include "object.h"
.include <common/ptr.h>
.include <common/ppu.h>

;.define DEBUG_OBJECTS
.ifdef DEBUG_OBJECTS
.include <common/sprite.h>
.endif

.dataseg

.ifdef DEBUG_OBJECTS
counter .db
.extrn sprites:.sprite_state
.endif

.ifndef OBJECTS_MAX
OBJECTS_MAX .equ 24
.endif  ; !OBJECTS_MAX

.if (sizeof object_1_state != sizeof object_2_state)
.error "Size of object_*_state must be the same"
.endif
.if (sizeof object_2_state != sizeof object_3_state)
.error "Size of object_*_state must be the same"
.endif

; The array of objects.
; Split into three parts, so we can still address many objects
; using just X or Y register
.public objects_1 .object_1_state[OBJECTS_MAX]
.public objects_2 .object_2_state[OBJECTS_MAX]
.public objects_3 .object_3_state[OBJECTS_MAX]

;.align objects 256

.dataseg zeropage

; Offset of head of free object list.
free_head   .byte

; Offset of head of active object list.
.public active_head .byte

; Offset of tail of active object list.
active_tail .byte

; Temp offset.
ofs         .byte

; by convention, the first N actions are the initializers for
; the possible object types 0..N-1
action_table .ptr

.codeseg

; exported API
.public reset_objects
.public alloc_object
.public free_object
.public set_objects_action_table
.public iterate_objects

.public set_object_status
.public set_object_action
.public execute_object_action
.public set_object_pos_x
.public get_object_pos_x
.public set_object_pos_y
.public get_object_pos_y
.public get_object_screen_pos
.public set_object_speed_x
.public set_object_speed_y
.public set_object_accel_x
.public set_object_accel_y
.public set_object_range
.public set_object_timer
.public decr_object_timer
.public copy_object_pos
.public object_pos_to_screen

.extrn ppu:ppu_state

; Executes an object action.
; Params:  A = action #
;          X = object offset
.proc execute_object_action
    asl
    tay
    lda [action_table],y
    iny
    pha
    lda [action_table],y
    pha
    rts
.endp

; Sets an object's action.
; Params:  A = action #
;          X = object offset
.proc set_object_action
    sta objects_1.action,x
    rts
.endp

; Allocates a new object from free list.
; Adds it to end of active list.
; Params: None
; Returns: Y = offset of the new object, or $FF if no slots available
.proc alloc_object
; if (free_head == NULL) return;
    lda free_head
    cmp #$FF
    bne +
; this is a rather fatal error
    ldy #$FF
    rts
; active_tail.next = free_head
  + ldy active_tail
    sta objects_1.next,y
; free_head.prev = active_tail
    tya
    ldy free_head
    sta objects_1.prev,y
; active_tail = free_head
    sty active_tail
; free_head = free_head.next
    lda objects_1.next,y
    sta free_head
; active_tail.next = $FF
    lda #$FF
    sta objects_1.next,y
; initialize active_head if necessary
    lda active_head
    cmp #$FF
    bne +
    sty active_head
  + rts
.endp

; Frees an object. Removes it from active list
; and makes it the new head of free list.
; Params:  A = offset of object to free
; Returns: Nothing
.proc free_object
    tay
; if (this_object == active_head)
    cpy active_head
    bne +
; active_head = this_object.next
    lda objects_1.next,y
    sta active_head
    jmp ++
; else
; this_object.prev.next = this_object.next
  + sty ofs
    lda objects_1.next,y
    pha
    lda objects_1.prev,y
    tay
    pla
    sta objects_1.next,y
; if this_object == active_tail)
    ldy ofs
    cpy active_tail
    beq +
; this_object.next.prev = this_object.prev
    lda objects_1.prev,y
    pha
    lda objects_1.next,y
    tay
    pla
    sta objects_1.prev,y
    ldy ofs
    jmp ++
; active_tail = this_object.prev
  + lda objects_1.prev,y
    sta active_tail
; put freed object on free object list
; this_object.next = free_head
 ++ lda free_head
    sta objects_1.next,y
; free_head = this_object
    sty free_head
    rts
.endp

; Iterates over the objects in the active list.
; Calls each object's action handler.
; You must set the action table first with
; set_objects_action_table().
.proc iterate_objects
.ifdef DEBUG_OBJECTS
    lda #0
    sta counter
.endif
    lda active_head
; while (A != $FF)
  - cmp #$FF
    beq +
.ifdef DEBUG_OBJECTS
    pha
    ldx sprite_index
    lda counter
    asl
    asl
    asl
    adc #16
    sta sprites._y,x
    lda #16
    sta sprites._x,x
    pla
    pha
    tay
    lda objects_1.kind,y
    ora #$80
    sta sprites.tile,x
    txa
    clc
    adc #15*4
    sta sprite_index
    inc counter
    pla
.endif ; DEBUG_OBJECTS

    tax
; save object.next (necessary, since this_object might get deleted)
    lda objects_1.next,x
    pha
; call action function
    lda objects_1.action,x
    jsr execute_object_action
; address next_object
    pla
    jmp -
  + rts
.endp

; Initializes object structures and queues.
; - All objects are put on the free list
.proc reset_objects
    ldy #0
    sty free_head
    clc
  - tya
    adc #sizeof object_1_state
    sta objects_1.next,y
    tay
    cmp #(OBJECTS_MAX-1)*sizeof object_1_state
    bne -
    ldy #$FF
    sty objects_1[OBJECTS_MAX-1].next
    sty active_head
    sty active_tail
    rts
.endp

; Sets the table of action handlers.
; The entries of the table must be defined using the
; TC_SLOT macro (tablecall.h).
; Params:  A, Y = pointer to table of action handlers
.proc set_objects_action_table
    sta action_table.lo
    sty action_table.hi
    rts
.endp

; Sets an object's X position.
; Params:  A, Y = new X position
;             X = object offset
.proc set_object_pos_x
    sta objects_2.pos._x.int.lo,x
    tya
    sta objects_2.pos._x.int.hi,x
;    lda #0
;    sta objects_2.pos._x.frac,x
    rts
.endp

; Gets an object's X position.
; Params:     X = object offset
; Returns: A, Y = X position
.proc get_object_pos_x
    lda objects_2.pos._x.int.lo,x
    ldy objects_2.pos._x.int.hi,x
    rts
.endp

; Sets an object's Y position.
; Params:  A, Y = new Y position
;             X = object offset
.proc set_object_pos_y
    sta objects_2.pos._y.int.lo,x
    tya
    sta objects_2.pos._y.int.hi,x
    rts
.endp

; Gets an object's Y position.
; Params:     X = object offset
; Returns: A, Y = Y position
.proc get_object_pos_y
    lda objects_2.pos._y.int.lo,x
    ldy objects_2.pos._y.int.hi,x
    rts
.endp

; Sets an object's X speed (8x8 fixed-point).
; Params:  A, Y = new X speed
;             X = object offset
.proc set_object_speed_x
    sta objects_3.speed._x.frac,x
    tya
    sta objects_3.speed._x.int,x
    rts
.endp

; Sets an object's Y speed (8x8 fixed-point).
; Params:  A, Y = new Y speed
;             X = object offset
.proc set_object_speed_y
    sta objects_3.speed._y.frac,x
    tya
    sta objects_3.speed._y.int,x
    rts
.endp

; Sets an object's X acceleration.
; Params:  A = new X acceleration
;          X = object offset
.proc set_object_accel_x
    sta objects_3.accel._x,x
    rts
.endp

; Sets an object's Y acceleration.
; Params:  A = new Y acceleration
;          X = object offset
.proc set_object_accel_y
    sta objects_3.accel._y,x
    rts
.endp

; Gets an object's screen position.
; Params:     X = object offset
; Returns: A, Y = screen position
.proc get_object_screen_pos
    lda objects_2.screen_pos._x,x
    ldy objects_2.screen_pos._y,x
    rts
.endp

.proc set_object_status
    sta objects_1.status,x
    rts
.endp

; Sets the range of an object.
; Params:  A, Y = new range
;             X = object offset
.proc set_object_range
    sta objects_1.range.width,x
    tya
    sta objects_1.range.height,x
    rts
.endp

.proc set_object_timer
    sta objects_1.timer,x
    rts
.endp

.proc decr_object_timer
    dec objects_1.timer,x
    rts
.endp

; Copies an object's position.
; Params:  X = offset of source object
;          Y = offset of target object
.proc copy_object_pos
    lda objects_2.pos._x.int.hi,x
    sta objects_2.pos._x.int.hi,y
    lda objects_2.pos._x.int.lo,x
    sta objects_2.pos._x.int.lo,y
    lda objects_2.pos._y.int.hi,x
    sta objects_2.pos._y.int.hi,y
    lda objects_2.pos._y.int.lo,x
    sta objects_2.pos._y.int.lo,y
    rts
.endp

.proc object_pos_to_screen
    ; Y axis
    lda     objects_2.pos._y.int.lo,x
    sec
    sbc     ppu.scroll_y ; scroller.world_view._y.lo
    sta     objects_2.screen_pos._y,x
    lda     objects_2.pos._y.int.hi,x
    sbc     #0 ; scroller.world_view._y.hi
    bne     @@is_offscreen
    ; X axis
    lda     objects_2.pos._x.int.lo,x
    sec
    sbc     ppu.scroll_x ; scroller.world_view._x.lo
    sta     objects_2.screen_pos._x,x
    lda     objects_2.pos._x.int.hi,x
    sbc     #0 ; scroller.world_view._x.hi
    beq     @@is_onscreen
    @@is_offscreen:
    lda     objects_1.status,x
    ora     #OBJECT_STATUS_OFFSCREEN        ; set offscreen flag
    sta     objects_1.status,x
    rts
    @@is_onscreen:
    lda     objects_1.status,x
    and     #<~OBJECT_STATUS_OFFSCREEN      ; clear offscreen flag
    sta     objects_1.status,x
    rts
.endp

.end
