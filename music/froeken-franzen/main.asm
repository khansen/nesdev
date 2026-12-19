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
.include <common/sprite.h>
.include <sound/sound.h>

.dataseg zeropage

toggle_mask .byte

.codeseg

.public genesis

.extrn screen_on:proc
.extrn reset_sprites:proc

.proc genesis
    jsr screen_off
    lda #0
    jsr fill_all_nametables

    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #(PPU_CTRL0_SPRITE_SIZE_8x8 | PPU_CTRL0_BG_TABLE_0000 | PPU_CTRL0_SPRITE_TABLE_1000)
    sta ppu.ctrl0
    lda #6 ; clip off
    sta ppu.ctrl1

    ldcay @@ppu_data
    jsr write_ppu_data_at

    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song

    jsr screen_on
    progbuf_load main_handler
    jmp progbuf_push

@@ppu_data:
.charmap "font.tbl"
.incbin "packnam.dat"
.db $22,$89,14
.char "FR%KEN FRANZEN"
.db $22,$C4,25
.char "ORIGINAL BY ODD NORDSTOGA"
.db $23,$05,23
.char "REMAKE BY SNOWBRO, 2009"
.db $23,$49,14
.char "MADE IN NORWAY"
.db $23,$E0,$48,$F0
.db $23,$E8,$50,$FF
.db $3F,$00,$20
.db $0F,$00,$10,$20
.db $0F,$2B,$08,$27
.db $0F,$2B,$08,$27
.db $0F,$2B,$08,$27
.db $0F,$06,$08,$27
.db $0F,$06,$08,$27
.db $0F,$06,$08,$27
.db $0F,$06,$08,$27
.db 0
.endp

.proc main_handler
    jsr reset_sprites
    lda joypad0_posedge
    and #$0F
    beq +
    sta toggle_mask
    jsr mixer_get_muted_channels
    eor toggle_mask
    jsr mixer_set_muted_channels
  + progbuf_load main_handler
    jmp progbuf_push
.endp

.proc noop
    rts
.endp

.end
