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

.ifndef SCROLLER_H
.define SCROLLER_H

.include "common/point.h"
.include "common/ptr.h"

.struc scroller_state
    event_queue .byte[3]    ; name/attrib.table update requests are posted here
    queue_size  .byte       ; # of unprocessed events in queue
    scroll_y    .byte       ; 0..239
    world_view  .point16    ; absolute (X,Y) coordinates of upper left corner of screen
    page_cb     .ptr        ; page wrap callback
.ends

.endif  ; !SCROLLER_H
