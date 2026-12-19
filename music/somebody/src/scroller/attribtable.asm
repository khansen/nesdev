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
; Renders attribute table part of 2D scroller.

.include "renderer.h"

.dataseg

; private variables

ram_attrib_table    .byte[128]

.align ram_attrib_table 128

Count   .byte
Temp    .byte
lookup_index    .byte
Index   .byte
Index2  .byte
Index3  .byte
Index4  .byte

.codeseg

; exported API
.public __render_attrib_table_col
.public __render_attrib_table_row

; external symbols
.extrn renderer:renderer_state
.extrn ppu_buffer:byte
.extrn ppu_buffer_offset:byte
.extrn end_ppu_string:proc
.extrn set_room_ptr:proc

; Renders one column (8 bytes) of attribute table data.

; This stuff gets a bit complex. The NES resolution is only 30 tiles high,
; while my 2D level data consists of 8x8 metatile rooms, each metatile being
; 4x4 basic tiles, meaning 32 tiles high. Instead of chopping off the bottom
; 2 tile rows of each room (the easy way), I went for a complete solution.
; The below procedure updates the attribute table data for one column of the
; attribute table's resolution, which is 2x2 tile sectors. The reason for
; using the finest resolution instead of complete 4x4 tiles (one byte of
; attribute table memory) is the desire to avoid visual "bleeding" effects.
; Since only half the attribute table byte is updated at a time, this means
; ANDing and ORing of a RAM copy of the table is in order. This is further
; complicated by the 30 vs 32 tile resolution. Consider writing a "room"
; (32x32 tiles) to VRAM: the upper 30 tile rows would go to the first
; name table, while the last 2 rows would go the second name table. The
; relation to attribute table data is that these last 2 rows are the
; FIRST two rows of the second name table, so the attribute table bits
; have to be shifted. (If this is unclear, consider what would happen if the
; NES actually had 32 rows of name table data: the final 2 rows would be
; the LAST of the table, meaning that their attribute table data would be
; contained in the UPPER 4 bits. Whereas the first 2 rows of a name table
; have their corresponding attribute data in the LOWER 4 bits.)

; Renders one column (8 bytes) of attribute table data.

.proc __render_attrib_table_col
    lda     renderer.room_offset
    sta     Index
; initial table addresses
    lda     renderer.screen_table   ; 0 or 1
    asl
    asl
    asl
    ora     #$23
    sta     renderer.vram_addr.hi   ; high address (23h or 2Bh)
    lda     renderer.screen_row
    and     #$FC
    asl
    sta     Index2            ; (screen_row/4)*8
    lda     renderer.room_col
    lsr
    lsr
    ora     Index2          ; + room_col/4
    ldy     renderer.screen_table
    beq     +
    ora     #64     ; other RAM attribute table
  + sta     Index2  ; RAM table index: (ScreenRow/4)*8 + (RoomCol/4)
    ora     #$C0    ; VRAM attribute table begins at 23C0h/2BC0h
    sta     renderer.vram_addr.lo   ; low address
; initial row indices
    lda     renderer.room_row
    lsr
    sta     Index3  ; 1st room attribute row
    lda     renderer.screen_row
    lsr
    sta     Index4  ; 1st attribute table row
;
    lda     #16     ; total # of 2x2 tile sectors to update
    sta     Count
    lda     renderer.room_col
    asl
    and     #4
    sta     lookup_index   ; bit 1 of room_col in bit 2 (even (left) or odd (right) attrib column)
    ldx     ppu_buffer_offset
  - ldy     Index
    lda     [renderer.roomp],y  ; macro #
    tay
    lda     [renderer.makro_attribs],y
    pha
; construct lookup index
    lda     Index4  ; attribute table row
    lsr             ; put bit 0 in carry (even or odd)
    lda     Index3  ; room attribute row
    and     #1
    rol             ; put bit 0 in bit 1 (even or odd) 
    ora     lookup_index    ; form 3-bit index
    tay
; do some shifting if need be
    lda     attrib_lookup_shift,y
    beq     +   ; no shift
    bmi     ++
    ; shift left (upper to lower)
    pla
    asl
    asl
    asl
    asl
    jmp     +++
    ; shift right (lower to upper)
 ++ pla
    lsr
    lsr
    lsr
    lsr
    bpl     +++
  + pla
+++ and     attrib_lookup_mask,y    ; keep only bits to set
    sta     Temp
    lda     attrib_lookup_mask_inv,y
    ldy     Index2
    and     ram_attrib_table,y      ; kill old bits
    ora     Temp                    ; set new bits
    sta     ram_attrib_table,y
    lda     Index4  ; attribute table row
    lsr
    bcc     +       ; skip if even row
    ; write byte to screen attribute table
 -- lda     renderer.vram_addr.hi
    sta     ppu_buffer,x
    inx
    lda     renderer.vram_addr.lo
    sta     ppu_buffer,x
    inx
    lda     #1  ; length = 1 byte
    sta     ppu_buffer,x
    inx
    lda     ram_attrib_table,y
    sta     ppu_buffer,x
    inx
    lda     renderer.vram_addr.lo
    clc
    adc     #8      ; next screen attribute table row offset
    sta     renderer.vram_addr.lo
    lda     Index2
    adc     #8      ; next RAM attribute table row offset
    sta     Index2
  + lda     Index3  ; room attribute row
    lsr
    bcc     +       ; skip if even
    ; next room row
    lda     Index
    adc     #7      ; room offset +8 (carry set, remember?)
    sta     Index
  + inc     Index3  ; next room attribute row
    lda     Index3
    and     #15
    sta     Index3
    bne     +
    ; room wrap
    lda     Index
    and     #7      ; row = 0
    sta     Index
    lda     renderer.map_offset2
    clc
    adc     renderer.map_dim.width
    jsr     set_room_ptr
  + inc     Index4  ; next screen attribute row
    lda     Index4
    cmp     #15
    bne     +
    ; screen wrap
    lda     renderer.vram_addr.hi
    sta     ppu_buffer,x
    inx
    lda     renderer.vram_addr.lo
    sta     ppu_buffer,x
    inx
    lda     #1
    sta     ppu_buffer,x
    inx
    ldy     Index2
    lda     ram_attrib_table,y
    sta     ppu_buffer,x
    inx
    lda     #0
    sta     Index4  ; row = 0
    lda     renderer.vram_addr.hi
    eor     #$08    ; switch to other nametable
    sta     renderer.vram_addr.hi
    lda     renderer.vram_addr.lo
    and     #7      ; row = 0
    ora     #$C0
    sta     renderer.vram_addr.lo
    lda     Index2
    and     #71      ; row = 0
    eor     #64     ; switch to other RAM attribute table
    sta     Index2
  + dec     Count
    bmi     +
    beq     ++
    jmp     -
; write final byte if necessary
 ++ lda     Index4
    lsr
    bcc     +
    ldy     Index2
    jmp     --
  + jmp     end_ppu_string
.endp

attrib_lookup_shift:
; even column (left)
.db 0   ; no shift      -- aligned
.db 1   ; shift left    -- upper ==> lower
.db -1  ; shift right   -- lower ==> upper
.db 0   ; no shift      -- aligned
; odd column (right)
.db 0   ; no shift      -- aligned
.db 1   ; shift left    -- upper ==> lower
.db -1  ; shift right   -- lower ==> upper
.db 0   ; no shift      -- aligned
; keeps only bits for attrib bits we wish to set
attrib_lookup_mask:
.db %00000011   ; upper left sector
.db %00110000   ; lower left sector
.db %00000011   ; upper left sector
.db %00110000   ; lower left sector
.db %00001100   ; upper right sector
.db %11000000   ; lower right sector
.db %00001100   ; upper right sector
.db %11000000   ; lower right sector
; keeps all bits except the bits we wish to set
attrib_lookup_mask_inv:
.db %11111100
.db %11001111
.db %11111100
.db %11001111
.db %11110011
.db %00111111
.db %11110011
.db %00111111

; Renders one row (8 bytes) of attribute table data.

.proc __render_attrib_table_row
    lda     renderer.room_offset
    sta     Index
    tya     ; 0 or 1
    asl
    asl
    asl
    ora     #$23
    sta     renderer.vram_addr.hi   ; high address (23h or 2Bh)
    lda     renderer.screen_row
    and     #$FC
    asl
    sta     Index2            ; (ScreenRow/4)*8
    lda     renderer.room_col
    lsr
    sta     Index3  ; 1st attribcol
    lsr
    ora     Index2
    cpy     #0      ; screentable = 0?
    beq     +
    ora     #64
  + sta     Index2  ; RAM table index: (ScreenRow/4)*8 + (RoomCol/4)
    ora     #$C0    ; attribute table begins at 23C0h/2BC0h
    sta     renderer.vram_addr.lo ; low address
    lda     renderer.screen_row
    lsr
    lsr     ; screen attribute row bit 0 in carry (even or odd)
    php
    lda     renderer.temp_row
    lsr     ; room attribute row bit 0 in bit 0 (even or odd)
    plp
    rol
    and     #3
    sta     lookup_index
    lda     #16     ; total # of 2x2 tile sectors to update
    sta     Count
    ldx     ppu_buffer_offset
  - ldy     Index
    lda     [renderer.roomp],y  ; macro #
    tay
    lda     [renderer.makro_attribs],y
    pha
    lda     Index3  ; attribcol
    and     #1      ; even or odd
    asl
    asl
    ora     lookup_index    ; form 3-bit index
    tay
    lda     attrib_lookup_shift,y
    beq     +   ; no shift
    bmi     ++
    ; shift left
    pla
    asl
    asl
    asl
    asl
    jmp     +++
    ; shift right
 ++ pla
    lsr
    lsr
    lsr
    lsr
    bpl     +++
  + pla
+++ and     attrib_lookup_mask,y
    sta     Temp
    lda     attrib_lookup_mask_inv,y
    ldy     Index2
    and     ram_attrib_table,y
    ora     Temp
    sta     ram_attrib_table,y
    lda     Index3
    lsr
    bcc     +
    ; write byte to screen attribute table
 -- lda     renderer.vram_addr.hi
    sta     ppu_buffer,x
    inx
    lda     renderer.vram_addr.lo
    sta     ppu_buffer,x
    inx
    lda     #1
    sta     ppu_buffer,x
    inx
    lda     ram_attrib_table,y
    sta     ppu_buffer,x
    inx
    inc     renderer.vram_addr.lo   ; next screen attribute table byte address
    inc     Index2
    inc     Index    ; next room column
  + inc     Index3
    lda     Index3
    and     #15
    sta     Index3
    bne     +
    ; room wrap
    lda     renderer.room_offset
    and     #$F8    ; column = 0
    sta     Index
    lda     renderer.vram_addr.lo
    sec
    sbc     #8      ; column = 0
    sta     renderer.vram_addr.lo
    lda     Index2
    sec
    sbc     #8      ; column = 0
    sta     Index2
    ldy     renderer.map_offset2
    iny
    tya
    jsr     set_room_ptr
  + dec     Count
    bmi     +
    beq     ++
    jmp     -
    ; write final byte if necessary
 ++ lda     Index3
    lsr
    bcc     +
    ldy     Index2
    jmp     --
  + jmp     end_ppu_string
.endp

.end
