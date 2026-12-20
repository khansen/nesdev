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
    lda #$D
;    sta sound_status
    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song
    jsr screen_on
    progbuf_load world_main
    jmp progbuf_push

.charmap "song.tbl"
@@ppu_data:
.db $20,$86,20
.char "SAVE ALL YOUR KISSES"
.db $20,$C4,23
.char "FOR THE OLE RUBBER DUCK"
.db $21,$47,18
.char "A MERRY MASH UP OF"
.db $21,$C4,23
.char "DUCK TALES AMAZON THEME"
.db $22,$42,27
.char "SAVE ALL YOUR KISSES FOR ME"
.db $22,$C3,25
.char "TIE A YELLOW RIBBON ROUND"
.db $23,$08,16
.char "THE OLE OAK TREE"
.db 0

@@palette:
.db $06,$08,$18,$39
.db $06,$06,$16,$36
.db $06,$0F,$21,$30
.db $06,$08,$18,$28
.db $06,$11,$21,$31
.db $06,$08,$18,$28
.db $06,$08,$18,$28
.db $06,$08,$18,$28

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
