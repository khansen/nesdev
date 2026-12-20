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

.include "song-header.h"

.codeseg

.public song_table
.extrn song_song:label
.ifdef SONGTABLE_PART_TWO
.extrn song2_song:label
.endif

.ifdef SONGTABLE_HAS_DMC
.extrn dmc_sample_table:label
.extrn dmc_sample_table_end:label
; validate_dmc.py checks that this span contains 1..64 complete records.
SAMPLE_TABLE .equ dmc_sample_table
SAMPLE_COUNT .equ (dmc_sample_table_end - dmc_sample_table) / 4
.else
SAMPLE_TABLE .equ 0
SAMPLE_COUNT .equ 0
.endif

; Song IDs start at 1. Keep the null pointer in slot zero.
song_table:
.dw 0
.dw part1
.ifdef SONGTABLE_PART_TWO
.dw part2
.endif

part1:
    emit_song_header song_song, SAMPLE_TABLE, 0, SONG_FLAGS, SAMPLE_COUNT
.ifdef SONGTABLE_PART_TWO
part2:
    emit_song_header song2_song, SAMPLE_TABLE, 0, SONG_FLAGS, SAMPLE_COUNT
.endif

.end
