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

.public song_table
.ifdef SONGTABLE_DMC_PLACEHOLDER
.public dmc_sample_table
.endif

.extrn song_song:label
.ifdef SONGTABLE_PART_TWO
.extrn song2_song:label
.endif

; Song IDs start at 1. Keep the null pointer in slot zero.
song_table:
.dw 0
.dw song_song
.ifdef SONGTABLE_PART_TWO
.dw song2_song
.endif

; Timing-only fifth tracks link dmc.o but have no sample records.
.ifdef SONGTABLE_DMC_PLACEHOLDER
dmc_sample_table:
.endif

.end
