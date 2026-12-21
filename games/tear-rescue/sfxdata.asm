;
;    Copyright (C) 2009 Kent Hansen.
;
;    This program is free software; you can redistribute it and/or modify
;    it under the terms of the GNU General Public License as published by
;    the Free Software Foundation; either version 3 of the License, or
;    (at your option) any later version.
;
;    This program is distributed in the hope that it will be useful,
;    but WITHOUT ANY WARRANTY; without even the implied warranty of
;    MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
;    GNU General Public License for more details.
;
;    You should have received a copy of the GNU General Public License
;    along with this program.  If not, see <http://www.gnu.org/licenses/>.
;

.codeseg

.public sfx_table

sfx_table:
.dw jump_sfx
.dw explode_sfx
.dw level_up_sfx
.dw pause_sfx
.dw speedup_sfx
.dw slowdown_sfx
.dw heart_sfx
.dw error_sfx
.dw back_sfx
.dw speedbump_sfx
.dw star_sfx
.dw fake_skull_sfx
.dw letter_sfx
.dw fake_skull_miss_sfx

jump_sfx:
.db $05, %10111000, %10001100, %00000000, %00001010, 0
;.db $06, %00111000, %10001001, %11110000, %00001010
;.db $06, %00110100, %10001001, %11110000, %00001010
;.db $06, %00110010, %10001001, %11110000, %00001010, 0  ; ploink

explode_sfx:
.db $07, %10111111, %10000100, %01000000, %00001010
.db $07, %11111111, %10000100, %11101100, %00001000
.db $07, %10110110, %10000100, %01000000, %00001010
.db $07, %11110110, %10000100, %11101100, %00001000
.db $07, %10110010, %10000100, %01000000, %00001010
.db $07, %11110010, %10000100, %11101100, %00001000, 0  ; ploink

level_up_sfx:
.db $08, %01111111, %10001100, %00000000, %00001011
.db $08, %01111111, %10001100, %10101100, %00001001
.db $08, %01110110, %10001100, %00000000, %00001011
.db $08, %01110110, %10001100, %10101100, %00001001
.db $08, %01110010, %10001100, %00000000, %00001011
.db $08, %01110010, %10001100, %10101100, %00001001, 0  ; ploink

pause_sfx:
.db $04, %10110110, %00000000, %10000000, %00001000
.db $04, %10110110, %00000000, %01000000, %00001000
.db $04, %10110010, %00000000, %10000000, %00001000
.db $04, %10110010, %00000000, %01000000, %00001000, 0

speedup_sfx:
.db $4E, %00111101, %11111100, %01110000, %00001100
.db 0

slowdown_sfx:
.db $4E, %00111101, %11110100, %01110000, %00001001
.db 0

heart_sfx:
.db $08, %10110100, %11011010, %10010000, %00001000
.db $08, %10110010, %11011010, %10010000, %00001000
.db 0

error_sfx:
.db $06, %00111110, %11110100, %10000000, %00001001
.db $04, %00111110, %11110100, %00000000, %00001011
.db 0

back_sfx:
.db $06, %01111000, %10110001, %10110000, %00001000
.db $06, %01110010, %10110001, %10110000, %00001000
.db 0

speedbump_sfx:
.db $0B, %01111000, %10011100, %10010000, %00001001
.db $0B, %01110100, %10011100, %10010000, %00001001
.db $0B, %01110010, %10011100, %10010000, %00001001
.db $0B, %01110001, %10011100, %10010000, %00001001
.db 0

star_sfx:
.db $08, %01100100, %10101010, %10010000, %00001001
.db 0

fake_skull_sfx:
.db $08, %01111010, %10111010, %10010000, %00001010
.db $04, %10111010, %10100011, %11000000, %00001000
.db $08, %01110100, %10111010, %10010000, %00001010
.db $04, %10110100, %10100011, %11000000, %00001000
.db $08, %01110010, %10111010, %10010000, %00001010
.db $04, %10110010, %10100011, %11000000, %00001000
.db 0

letter_sfx:
.db $0A, %10111000, %11011010, %01010000, %00001001
.db $0A, %10110011, %11011010, %01010000, %00001001
.db $0A, %10110001, %11011010, %01010000, %00001001
.db 0

fake_skull_miss_sfx:
.db $07, %10111010, %10110101, %00011000, %00001001
.db $07, %10111010, %10110101, %00100100, %00001010
.db $07, %01110011, %10110101, %00011000, %00001001
.db $07, %01110011, %10110101, %00100100, %00001010
.db $07, %00110001, %10110101, %00011000, %00001001
.db $07, %00110001, %10110101, %00100100, %00001010
.db 0

.end
