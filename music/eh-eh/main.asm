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

.include <common/progbuf.h>
.include <common/ppu.h>
.include <common/joypad.h>
.include <common/ldc.h>
.include <sound/sound.h>

.codeseg

.public genesis

.extrn fill_all_nametables:proc
.extrn write_ppu_data_at:proc
.extrn screen_off:proc
.extrn screen_on:proc

.proc genesis
    jsr screen_off
    lda #0
    jsr fill_all_nametables
    ldcay @@ppu_data
    jsr write_ppu_data_at
    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song
    jsr screen_on
    progbuf_load main_cycle
    jmp progbuf_push
@@ppu_data:
.charmap "font.tbl"
;.incbin "packnam.dat"
.db $20,$49,14
.char "HAPPY!  HAPPY!"
.db $20,$89,14
.char "SO VERY HAPPY!"

.incbin "packnam.dat"

.db $22,$CD,6
.char "EH, EH"
.db $22,$E6,21
.char "ORIGINAL BY LADY GAGA"
.db $23,$25,23
.char "REMAKE BY SNOWBRO, 2009"
.db $23,$49,14
.char "MADE IN NORWAY"
.db $23,$E0,$48,$F0
.db $23,$E8,$50,$FF
.db $3F,$00,$20
.db $21,$0F,$00,$20
.db $21,$0F,$00,$20
.db $21,$0F,$00,$20
.db $21,$0F,$00,$20
.db $21,$0F,$00,$20
.db $21,$0F,$00,$20
.db $21,$0F,$00,$20
.db $21,$0F,$00,$20
.db 0
.endp

.proc noop
    rts
.endp

.proc main_cycle
    lda joypad0_posedge
    beq +
    jsr mixer_get_muted_channels
    eor joypad0_posedge
    and #$0F
    jsr mixer_set_muted_channels
  + progbuf_load main_cycle
    jmp progbuf_push
.endp

.end
