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
.charmap "song.tbl"
;.incbin "packnam.dat"

.db $20,$86,20
.char "WHEN IT RAINS IN THE"
.db $20,$C8,16
.char "DESERT, IT POURS"
.db $22,$44,24
.char "THAT'S WHEN YOU START TO"
.db $22,$86,19
.char "THINK: IS IT ONLY A"
.db $22,$C9,15
.char "`DESERT DREAM`?"
.db $23,$47,18
.char "ORIGINAL BY LAXITY"

.db $21,$4D,$01,$02
.db $21,$6C,$03,$11,$12,$13
.db $21,$8C,$03,$21,$22,$23
.db $21,$AB,$03,$30,$31,$32

.db $21,$51,$02,$05,$06
.db $21,$70,$04,$14,$15,$16,$17
.db $21,$90,$04,$24,$25,$26,$27
.db $21,$B0,$04,$34,$35,$36,$37

.db $23,$D0,$44,%01010101
.db $23,$D4,$44,%10101010
.db $23,$D8,$44,%01010101
.db $23,$DC,$44,%10101010
.db $23,$E8,$48,%11110000

.db $3F,$00,$20
.db $12,$0F,$00,$20
.db $12,$08,$19,$17
.db $12,$00,$10,$21
.db $12,$00,$10,$38
.db $12,$0F,$00,$20
.db $12,$0F,$00,$20
.db $12,$0F,$00,$20
.db $12,$0F,$00,$20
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
