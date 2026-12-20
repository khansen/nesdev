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
; Renders name table part of 2D scroller.
; These functions perform the low-level parts of rendering, and you
; shouldn't have to call them directly; see renderer.asm or scroller.asm.

.include "renderer.h"

.dataseg

; Temp variables
tiles_left      .byte
tile_count      .byte
room_offset     .byte
macro_offset    .byte

.codeseg

.public __render_name_table_col
.public __render_name_table_row

.extrn renderer:renderer_state
.extrn ppu_buffer:byte
.extrn ppu_buffer_offset:byte
.extrn end_ppu_string:proc
.extrn set_room_ptr:proc

.macro set_macro_ptr
    asl
    tay
    lda     [renderer.makrop_table],y
    sta     renderer.makrop.lo
    iny
    lda     [renderer.makrop_table],y
    sta     renderer.makrop.hi
.endm

; Renders one column (30 tiles) of level data to PPU buffer.

.proc __render_name_table_col
    lda     renderer.room_offset
    sta     room_offset
; calculate starting name table address: 2(0|8)00 + row*32 + col
    lda     #1
    sta     renderer.vram_addr.hi
    lda     renderer.screen_row
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    ora     renderer.room_col
    sta     renderer.vram_addr.lo
    lda     renderer.screen_table   ; 0 ($2000) or 1 ($2800)
    asl
    asl
    asl
    ora     renderer.vram_addr.hi
    sta     renderer.vram_addr.hi
; calculate # of tiles to write to 1st and 2nd nametable
    lda     #30     ; total number of tiles to write
    sec
    sbc     renderer.screen_row
    sta     tile_count  ; number of tiles to write on first name table
    lda     renderer.screen_row
    sta     tiles_left  ; on second
; calculate initial macro offset
    lda     renderer.room_row
    and     #3
    asl
    asl
    sta     macro_offset
    lda     renderer.vram_addr.lo
    and     #3
    ora     macro_offset
    sta     macro_offset
;
    ldx     ppu_buffer_offset
    @@render_one_strip:
    ; 3 first bytes of PPU buffer string: VRAM address and count
    lda     renderer.vram_addr.hi
    sta     ppu_buffer,x   ; high nametable address
    inx
    lda     renderer.vram_addr.lo
    sta     ppu_buffer,x   ; low nametable address
    inx
    lda     tile_count
    ora     #$80            ; VRAM addr inc = 32
    sta     ppu_buffer,x   ; # of bytes to write vertically
    inx
    @@render_one_macro:
    ldy     room_offset
    lda     [renderer.roomp],y   ; macro #
    set_macro_ptr
    ldy     macro_offset
    @@render_one_tile:
    lda     [renderer.makrop],y ; tile #
    sta     ppu_buffer,x
    inx
    tya
    adc     #4      ; next macro row
    tay
    and     #12
    bne     @@no_macro_wrap
    ; macro wrap
    tya
    and     #3      ; row = 0
    sta     macro_offset
    lda     room_offset
    adc     #8      ; next room row
    sta     room_offset
    cmp     #64
    bcc     @@no_room_wrap
    ; room wrap
    sbc     #64
    sta     room_offset
    lda     renderer.map_offset2
    clc
    adc     renderer.map_dim.width
    jsr     set_room_ptr
    @@no_room_wrap:
    ldy     macro_offset
    dec     tile_count
    beq     @@strip_done
    bne     @@render_one_macro
    @@no_macro_wrap:
    dec     tile_count
    bne     @@render_one_tile
    @@strip_done:
; done rendering strip
    sty     macro_offset
    lda     tiles_left
    beq     @@column_done   ; exit if no more bytes to write
; prepare to write second strip
    sta     tile_count
    lda     #0
    sta     tiles_left
    lda     renderer.vram_addr.hi
    and     #$28
    eor     #$08    ; switch to other nametable
    sta     renderer.vram_addr.hi
    lda     renderer.vram_addr.lo
    and     #$1F    ; row = 0
    sta     renderer.vram_addr.lo
    jmp     @@render_one_strip
    @@column_done:
    jmp     end_ppu_string
.endp

; Renders one row (32 tiles) of level data to PPU buffer.

.proc __render_name_table_row
    lda     renderer.room_offset
    sta     room_offset
; calculate starting VRAM address: 2(0|8)00 + row*32 + col
    lda     #1
    sta     renderer.vram_addr.hi
    lda     renderer.screen_row
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    asl
    rol     renderer.vram_addr.hi
    ora     renderer.room_col
    sta     renderer.vram_addr.lo
    tya
    asl
    asl
    asl
    ora     renderer.vram_addr.hi
    sta     renderer.vram_addr.hi
; calculates # of tiles to write to 1st and 2nd nametable
    lda     #32     ; total # of bytes to write
    sec
    sbc     renderer.room_col
    sta     tile_count  ; # of bytes to write on 1st pass
    lda     renderer.room_col
    sta     tiles_left  ; on 2nd
;
    ldx     ppu_buffer_offset
    @@render_one_strip:
    lda     renderer.vram_addr.hi
    sta     ppu_buffer,x   ; high nametable address
    inx
    lda     renderer.vram_addr.lo
    sta     ppu_buffer,x   ; low nametable address
    inx
    lda     tile_count
    sta     ppu_buffer,x   ; # of bytes to write
    inx
    lda     renderer.temp_row
    and     #3
    asl
    asl
    sta     macro_offset
    lda     renderer.vram_addr.lo
    and     #3
    ora     macro_offset
    sta     macro_offset
    @@render_one_macro:
    ldy     room_offset
    lda     [renderer.roomp],y   ; macro #
    set_macro_ptr
    ldy     macro_offset
    @@render_one_tile:
    lda     [renderer.makrop],y
    sta     ppu_buffer,x
    inx
    dec     tile_count
    beq     @@strip_done
    iny
    tya
    and     #3
    bne     @@render_one_tile
    ; macro wrap
    inc     room_offset
    lda     macro_offset
    and     #12     ; macro column = 0
    sta     macro_offset
    bpl     @@render_one_macro      ; branch always
    @@strip_done:
    lda     tiles_left
    beq     @@row_done   ; exit if no more bytes to write
; prepare to write strip to other nametable
    sta     tile_count
    lda     #0
    sta     tiles_left  ; so we don't get here the next time
    ; do address wraparound
    lda     renderer.vram_addr.lo
    and     #$E0    ; column = 0
    sta     renderer.vram_addr.lo
    lda     room_offset
    and     #$F8    ; column = 0
    sta     room_offset
    ; setup pointer to next room
    ldy     renderer.map_offset2
    iny
    tya
    jsr     set_room_ptr
    jmp     @@render_one_strip
;
    @@row_done:
    jmp     end_ppu_string
.endp

.end
