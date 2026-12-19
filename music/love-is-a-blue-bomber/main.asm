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
.include <common/joypad.h>
.include <common/ppu.h>
.include <common/ppubuffer.h>
.include <common/ldc.h>
.include <common/ptr.h>
.include <sound/sound.h>

.dataseg

.codeseg

.public genesis

.extrn write_ppu_data_at:proc
.extrn screen_on:proc
.extrn set_palette:proc
.extrn write_palette:proc
.extrn reset_sprites:proc

.proc genesis
    jsr screen_off
    lda #0
    jsr fill_all_nametables
    ldcay @@ppu_data
    jsr write_ppu_data_at
    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #(PPU_CTRL0_SPRITE_SIZE_8x16 | PPU_CTRL0_BG_TABLE_0000 | PPU_CTRL0_SPRITE_TABLE_1000)
    sta ppu.ctrl0
    lda #6 ; clip off
    sta ppu.ctrl1
    ldcay @@palette
    jsr set_palette
    jsr write_palette
    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song
    jsr screen_on
    progbuf_load world_main
    jmp progbuf_push

@@ppu_data:
.charmap "song.tbl"
.db $20,$C5,21
.char "LOVE IS A BLUE BOMBER"
.db $21,$0A,12
.char "(AND A WHIP)"

.db $21,$86,18
.char "BASED ON THE SONGS"
.db $21,$C8,15
.char "- HEART OF FIRE" ; https://www.youtube.com/watch?v=eHA6aH0_oOA
.db $22,$08,14
.char "- LOVE IS BLUE" ; https://www.youtube.com/watch?v=rjsNNcsUNzE
.db $22,$48,8
.char "- MICKUS" ; https://www.youtube.com/watch?v=51GM-LhW48Q

.db $23,$07,18
.char "REMIXED IN NORWAY."

.db 0

@@palette:
.db $11,$08,$18,$39
.db $11,$06,$16,$36
.db $11,$0F,$21,$30
.db $11,$08,$18,$28
.db $11,$11,$21,$31
.db $11,$08,$18,$28
.db $11,$08,$18,$28
.db $11,$08,$18,$28

.endp

.proc world_main
    jsr reset_sprites
    progbuf_load world_main
    jmp progbuf_push
.endp

.proc noop
    rts
.endp

.end
