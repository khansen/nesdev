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
; Top-level scrolling functions.
; Can scroll left/right/up/down.
; Generates events that tell the renderer (see renderer.asm) when nametable/
; attribute tables need updating.
; Also generates events when reaching a new "page" (256 pixels) in X/Y
; direction. That's an appropriate time to load/discard game objects.
; Call set_scroll_page_cb() to set the callback function to be called.

; The renderer should be initialized before attempting to use the scroller;
; e.g. you should call set_renderer_map(), set_renderer_metatiles() and
; set_renderer_metatile_attribs().
; Then call reset_scroller() to initialize the scroller.
; When you're done calling scroll_* for a frame, you must call
; process_scroll_event() to ensure that necessary rendering is performed.
; Finally, you must call scroller_ppu_sync() so that the proper values
; will be written to the PPU hardware scroll registers during next NMI.

.include "scroller.h"
.include "renderer.h"
.include "common/ppu.h"

NAMETABLE_RENDER_RIGHT      .equ    %00000001
NAMETABLE_RENDER_LEFT       .equ    %00000010
NAMETABLE_RENDER_DOWN       .equ    %00000100
NAMETABLE_RENDER_UP         .equ    %00001000
ATTRIBTABLE_RENDER_RIGHT    .equ    %00010000
ATTRIBTABLE_RENDER_LEFT     .equ    %00100000
ATTRIBTABLE_RENDER_DOWN     .equ    %01000000
ATTRIBTABLE_RENDER_UP       .equ    %10000000

.dataseg zeropage

.public scroller    .scroller_state

.codeseg

; exported API
.public reset_scroller
.public set_scroll_page_cb
.public scroll_right
.public scroll_left
.public scroll_down
.public scroll_up
.public process_scroll_event
.public scroller_ppu_sync
.public get_scroller_pos_x
.public get_scroller_pos_y

.extrn reset_renderer:proc
.extrn render_right:proc
.extrn render_left:proc
.extrn render_down:proc
.extrn render_up:proc

.extrn ppu:ppu_state
.extrn renderer:renderer_state

; Attempts to scroll the display one pixel right.
; Out: CF=0 if scroll was performed, 1 otherwise

.proc scroll_right
    lda     scroller.world_view._x.lo
    bne     +
    ; at a room border
    ; check if allowed to scroll any further
    ldy     scroller.world_view._x.hi
    iny
    cpy     renderer.map_dim.width
    bcc     +
    ; reached end of map, no scroll 4 u (CF=1)
    rts
  + inc     scroller.world_view._x.lo
    lda     scroller.world_view._x.lo
    bne     +
    ; horizontal page wrap
    inc     scroller.world_view._x.hi
    lda     scroller.world_view._x.hi
    ldy     #0
    jsr     call_page_cb
    lda     scroller.world_view._x.lo
  + and     #7
    beq     +       ; time to update nametable?
    clc     ; scroll OK
    rts
  + ldy     scroller.queue_size
    lda     #NAMETABLE_RENDER_RIGHT  ; request update
    sta     scroller.event_queue,y
    ; check if necessary to update attribute table
    lda     scroller.world_view._x.lo
    and     #8
    beq     +
    lda     #(NAMETABLE_RENDER_RIGHT | ATTRIBTABLE_RENDER_RIGHT)  ; request update
    sta     scroller.event_queue,y
  + inc     scroller.queue_size
    clc     ; scroll OK
    rts
.endp

; Attempts to scroll the display one pixel right.
; Out: CF=0 if scroll was performed, 1 otherwise

.proc scroll_left
    lda     scroller.world_view._x.lo
    bne     +
    ; horizontal page wrap - check if allowed to scroll any further
    ldy     scroller.world_view._x.hi
    bne     ++  ; continue if not at page 0
    ; reached beginning of map, no scroll 4 u
    sec
    rts
 ++ dec     scroller.world_view._x.hi
    lda     scroller.world_view._x.hi
    ldy     #1
    jsr     call_page_cb
    lda     scroller.world_view._x.lo
  + dec     scroller.world_view._x.lo
    and     #7
    beq     +       ; time to update nametable?
    clc
    rts
  + ldy     scroller.queue_size
    lda     #NAMETABLE_RENDER_LEFT  ; request update
    sta     scroller.event_queue,y
    ; check if necessary to update attribute table
    lda     scroller.world_view._x.lo
    and     #8
    bne     +
    lda     #(NAMETABLE_RENDER_LEFT | ATTRIBTABLE_RENDER_LEFT) ; request update
    sta     scroller.event_queue,y
  + inc     scroller.queue_size
    clc
    rts
.endp

; Attempts to scroll the display one pixel down.
; Out: CF=0 if scroll was performed, 1 otherwise

.proc scroll_down
    lda     scroller.world_view._y.lo
    cmp     #16
    bne     +
    ; check if allowed to scroll any further
    ldy     scroller.world_view._y.hi
    iny
    cpy     renderer.map_dim.height
    bcc     +
    ; reached end of map, no scroll 4 u
    rts
  + inc     scroller.scroll_y
    lda     scroller.scroll_y
    cmp     #240
    bne     +
    ; screen wrap
    lda     #0
    sta     scroller.scroll_y
    lda     ppu.ctrl0
    eor     #$02    ; switch to other nametable
    sta     ppu.ctrl0
  + inc     scroller.world_view._y.lo
    lda     scroller.world_view._y.lo
    bne     +
    ; vertical page wrap
    inc     scroller.world_view._y.hi
    lda     scroller.world_view._y.hi
    ldy     #2
    jsr     call_page_cb
    ;
    lda     scroller.world_view._y.lo
  + and     #7
    beq     +       ; time to update nametable?
    clc
    rts
  + ldy     scroller.queue_size
    lda     #NAMETABLE_RENDER_DOWN  ; request update
    sta     scroller.event_queue,y
    ; check if necessary to update attribute table
    lda     scroller.world_view._y.lo
    and     #8
    beq     +
    lda     #(NAMETABLE_RENDER_DOWN | ATTRIBTABLE_RENDER_DOWN) ; request update
    sta     scroller.event_queue,y
  + inc     scroller.queue_size
    clc
    rts
.endp

; Attempts to scroll the display one pixel up.
; Out: CF=0 if scroll was performed, 1 otherwise

.proc scroll_up
    lda     scroller.world_view._y.lo
    bne     +
    ; vertical page wrap - check if allowed to scroll any further
    lda     scroller.world_view._y.hi
    bne     ++
    ; reached beginning of map, no scroll 4 u
    sec
    rts
 ++
    dec     scroller.world_view._y.hi
    lda     scroller.world_view._y.hi
    ldy     #3
    jsr     call_page_cb
    lda     scroller.world_view._y.lo
  + dec     scroller.world_view._y.lo
    ldy     scroller.scroll_y
    bne     +
    ; screen wrap
    ldy     #240
    sty     scroller.scroll_y
    pha
    lda     ppu.ctrl0
    eor     #$02    ; switch to other nametable
    sta     ppu.ctrl0
    pla
  + dec     scroller.scroll_y
    and     #7
    beq     +       ; time to update nametable?
    clc
    rts
  + ldy     scroller.queue_size
    lda     #NAMETABLE_RENDER_UP  ; request update
    sta     scroller.event_queue,y
    ; check if necessary to update attribute table
    lda     scroller.world_view._y.lo
    and     #8
    bne     +
    lda     #(NAMETABLE_RENDER_UP | ATTRIBTABLE_RENDER_UP)  ; request update
    sta     scroller.event_queue,y
  + inc     scroller.queue_size
    clc
    rts
.endp

; Processes scroller event queue.
; You typically want to call this function from your main loop once every frame.

.proc process_scroll_event
    lda     scroller.queue_size
    beq     @@exit
    ldy     scroller.event_queue    ; get top item
    ; dequeue
    lda     scroller.event_queue+1
    sta     scroller.event_queue
    lda     scroller.event_queue+2
    sta     scroller.event_queue+1
    lda     #0
    sta     scroller.event_queue+2
    dec     scroller.queue_size
    ; process request
    tya
    lsr
    bcc     +
    lsr : lsr : lsr : lsr
    jmp     render_right
  + lsr
    bcc     +
    lsr : lsr : lsr : lsr
    jmp     render_left
  + lsr
    bcc     +
    lsr : lsr : lsr : lsr
    jmp     render_down
  + lsr : lsr : lsr : lsr : lsr
    jmp     render_up
    @@exit:
    rts
.endp

; Resets the scroller state.
; Params:   A = starting map pos X
;           Y = starting map pos Y

.proc reset_scroller
    sta scroller.world_view._x.hi
    sty scroller.world_view._y.hi
    jsr reset_renderer
    ldx #0
    stx scroller.world_view._x.lo
    stx scroller.world_view._y.lo
    stx scroller.scroll_y
    stx scroller.queue_size
    stx scroller.event_queue+0
    stx scroller.event_queue+1
    stx scroller.event_queue+2
    rts
.endp

; Sets the page wrap callback.
; When the callback is called, Y will contain the direction that the
; wrap occurred in (0=right, 1=left, 2=down, 3=up), and A contains
; the page number.
; Params:  A, Y = callback pointer
; Returns: Nothing
.proc set_scroll_page_cb
    sta scroller.page_cb.lo
    sty scroller.page_cb.hi
    rts
.endp


.proc call_page_cb
    jmp [scroller.page_cb]
.endp

; Syncs the PPU hardware scroll registers according to current state of the
; scroller.
.proc scroller_ppu_sync
    lda scroller.world_view._x.lo
    sta ppu.scroll_x
    lda scroller.scroll_y
    sta ppu.scroll_y
    rts
.endp

.proc get_scroller_pos_x
    lda scroller.world_view._x.lo
    ldy scroller.world_view._x.lo
    rts
.endp

.proc get_scroller_pos_y
    lda scroller.world_view._y.lo
    ldy scroller.world_view._y.lo
    rts
.endp
