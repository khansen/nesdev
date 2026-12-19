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

frame_tick .byte
color_index .byte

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
    sta ppu.scroll_x
    sta ppu.scroll_y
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
.db $20,$64,$18,$01,$02,$03,$04,$05,$06,$07,$08,$09,$0A,$0B,$0C,$0D,$0E,$0F,$10,$11,$12,$13,$14,$15,$16,$17,$18
.db $20,$84,$18,$19,$1A,$1B,$1C,$1D,$1E,$1F,$20,$21,$22,$23,$24,$25,$26,$27,$28,$29,$2A,$2B,$2C,$2D,$2E,$2F,$30
.db $20,$A4,$18,$31,$32,$33,$34,$35,$36,$37,$38,$39,$3A,$3B,$3C,$3D,$3E,$3F,$40,$41,$42,$43,$44,$45,$46,$47,$48
.db $20,$C4,$18,$49,$4A,$4B,$4C,$4D,$4E,$4F,$50,$51,$52,$53,$54,$55,$56,$57,$58,$59,$5A,$5B,$5C,$5D,$5E,$5F,$60
.db $20,$E4,$18,$61,$62,$63,$64,$65,$66,$67,$68,$69,$6A,$6B,$6C,$6D,$6E,$6F,$70,$71,$72,$73,$74,$75,$76,$77,$78
.db $21,$04,$18,$79,$7A,$7B,$7C,$7D,$7E,$7F,$80,$81,$82,$83,$84,$85,$86,$87,$88,$89,$8A,$8B,$8C,$8D,$8E,$8F,$90
.db $21,$24,$18,$91,$92,$93,$94,$95,$96,$97,$98,$99,$9A,$9B,$9C,$9D,$9E,$9F,$A0,$A1,$A2,$A3,$A4,$A5,$A6,$A7,$A8
.db $21,$44,$18,$A9,$AA,$AB,$AC,$AD,$AE,$AF,$B0,$B1,$B2,$B3,$B4,$B5,$B6,$B7,$B8,$B9,$BA,$BB,$BC,$BD,$BE,$BF,$C0

.db $21,$84,24 : .char "IN THE STYLE OF NINTENDO"
.db $22,$07,17 : .char "ORIGINAL SONGS BY"
.db $22,$4A,11 : .char "THE BEATLES"
.db $22,$8A,10 : .char "KOJI KONDO"
.db $22,$C8,16 : .char "KINUYO YAMASHITA"

.db $23,$47,17 : .char "REMIXED IN NORWAY"

.db $22,$43,$02,$CA,$CB
.db $22,$63,$02,$CC,$CD
.db $22,$83,$02,$CE,$CF

.db $22,$5B,$02,$CA,$CB
.db $22,$7B,$02,$CC,$CD
.db $22,$9B,$02,$CE,$CF

.db 0

@@palette:
.db $02,$07,$16,$27
.db $02,$06,$16,$36
.db $02,$0F,$21,$30
.db $02,$08,$18,$28
.db $02,$11,$21,$31
.db $02,$08,$18,$28
.db $02,$08,$18,$28
.db $02,$08,$18,$28
.endp

.proc update_title_palette
    inc frame_tick
    lda frame_tick
    and #$7F
    beq +
    rts
  + ldy #$3F
    lda #$02
    ldx #1
    jsr begin_ppu_string
    lda color_index
    inc color_index
    and #$0F
    tay
    lda @@palette_color,y
    sta ppu_buffer,x
    inx
    jmp end_ppu_string
@@palette_color:
.db $11,$29,$12,$26,$13,$25,$14,$24
.db $15,$23,$16,$22,$35,$21,$34,$2B
.endp

.proc world_main
    inc frame_tick
    jsr reset_sprites
    jsr update_title_palette
    progbuf_load world_main
    jmp progbuf_push
.endp

.proc noop
    rts
.endp

.end
