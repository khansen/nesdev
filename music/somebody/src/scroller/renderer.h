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

.ifndef RENDERER_H
.define RENDERER_H

.include "common/ptr.h"
.include "common/dimension.h"

.struc renderer_state
; private
    map_offset  .byte
    map_offset2 .byte
    room_offset .byte   ; 0..63
    room_col    .byte   ; wraps at 32 (256 pixels = NES X resolution)
    room_row    .byte   ; wraps at 32 (256 pixels)
    screen_row  .byte   ; wraps at 30 (240 pixels = NES Y resolution)
    screen_table    .byte   ; keeps track of which PPU table we're writing to
    temp_row    .byte
    roomp       .ptr    ; pointer to room data
    makrop      .ptr    ; pointer to macro data
    vram_addr   .ptr
; public (stuff that must be set up by user)
    makrop_table    .ptr    ; metatile pointer table
    makro_attribs   .ptr    ; metatile attribute bits
    map         .ptr        ; room pointers
    map_dim     .dimension  ; size of area, in rooms
.ends

.endif  ; !RENDERER_H
