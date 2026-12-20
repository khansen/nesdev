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
; 2D scroller top-level rendering functions.
; The fundamental input to the renderer is a static representation of a
; 2D world. It is the renderer's job to render this world in real-time
; (e.g. as a consequence of the player moving right)
; by pushing the appropriate data to the PPU.

; The static 2D world data (that you must provide) has the following parts:
; 1. The "map". A 2D array of room pointers.
; 2. The "rooms". Each room is 8x8 bytes. Each byte is a tile "macro" index.
; 3. The "macros". Each macro is 4x4 bytes. Each byte is an actual PPU tile index.
; 4. The "macro attribute table". One byte per macro. Each byte is the PPU
; attribute table data (palette indices for each 2x2 tile section) to use
; for the macro.

; Hence, each room describes 256x256 pixels. For example, a 2x2 map would
; contain data for 2x2 rooms, and the "physical" size of the 2D world would
; be 512x512 pixels.

; Accordingly, you must initialize the following fields of the
; renderer state:
; - map: Pointer to array of room pointers
; - map_dim: Size of map (in rooms)
; - makrop_table: Pointer to array of 4x4 metatile tile indices
; - makro_attribs: Pointer to array of attribute data

; Once the renderer has been set up, you usually you want to use
; the scroller (see scroller.asm) rather than the renderer directly;
; the scroller provides per-pixel scrolling and calls the renderer
; whenever it's time to render more nametable or attribute data.

.include "renderer.h"

.dataseg zeropage

.public renderer .renderer_state

.codeseg

; exported API
.public set_renderer_data
.public set_renderer_map
.public set_renderer_metatiles
.public set_renderer_metatile_attribs
.public reset_renderer

.public render_right
.public render_left
.public render_down
.public render_up
.public render_screen
.public render_col
.public render_meta_col
.public set_room_ptr
.public calc_map_offset

.extrn __render_name_table_col:proc
.extrn __render_name_table_row:proc
.extrn __render_attrib_table_col:proc
.extrn __render_attrib_table_row:proc

.extrn ppu_buffer:byte
.extrn ppu_buffer_index:byte
.extrn end_ppu_string:proc
.extrn flush_ppu_buffer:proc

; Calculates room data offset from column and row.
; ofs = ((row/4)*8) + (col/4)
; Params:  None
; Returns: New offset

.proc update_room_offset
    lda     renderer.room_col
    lsr
    lsr
    sta     renderer.room_offset
    lda     renderer.room_row
    and     #$FC
    asl
    ora     renderer.room_offset
    sta     renderer.room_offset
    rts
.endp

; Sets room pointer.
; Params:  A = map offset
; Returns: Nothing

.proc set_room_ptr
    asl
    tay
    lda     [renderer.map],y
    sta     renderer.roomp.lo
    iny
    lda     [renderer.map],y
    sta     renderer.roomp.hi
    rts
.endp

; Renders one column "on the right", and moves
; the renderer one step in that direction.
; Params:  CF=1 means render attribute table too
; Returns: Nothing

.proc render_right
    php
    ldy     renderer.map_offset
    iny
    sty     renderer.map_offset2
    tya
    jsr     set_room_ptr
    jsr     update_room_offset
    jsr     __render_name_table_col
    plp
    bcc     +
; render attribute table too
    lda     renderer.map_offset2
    jsr     set_room_ptr
    jsr     __render_attrib_table_col
  + inc     renderer.room_col          ; advance to next column
    lda     renderer.room_col
    and     #31     ; check for wrap
    sta     renderer.room_col
    bne     +
    inc     renderer.map_offset
  + rts
.endp

; Renders one column "on the left", and moves
; the renderer one step in that direction.
; Params:  CF=1 means render attribute table too
; Returns: Nothing

.proc render_left
    php
    dec     renderer.room_col
    lda     renderer.room_col
    and     #31
    sta     renderer.room_col
    eor     #31     ; check for wrap
    bne     +
    ; horizontal room wrap
    dec     renderer.map_offset
  + lda     renderer.map_offset
    sta     renderer.map_offset2
    jsr     set_room_ptr
    jsr     update_room_offset
    jsr     __render_name_table_col
    plp
    bcc     +
; render attribute table too
    lda     renderer.map_offset2
    jsr     set_room_ptr
    jsr     __render_attrib_table_col
  + rts
.endp

; Renders one row "downwards", and moves the renderer one step in
; that direction.
; More involved than left/right since nametable is only 30 tiles high,
; while level "rooms" are 32 tiles high.
; Params:  CF=1 means render attribute table too
; Returns: Nothing

.proc render_down
    php
; calculate starting map offset
    ldy     renderer.map_offset
    lda     renderer.room_row
    cmp     #2
    bcc     +
    tya
    clc
    adc     renderer.map_dim.width
    tay
  + sty     renderer.map_offset2
; set starting room data
    tya
    jsr     set_room_ptr
; calculate room row and offset
    lda     renderer.room_col
    lsr
    lsr
    sta     renderer.room_offset
    lda     renderer.room_row
    clc
    adc     #30
    cmp     #32
    bcc     +
    sbc     #32
  + sta     renderer.temp_row   ; actual row to render: (room_row + 30) & 32
    and     #$FC
    asl
    ora     renderer.room_offset
    sta     renderer.room_offset
; render row
    lda     renderer.screen_table
    eor     #1
    tay
    jsr     __render_name_table_row
;
    plp
    bcc     +
; render attribute table too
    lda     renderer.map_offset2
    jsr     set_room_ptr
    lda     renderer.screen_table
    eor     #1
    tay
    jsr     __render_attrib_table_row
; advance to next row
  + inc     renderer.room_row
    lda     renderer.room_row
    and     #31
    sta     renderer.room_row
    bne     +
    ; vertical room wrap
    lda     renderer.map_offset
    clc
    adc     renderer.map_dim.width
    sta     renderer.map_offset
  + inc     renderer.screen_row
    lda     renderer.screen_row
    cmp     #30
    bne     +
    lda     #0
    sta     renderer.screen_row
    lda     renderer.screen_table
    eor     #1
    sta     renderer.screen_table
  + rts
.endp

; Renders one row "upwards", and moves the renderer one step in
; that direction.
; Params:  CF=1 means render attribute table too
; Returns: Nothing

.proc render_up
    php
    ; check for wrap
    lda     renderer.room_row
    bne     +
    ; vertical room wrap
    lda     renderer.map_offset
    sec
    sbc     renderer.map_dim.width
    sta     renderer.map_offset
    lda     #32
    sta     renderer.room_row
  + dec     renderer.room_row
;
    lda     renderer.map_offset
    sta     renderer.map_offset2
    jsr     set_room_ptr
    jsr     update_room_offset
;
    lda     renderer.screen_row
    bne     +
    ; vertical screen wrap
    lda     renderer.screen_table
    eor     #1
    sta     renderer.screen_table
    lda     #30
    sta     renderer.screen_row
  + dec     renderer.screen_row
;
    lda     renderer.room_row
    sta     renderer.temp_row
    ldy     renderer.screen_table
    jsr     __render_name_table_row
;
    plp
    bcc     +
; render attribute table too
    lda     renderer.map_offset2
    jsr     set_room_ptr
    ldy     renderer.screen_table
    jsr     __render_attrib_table_row
  + rts
.endp

; Renders entire screen.
; Params:  None
; Returns: Nothing

.proc render_screen
    jsr     render_half_screen
    jsr     render_half_screen
    rts
.endp

; Renders half the screen.

.proc render_half_screen
.rept 4
    jsr     render_meta_col
.endm
    rts
.endp

; Renders one metatile column (4 8x8 tile columns).

.proc render_meta_col
    lda     #4
  - pha
    jsr     render_col
    pla
    sec
    sbc     #1
    bne     -
    rts
.endp

; Renders one column.

.proc render_col
    lda     renderer.room_col
    lsr     ; render attribute table if odd column
    jsr     render_right
    jsr     flush_ppu_buffer
    rts
.endp

; Resets the renderer.
; Before the renderer can be used, you also have to initialize
; the following fields of the renderer state: makrop_table,
; makro_attribs, map and map_dim.
; Params:   A = starting map X pos
;           Y = starting map Y pos
; Returns:  Nothing

.proc reset_renderer
    jsr calc_map_offset
    sta renderer.map_offset
    dec renderer.map_offset
    lda #1
    sta renderer.room_col
    lda #0
    sta renderer.screen_table
    sta renderer.room_row
    sta renderer.screen_row
    sta renderer.room_offset
    rts
.endp

; Calculates map offset given a pair of (X, Y) coordinates: Y * mapwidth + X
; Params:   A = X coordinate
;           Y = Y coordinate
; Returns:  The absolute map offset

.proc calc_map_offset
    clc
  - dey
    bmi +
    adc renderer.map_dim.width
    bne -
  + rts
.endp

; Sets the map data that the render should use.
; The first two bytes are the dimensions of the map.
; After that follows the room pointers.
; Params:   A, Y = pointer to map
; Returns:  Nothing

.proc set_renderer_map
    sta renderer.map.lo
    sty renderer.map.hi
    ldy #0
    lda [renderer.map],y
    sta renderer.map_dim.width
    inc renderer.map.lo
    bne +
    inc renderer.map.hi
  + lda [renderer.map],y
    sta renderer.map_dim.height
    inc renderer.map.lo
    bne +
    inc renderer.map.hi
  + rts
.endp

.proc set_renderer_metatiles
    sta renderer.makrop_table.lo
    sty renderer.makrop_table.hi
    rts
.endp

.proc set_renderer_metatile_attribs
    sta renderer.makro_attribs.lo
    sty renderer.makro_attribs.hi
    rts
.endp

; Sets all the renderer data in one go.
; Params:  A, Y = pointer to renderer data "header"

.proc set_renderer_data
    ; use map as temp pointer
    sta renderer.map.lo
    sty renderer.map.hi
    ldy #0
    ; map
    lda [renderer.map],y
    pha
    iny
    lda [renderer.map],y
    pha
    iny
    ; metatiles
    lda [renderer.map],y
    pha
    iny
    lda [renderer.map],y
    pha
    iny
    ; metatile_attribs
    lda [renderer.map],y
    pha
    iny
    lda [renderer.map],y
    tay
    pla
    jsr set_renderer_metatile_attribs
    pla
    tay
    pla
    jsr set_renderer_metatiles
    pla
    tay
    pla
    jsr set_renderer_map
    rts
.endp

.end
