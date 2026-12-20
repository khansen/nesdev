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

sample0:
.incbin "bassdrum.bin"
; Byte 257 previously came from the snare. Align its independent copy.
.db $FF
.public sample0_end
sample0_end:
.rept 63
    .db 0
.endm
sample1:
.incbin "snare.bin"
; Preserve the trailing $00 byte read by the 513-byte nominal fetch of sample1
.db $00

.public dmc_sample_table
.public dmc_sample_table_end

; Values written to $4010..$4013.
dmc_sample_table:
.db $0F,$00,(sample0-$C000)/64,$10     ; bassdrum (257 bytes from $FC00)
.db $0F,$00,(sample1-$C000)/64,$20     ; snare (513 bytes from $FD40)
dmc_sample_table_end:

.end
