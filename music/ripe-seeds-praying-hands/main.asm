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
.include <common/sprite.h>
.include <common/ppu.h>
.include <common/joypad.h>
.include <common/ldc.h>
.include <sound/sound.h>
.include <sound/meter.h>

.dataseg

temp .byte
save_x .byte
save_y .byte

save_period_lo .byte
save_period_hi .byte
save_period_index .byte

channel_idx .byte
y_pos .byte

.codeseg

.extrn period_table_lo:byte
.extrn period_table_hi:byte
.extrn reset_sprites:proc
.extrn next_sprite_index:proc

.public genesis

.extrn fill_all_nametables:proc
.extrn write_ppu_data_at:proc
.extrn screen_off:proc
.extrn screen_on:proc

.proc genesis
    jsr screen_off
    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #PPU_CTRL0_SPRITE_SIZE_8x16
    sta ppu.ctrl0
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
.db $22,$69,15
.char "CASTLEVANIA II:"
.db $22,$88,17
.char "BELMONT'S REVENGE"
.db $22,$A3,26
.char "RIPE SEEDS + PRAYING HANDS"
.db $22,$E8,17
.char "ORIGINAL SONGS BY"
.db $23,$08,17
.char "HIDEHIRO FUNAUCHI"
.db $23,$45,22
.char "REMIX BY SNOWBRO, 2010"
.db $23,$69,14
.char "MADE IN NORWAY"
.db $3F,$00,$20
.db $0F,$16,$27,$20
.db $0F,$00,$10,$20
.db $0F,$00,$10,$20
.db $0F,$00,$10,$20
.db $0F,$02,$12,$22
.db $0F,$06,$16,$26
.db $0F,$09,$19,$29
.db $0F,$0C,$1C,$2C
.db 0
.endp

.proc noop
    rts
.endp

.proc find_closest_period_index
    sta save_period_lo
    sty save_period_hi
    ldy #0
  - lda save_period_lo
    sec
    sbc period_table_lo,y
    lda save_period_hi
    sbc period_table_hi,y
    beq +
    bcs +
    iny
    bne -
  + tya
    rts
.endp

; A = shape in lower 3 bits, palette in upper 2 bits
; X = x coordinate
; Y = y coordinate
.proc draw_thing
    stx save_x
    sty save_y
    ; first half
    pha
    jsr next_sprite_index
    tay
    pla
    pha
    and #$07
    asl
    asl
    ora #$01
    sta sprites.tile,y
    lda save_x
    sta sprites._x,y
    lda save_y
    sta sprites._y,y
    pla
    pha
    rol
    rol
    rol
    and #$03
    sta sprites.attr,y
    ; second half
    jsr next_sprite_index
    tay
    pla
    pha
    asl
    asl
    ora #$03
    sta sprites.tile,y
    lda save_x
    clc
    adc #8
    sta sprites._x,y
    lda save_y
    sta sprites._y,y
    pla
    rol
    rol
    rol
    and #$03
    sta sprites.attr,y
    rts
.endp

.proc visualize_sound
    lda #24
    sta y_pos
    lda #0
    sta channel_idx
    @@visualize_loop:
    lda channel_idx
    jsr sound_get_channel_volume
    cmp #8
    bcc +
    lda #7
  + sta temp

    lda channel_idx
    jsr sound_get_channel_instrument ; lower 2 bits used as palette index
    ror
    ror
    ror
    and #$C0
    ora temp
    sta temp

    lda channel_idx
    jsr sound_get_channel_period
    sta save_period_lo
    sty save_period_hi
    ora save_period_hi
    beq @@skip

    lda save_period_lo
    ldy save_period_hi
    jsr find_closest_period_index
    sta save_period_index
    asl
    adc save_period_index
    adc #48
    tax
    lda temp
    ldy y_pos
    jsr draw_thing

    @@skip:
    lda y_pos
    clc
    adc #32
    sta y_pos

    inc channel_idx
    lda channel_idx
    cmp #4
    bne @@visualize_loop
    rts
.endp

.proc main_cycle
    jsr reset_sprites
    jsr visualize_sound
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
