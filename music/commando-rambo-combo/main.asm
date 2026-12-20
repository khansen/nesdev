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
;    lda #$13
;    lda #$1E
;    lda #0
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
; RAMBO logo
.db $21,$06,20
.db $01,$02,$03,$04,$05,$06,$07,$08,$09,$0A,$0B,$0C,$0D,$0E,$0F,$10,$11,$12,$13,$14
.db $21,$26,20
.db $15,$16,$17,$18,$19,$1A,$1B,$1C,$1D,$1E,$1F,$20,$21,$22,$23,$24,$25,$26,$27,$28
.db $21,$46,20
.db $29,$2A,$2B,$2C,$2D,$2E,$2F,$30,$31,$32,$33,$34,$35,$36,$37,$38,$39,$3A,$3B,$3C
.db $21,$66,20
.db $3D,$3E,$3F,$40,$41,$42,$43,$44,$45,$46,$47,$48,$49,$4A,$4B,$4C,$4D,$4E,$4F,$50
.db $21,$86,20
.db $51,$52,$53,$54,$55,$56,$57,$58,$59,$5A,$5B,$5C,$5D,$5E,$5F,$60,$61,$62,$63,$64

.db $20,$6A,12
.char "MUSIC FOR AN"
.db $20,$A8,17
.char "IMAGINARY GAME..."

.db $21,$EA,12
.char "NOW PLAYING:"
.db $22,$24,24
.char "COMBO (COMMANDO + RAMBO)"

.db $22,$87,17
.char "ORIGINAL SONGS BY"
.db $22,$C4,23
.char "J.GOLDSMITH   R.HUBBARD"

.db $23,$47,17
.char "REMIXED IN NORWAY"

.db $23,$E0,$48,$05
.db 0

@@palette:
.db $0F,$06,$16,$20
.db $0F,$20,$38,$38
.db $0F,$38,$38,$38
.db $0F,$38,$38,$38
.db $0F,$11,$31,$31
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28
.db $0F,$08,$18,$28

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
