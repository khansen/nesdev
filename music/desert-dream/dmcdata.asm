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

.include "darkdrum.inc"
.include "darkdrum2.inc"
.include "snare.inc"

.public dmc_sample_table
.public dmc_sample_table_end
dmc_sample_table:
.db $0F,$81,(sample0-$C000)/64,$50
.db $0F,$8C,(sample0+256-$C000)/64,$47
.db $0F,$80,(sample2-$C000)/64,$4F
dmc_sample_table_end:
