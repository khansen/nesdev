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
.include <common/palette.h>
.include <common/ldc.h>
.include <common/ptr.h>
.include <sound/sound.h>

.dataseg

color_tick .byte
color_timer .byte
color_data_ptr .ptr

.codeseg

.public genesis

.extrn write_ppu_data_at:proc
.extrn screen_on:proc
.extrn reset_sprites:proc

.extrn set_renderer_data:proc
.extrn set_scroll_page_cb:proc
.extrn reset_scroller:proc
.extrn process_scroll_event:proc
.extrn scroller_ppu_sync:proc
.extrn render_screen:proc
.extrn scroll_left:proc
.extrn scroll_right:proc
.extrn scroll_up:proc
.extrn scroll_down:proc

color_data:
.db 60,$3F,$00,$04,$03,$03,$03,$39
.db 3, $3F,$00,$04,$04,$04,$04,$3B
.db 60,$3F,$00,$04,$08,$08,$08,$34
.db 3, $3F,$00,$04,$07,$07,$07,$3A
.db 3, $3F,$00,$04,$06,$06,$06,$39
.db 3, $3F,$00,$04,$05,$05,$05,$38
.db 30,$3F,$00,$04,$04,$04,$04,$37
.db 66,$3F,$00,$04,$01,$01,$01,$36
.db 30,$3F,$00,$04,$0F,$0F,$0F,$35
.db 30,$3F,$00,$04,$09,$09,$09,$34
.db 55,$3F,$00,$04,$02,$02,$02,$33
.db 60,$3F,$00,$04,$03,$03,$03,$32
.db 50,$3F,$00,$04,$04,$04,$04,$31
.db 55,$3F,$00,$04,$08,$08,$08,$32
.db 55,$3F,$00,$04,$09,$09,$09,$33
.db 55,$3F,$00,$04,$01,$01,$01,$34
.db 55,$3F,$00,$04,$02,$02,$02,$35
.db 55,$3F,$00,$04,$03,$03,$03,$36
.db 55,$3F,$00,$04,$04,$04,$04,$37
.db 55,$3F,$00,$04,$08,$08,$08,$38
.db 55,$3F,$00,$04,$09,$09,$09,$39
.db 55,$3F,$00,$04,$01,$01,$01,$3A
.db 55,$3F,$00,$04,$02,$02,$02,$3B
.db 55,$3F,$00,$04,$03,$03,$03,$3C
.db 55,$3F,$00,$04,$04,$04,$04,$3B
.db 55,$3F,$00,$04,$08,$08,$08,$3A
.db 55,$3F,$00,$04,$09,$09,$09,$39
.db 55,$3F,$00,$04,$01,$01,$01,$38
.db 55,$3F,$00,$04,$02,$02,$02,$37
.db 55,$3F,$00,$04,$03,$03,$03,$36
.db 55,$3F,$00,$04,$04,$04,$04,$35
.db 55,$3F,$00,$04,$08,$08,$08,$34
.db 55,$3F,$00,$04,$09,$09,$09,$33
.db 55,$3F,$00,$04,$01,$01,$01,$32
.db 55,$3F,$00,$04,$02,$02,$02,$31
.db 55,$3F,$00,$04,$03,$03,$03,$32
.db 55,$3F,$00,$04,$04,$04,$04,$33
.db 55,$3F,$00,$04,$08,$08,$08,$34
.db 55,$3F,$00,$04,$09,$09,$09,$35
.db 55,$3F,$00,$04,$01,$01,$01,$32
.db 55,$3F,$00,$04,$02,$02,$02,$31
.db 55,$3F,$00,$04,$03,$03,$03,$32
.db 55,$3F,$00,$04,$04,$04,$04,$33
.db 55,$3F,$00,$04,$08,$08,$08,$34
.db 55,$3F,$00,$04,$09,$09,$09,$35

.proc genesis
    jsr screen_off
    lda ppu.ctrl0
    and #~(PPU_CTRL0_SPRITE_SIZE | PPU_CTRL0_BG_TABLE | PPU_CTRL0_SPRITE_TABLE)
    ora #(PPU_CTRL0_SPRITE_SIZE_8x16 | PPU_CTRL0_BG_TABLE_0000 | PPU_CTRL0_SPRITE_TABLE_1000)
    sta ppu.ctrl0
    lda #6 ; clip off
    sta ppu.ctrl1
    ldcay @@renderer_data
    jsr set_renderer_data
    ldcay on_page_scroll
    jsr set_scroll_page_cb
    lda #0
    ldy #0
    jsr reset_scroller
    jsr render_screen
    ldcay @@palette
    jsr set_palette
    jsr write_palette
    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song
    lda #8
    sta color_tick
    ldcay color_data
    sta color_data_ptr.lo
    sty color_data_ptr.hi
    ldy #0
    lda [color_data_ptr],y
    sta color_timer
    inc color_data_ptr.lo
    bne +
    inc color_data_ptr.hi
  + jsr screen_on
    progbuf_load world_main
    jmp progbuf_push

@@palette:
.db $01,$08,$18,$38
.db $01,$06,$16,$36
.db $01,$0F,$21,$30
.db $01,$08,$18,$28
.db $01,$11,$21,$31
.db $01,$08,$18,$28
.db $01,$08,$18,$28
.db $01,$08,$18,$28

@@renderer_data:
.dw @@renderer_map
.dw @@renderer_metatiles
.dw @@renderer_metatile_attribs

@@renderer_map:
.db 1,128
; intro
.dw @@renderer_map_room107
.dw @@renderer_map_room108
.dw @@renderer_map_room109
.dw @@renderer_map_room110
.dw @@renderer_map_room111
.dw @@renderer_map_room112
.dw @@renderer_map_room113
.dw @@renderer_map_room114
.dw @@renderer_map_room115
.dw @@renderer_map_room116
.dw @@renderer_map_room117
.dw @@renderer_map_room118
.dw @@renderer_map_room119
.dw @@renderer_map_room120
.dw @@renderer_map_room121
.dw @@renderer_map_room122
; verse 1
.dw @@renderer_map_room0
.dw @@renderer_map_room1
.dw @@renderer_map_room2
.dw @@renderer_map_room3
.dw @@renderer_map_room4
.dw @@renderer_map_room5
.dw @@renderer_map_room6
.dw @@renderer_map_room7
.dw @@renderer_map_room8
.dw @@renderer_map_room9
.dw @@renderer_map_room10
.dw @@renderer_map_room11
.dw @@renderer_map_room13
.dw @@renderer_map_room14
.dw @@renderer_map_room15
.dw @@renderer_map_room16
.dw @@renderer_map_room17
.dw @@renderer_map_room18
.dw @@renderer_map_room19
.dw @@renderer_map_room20
.dw @@renderer_map_room21
.dw @@renderer_map_room22
.dw @@renderer_map_room23
.dw @@renderer_map_room24
.dw @@renderer_map_room25
.dw @@renderer_map_room26
.dw @@renderer_map_room27
.dw @@renderer_map_room28
.dw @@renderer_map_room29
.dw @@renderer_map_room30
.dw @@renderer_map_room31
.dw @@renderer_map_room32
.dw @@renderer_map_room33
.dw @@renderer_map_room34
.dw @@renderer_map_room35
.dw @@renderer_map_room36
.dw @@renderer_map_room37
.dw @@renderer_map_room38
.dw @@renderer_map_room39
.dw @@renderer_map_room40
.dw @@renderer_map_room41
.dw @@renderer_map_room42
.dw @@renderer_map_room43
.dw @@renderer_map_room44
.dw @@renderer_map_room45
.dw @@renderer_map_room46
.dw @@renderer_map_room47
.dw @@renderer_map_room48
.dw @@renderer_map_room49
.dw @@renderer_map_room50
.dw @@renderer_map_room51
.dw @@renderer_map_room52
.dw @@renderer_map_room53
.dw @@renderer_map_room54
.dw @@renderer_map_room55
.dw @@renderer_map_room56
.dw @@renderer_map_room57
.dw @@renderer_map_room58
.dw @@renderer_map_room59
.dw @@renderer_map_room60
.dw @@renderer_map_room61
.dw @@renderer_map_room62
.dw @@renderer_map_room63
.dw @@renderer_map_room64
.dw @@renderer_map_room65
.dw @@renderer_map_room66
.dw @@renderer_map_room67
.dw @@renderer_map_room68
.dw @@renderer_map_room69
.dw @@renderer_map_room70
.dw @@renderer_map_room71
.dw @@renderer_map_room72
.dw @@renderer_map_room73
.dw @@renderer_map_room74
.dw @@renderer_map_room75
.dw @@renderer_map_room76
.dw @@renderer_map_room77
.dw @@renderer_map_room78
.dw @@renderer_map_room79
.dw @@renderer_map_room80
.dw @@renderer_map_room81
.dw @@renderer_map_room82
.dw @@renderer_map_room83
.dw @@renderer_map_room84
.dw @@renderer_map_room85
.dw @@renderer_map_room86
.dw @@renderer_map_room87
.dw @@renderer_map_room88
.dw @@renderer_map_room89
.dw @@renderer_map_room90
.dw @@renderer_map_room91
.dw @@renderer_map_room92
.dw @@renderer_map_room93
.dw @@renderer_map_room94
.dw @@renderer_map_room95
.dw @@renderer_map_room96
.dw @@renderer_map_room97
.dw @@renderer_map_room98
.dw @@renderer_map_room99
.dw @@renderer_map_room100
.dw @@renderer_map_room101
.dw @@renderer_map_room102
.dw @@renderer_map_room103
.dw @@renderer_map_room104
.dw @@renderer_map_room105
.dw @@renderer_map_room106
; outro
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.dw @@renderer_map_room12
.charmap "map.tbl"
@@renderer_map_room0:
.char "        "
.char "        "
.char "  WHEN  "
.char "        "
.char "  YOU   "
.char "        "
.char " CALLED "
.char "        "
@@renderer_map_room1:
.char "  UP MY "
.char "        "
.char "  NAME  "
.char "        "
.char "   n    "
.char "        "
.char " I WAS  "
.char "        "
@@renderer_map_room2:
.char "  ALL   "
.char "        "
.char " ALONE  "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room3:
.char "  VOICE "
.char "        "
.char "  CLOSE "
.char "        "
.char "  TO MY "
.char "        "
.char "   EAR  "
.char "        "
@@renderer_map_room4:
.char "        "
.char "        "
.char "  LIKE  "
.char "        "
.char "   THE  "
.char "        "
.char "  SOUND "
.char "        "
@@renderer_map_room5:
.char "  OF A  "
.char "        "
.char "  SONGn "
.char "        "
.char "        "
.char "  YOU   "
.char "        "
.char "  SAID  "
@@renderer_map_room6:
.char "        "
.char "  LET'S "
.char "        "
.char "  TAKE  "
.char "        "
.char " A RIDE "
.char "        "
.char "        "
@@renderer_map_room7:
.char "  THIS  "
.char "        "
.char "  WAS   "
.char "        "
.char "  LATE  "
.char "        "
.char "  JULY  "
.char "        "
@@renderer_map_room8:
.char "        "
.char "        "
.char "   WE   "
.char "        "
.char "  GOT   "
.char "        "
.char "  LOST  "
.char "        "
@@renderer_map_room9:
.char " IN THE "
.char "        "
.char "  NIGHT "
.char "    s   "
.char "        "
.char "  (WE   "
.char "        "
.char "  GOT   "
@@renderer_map_room10:
.char "        "
.char "  LOST  "
.char "        "
.char " IN THE "
.char "        "
.char " NIGHT) "
.char "    s   "
.char "        "
@@renderer_map_room11:
.char " SO WE  "
.char "        "
.char "  DROVE "
.char "        "
.char " AROUND "
.char "        "
.char "  TOWN  "
.char "        "
@@renderer_map_room13:
.char "        "
.char "   IN   "
.char "        "
.char "  YOUR  "
.char "        "
.char "  BEAT  "
.char "        "
.char " UP CAR "
@@renderer_map_room14:
.char "        "
.char "        "
.char "        "
.char "  SOFT  "
.char "        "
.char " SOUNDS "
.char "        "
.char "   OF   "
@@renderer_map_room15:
.char "        "
.char "  YOUR  "
.char "        "
.char " BREATH "
.char "   n    "
.char "        "
.char "  AND   "
.char "        "
@@renderer_map_room16:
.char "  THE   "
.char "        "
.char " SOUND  "
.char "        "
.char " OF MY  "
.char "        "
.char " HEARTh "
.char "        "
@@renderer_map_room17:
.char "        "
.char " DON'T  "
.char "        "
.char " REMEM- "
.char "        "
.char "  BER   "
.char "        "
.char "  THE   "
@@renderer_map_room18:
.char "        "
.char " WORDS  "
.char "        "
.char "        "
.char " I KNOW "
.char "        "
.char " HOW I  "
.char "        "
@@renderer_map_room19:
.char "  FELT  "
.char "        "
.char "   p    "
.char "        "
.char "        "
.char "        "
.char "   IS   "
.char "        "
@@renderer_map_room20:
.char "  THIS  "
.char "        "
.char " TROUBLE"
.char "        "
.char " AGAIN? "
.char "        "
.char "   n    "
.char "        "
@@renderer_map_room21:
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "        "
.char "        "
.char "    I   "
.char "        "
@@renderer_map_room22:
.char "  NEVER "
.char "        "
.char "  FELT  "
.char "        "
.char "  LIKE  "
.char "        "
.char "  THIS  "
.char "        "
@@renderer_map_room23:
.char "  WITH  "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
.char "   p    "
.char "        "
@@renderer_map_room24:
.char "        "
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char " THOUGHT"
@@renderer_map_room25:
.char "        "
.char "   I'D  "
.char "        "
.char "  FEEL  "
.char "        "
.char "  LIKE  "
.char "        "
.char "  I DO  "
@@renderer_map_room26:
.char "        "
.char "   p    "
.char "        "
.char "   s    "
.char "        "
.char "   h    "
.char "        "
.char "        "
@@renderer_map_room27:
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  FELT  "
.char "        "
.char "  THIS  "
.char "        "
@@renderer_map_room28:
.char "  CLOSE "
.char "        "
.char "  WITH  "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
@@renderer_map_room29:
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY, "
.char "        "
.char "        "
@@renderer_map_room30:
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
.char "  BUT   "
@@renderer_map_room31:
.char "        "
.char "  hYOUh "
.char "        "
.char "   s    "
.char "        "
.char "   p    "
.char "        "
.char "        "
@@renderer_map_room32:
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  HAD   "
.char "        "
.char "  THIS  "
.char "        "
@@renderer_map_room33:
.char "  RUSH  "
.char "        "
.char "   IN   "
.char "        "
.char "   MY   "
.char "        "
.char "  BODY  "
.char "        "
@@renderer_map_room34:
.char "    s   "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "    I   "
@@renderer_map_room35:
.char "        "
.char "  NEVER "
.char "        "
.char " THOUGHT"
.char "        "
.char "   I'D  "
.char "        "
.char "  FEEL  "
@@renderer_map_room36:
.char "        "
.char "  SOME- "
.char "        "
.char "  THING "
.char "        "
.char "   NEW  "
.char "        "
.char "    p   "
@@renderer_map_room37:
.char "        "
.char "        "
.char "        "
.char "        "
.char "   I    "
.char "        "
.char "  NEVER "
.char "        "
@@renderer_map_room38:
.char "  FELT  "
.char "        "
.char "  THIS  "
.char "        "
.char "  CLOSE "
.char "        "
.char "  WITH  "
.char "        "
@@renderer_map_room39:
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
@@renderer_map_room40:
.char "  BODY, "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
@@renderer_map_room41:
.char "  BODY  "
.char "        "
.char "  BUT   "
.char "        "
.char "  hYOUh "
.char "        "
.char "    s   "
.char "        "
@@renderer_map_room42:
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "    I   "
.char "        "
@@renderer_map_room43:
.char "  NEVER "
.char "        "
.char "  FELT  "
.char "        "
.char "  LIKE  "
.char "        "
.char "  THIS  "
.char "        "
@@renderer_map_room44:
.char "  WITH  "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
.char "    p   "
.char "        "
@@renderer_map_room45:
.char "        "
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char " THOUGHT"
@@renderer_map_room46:
.char "        "
.char "   I'D  "
.char "        "
.char "  FEEL  "
.char "        "
.char "  LIKE  "
.char "        "
.char "  I DO  "
@@renderer_map_room47:
.char "        "
.char "   s    "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room48:
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  FELT  "
.char "        "
.char "  THIS  "
.char "        "
@@renderer_map_room49:
.char "  CLOSE "
.char "        "
.char "  WITH  "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
@@renderer_map_room50:
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY, "
.char "        "
.char "        "
@@renderer_map_room51:
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
.char "  BUT   "
@@renderer_map_room52:
.char "        "
.char "  hYOUh "
.char "        "
.char "   s    "
.char "        "
.char "   s    "
.char "        "
.char "   s    "
@@renderer_map_room53:
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "        "
@@renderer_map_room54:
.char "        "
.char "        "
.char "  SOME- "
.char "        "
.char "  THING "
.char "        "
.char " 'BOUT  "
.char "        "
@@renderer_map_room55:
.char "  YOU   "
.char "        "
.char "  AND   "
.char "        "
.char "  THE   "
.char "        "
.char "  WAY   "
.char "        "
@@renderer_map_room56:
.char " WE FIT "
.char "        "
.char "        "
.char "  LIKE  "
.char "        "
.char "   THE  "
.char "        "
.char "  STARS "
@@renderer_map_room57:
.char "        "
.char " IN THE "
.char "        "
.char "  NIGHT "
.char "    s   "
.char "        "
.char "  HEAT  "
.char "        "
@@renderer_map_room58:
.char " OF YOU "
.char "        "
.char "  ON MY "
.char "        "
.char "  SKIN  "
.char "        "
.char "        "
.char "        "
@@renderer_map_room59:
.char " HADN'T "
.char "        "
.char "  KNOWN "
.char "        "
.char "   YOU  "
.char "        "
.char "   FOR  "
.char "        "
@@renderer_map_room60:
.char "  LONG  "
.char "        "
.char "        "
.char "   BUT  "
.char "        "
.char " IT FELT"
.char "        "
.char "  LIKE  "
@@renderer_map_room61:
.char "        "
.char "  YEARS "
.char "        "
.char "        "
.char "        "
.char "  FROM  "
.char "        "
.char "  THE   "
@@renderer_map_room62:
.char "        "
.char " MOMENT "
.char "        "
.char "   WE   "
.char "        "
.char "  MET,  "
.char "        "
.char "        "
@@renderer_map_room63:
.char " I KNEW "
.char "        "
.char " THINGS "
.char "        "
.char " WOULD  "
.char "        "
.char "        "
.char " CHANGE "
@@renderer_map_room64:
.char "        "
.char "        "
.char " EVERY- "
.char "        "
.char "  THING "
.char "        "
.char " WOULD  "
.char "        "
@@renderer_map_room65:
.char "   C    "
.char "   H    "
.char "   A    "
.char "   N    "
.char "   G    "
.char "   E    "
.char "        "
.char "        "
@@renderer_map_room66:
.char "        "
.char "    s   "
.char "        "
.char "    s   "
.char "        "
.char "    s   "
.char "        "
.char "        "
@@renderer_map_room67:
.char " EVERY- "
.char "        "
.char "  THING "
.char "        "
.char " WOULD  "
.char "        "
.char "    C   "
.char "    H   "
@@renderer_map_room68:
.char "    A   "
.char "    N   "
.char "    G   "
.char "    E   "
.char "        "
.char "    s   "
.char "        "
.char "    s   "
@@renderer_map_room69:
.char "        "
.char "    s   "
.char "        "
.char "        "
.char " DON'T  "
.char "        "
.char " REMEM- "
.char "        "
@@renderer_map_room70:
.char "  BER   "
.char "        "
.char "  THE   "
.char "        "
.char " WORDS  "
.char "        "
.char "        "
.char " I KNOW "
@@renderer_map_room71:
.char "        "
.char " HOW I  "
.char "        "
.char "  FELT  "
.char "        "
.char "   p    "
.char "        "
.char "        "
@@renderer_map_room72:
.char "        "
.char "   IS   "
.char "        "
.char "  THIS  "
.char "        "
.char " TROUBLE"
.char "        "
.char " AGAIN? "
@@renderer_map_room73:
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "        "
@@renderer_map_room74:
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  FELT  "
.char "        "
@@renderer_map_room75:
.char "  LIKE  "
.char "        "
.char "  THIS  "
.char "        "
.char "  WITH  "
.char "        "
.char "  SOME- "
.char "        "
@@renderer_map_room76:
.char "  BODY  "
.char "        "
.char "   p    "
.char "        "
.char "        "
.char "        "
.char "        "
.char "    I   "
@@renderer_map_room77:
.char "        "
.char "  NEVER "
.char "        "
.char " THOUGHT"
.char "        "
.char "   I'D  "
.char "        "
.char "  FEEL  "
@@renderer_map_room78:
.char "        "
.char "  LIKE  "
.char "        "
.char "  I DO  "
.char "        "
.char "   s    "
.char "        "
.char "        "
@@renderer_map_room79:
.char "        "
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  FELT  "
@@renderer_map_room80:
.char "        "
.char "  THIS  "
.char "        "
.char "  CLOSE "
.char "        "
.char "  WITH  "
.char "        "
.char "  SOME- "
@@renderer_map_room81:
.char "        "
.char "  BODY  "
.char "        "
.char "   p    "
.char "        "
.char "        "
.char "  SOME  "
.char "        "
@@renderer_map_room82:
.char "  BODY, "
.char "        "
.char "   s    "
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
@@renderer_map_room83:
.char "  BODY  "
.char "        "
.char "  BUT   "
.char "        "
.char " hYOUh  "
.char "        "
.char "   s    "
.char "        "
@@renderer_map_room84:
.char "        "
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  HAD   "
@@renderer_map_room85:
.char "        "
.char "  THIS  "
.char "        "
.char "  RUSH  "
.char "        "
.char "   IN   "
.char "        "
.char "   MY   "
@@renderer_map_room86:
.char "        "
.char "  BODY  "
.char "        "
.char "   p    "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room87:
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char " THOUGHT"
.char "        "
@@renderer_map_room88:
.char "   I'D  "
.char "        "
.char "  FEEL  "
.char "        "
.char "  SOME- "
.char "        "
.char "  THING "
.char "        "
@@renderer_map_room89:
.char "   NEW  "
.char "        "
.char "   s    "
.char "        "
.char "        "
.char "        "
.char "        "
.char "   I    "
@@renderer_map_room90:
.char "        "
.char "  NEVER "
.char "        "
.char "  FELT  "
.char "        "
.char "  THIS  "
.char "        "
.char "  CLOSE "
@@renderer_map_room91:
.char "        "
.char "  WITH  "
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
.char "        "
@@renderer_map_room92:
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY, "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room93:
.char "        "
.char "  SOME- "
.char "        "
.char "  BODY  "
.char "        "
.char "  BUT   "
.char "        "
.char "  hYOUh "
@@renderer_map_room94:
.char "        "
.char "   s    "
.char "        "
.char "   s    "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room95:
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  FELT  "
.char "        "
@@renderer_map_room96:
.char "  LIKE  "
.char "        "
.char "  THIS  "
.char "        "
.char "  WITH  "
.char "        "
.char "  SOME- "
.char "        "
@@renderer_map_room97:
.char "  BODY  "
.char "        "
.char "   p    "
.char "        "
.char "        "
.char "        "
.char "        "
.char "    I   "
@@renderer_map_room98:
.char "        "
.char "  NEVER "
.char "        "
.char " THOUGHT"
.char "        "
.char "   I'D  "
.char "        "
.char "  FEEL  "
@@renderer_map_room99:
.char "        "
.char "  LIKE  "
.char "        "
.char "  I DO  "
.char "        "
.char "   s    "
.char "        "
.char "        "
@@renderer_map_room100:
.char "        "
.char "        "
.char "        "
.char "    I   "
.char "        "
.char "  NEVER "
.char "        "
.char "  FELT  "
@@renderer_map_room101:
.char "        "
.char "  THIS  "
.char "        "
.char "  CLOSE "
.char "        "
.char "  WITH  "
.char "        "
.char "  SOME- "
@@renderer_map_room102:
.char "        "
.char "  BODY  "
.char "        "
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
@@renderer_map_room103:
.char "  BODY, "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "  SOME- "
.char "        "
@@renderer_map_room104:
.char "  BODY  "
.char "        "
.char "  BUT   "
.char "        "
.char " hYOUh  "
.char "        "
.char "   s    "
.char "        "
@@renderer_map_room105:
.char "   s    "
.char "        "
.char "   s    "
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
@@renderer_map_room106:
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
@@renderer_map_room107:
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room108:
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room109:
.char "        "
.char "        "
.char "  HELLO "
.char "        "
.char "        "
.char "        "
.char " I HOPE "
.char "        "
@@renderer_map_room110:
.char "  YOU   "
.char "        "
.char "  WILL  "
.char "        "
.char "  ENJOY "
.char "        "
.char "  THIS  "
.char "        "
@@renderer_map_room111:
.char "  NES   "
.char "        "
.char " VERSION"
.char "        "
.char "   OF   "
.char "        "
.char "  THE   "
.char "        "
@@renderer_map_room112:
.char "   p    "
.char "  HIT   "
.char "   p    "
.char "        "
.char "  SONG  "
.char "        "
.char "   BY   "
.char "        "
@@renderer_map_room113:
.char " hDAGNYh"
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "        "
.char "  MADE  "
@@renderer_map_room114:
.char "        "
.char "   IN   "
.char "        "
.char " NORWAY,"
.char "        "
.char "   AS   "
.char "        "
.char " USUAL  "
@@renderer_map_room115:
.char "        "
.char "    s   "
.char "        "
.char "    s   "
.char "        "
.char "    s   "
.char "        "
.char "        "
@@renderer_map_room116:
.char " BE SURE"
.char "        "
.char "   TO   "
.char "        "
.char "  CHECK "
.char "        "
.char "  OUT   "
.char "        "
@@renderer_map_room117:
.char "  THE   "
.char "        "
.char " ORIGI- "
.char "        "
.char "  NAL   "
.char "        "
.char "  SONG, "
.char "        "
@@renderer_map_room118:
.char " IF YOU "
.char "        "
.char " HAVEN'T"
.char "        "
.char " ALREADY"
.char "        "
.char "   s    "
.char "        "
@@renderer_map_room119:
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "        "
.char "        "
.char "        "
.char "        "
@@renderer_map_room120:
.char "   AL-  "
.char "        "
.char " RIGHT, "
.char "        "
.char "  LET'S "
.char "        "
.char "   DO   "
.char "        "
@@renderer_map_room121:
.char "  THIS  "
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
.char "   n    "
.char "        "
@@renderer_map_room122:
.char "        "
.char "   n    "
.char "        "
.char "        "
.char "   n    "
.char "        "
.char "        "
.char "        "
@@renderer_map_room12:
.char "  hh hh "
.char " h  h  h"
.char " h     h"
.char "  h   h "
.char "   h h  "
.char "    h   "
.char "        "
.char "        "

@@renderer_metatiles:
.dw @@renderer_metatile0 ; ' '
.dw @@renderer_metatile1 ; '''
.dw @@renderer_metatile2 ; '('
.dw @@renderer_metatile3 ; ')'
.dw @@renderer_metatile4 ; ','
.dw @@renderer_metatile5 ; '?'
.dw @@renderer_metatile6 ; 'A'
.dw @@renderer_metatile7 ; 'B'
.dw @@renderer_metatile8 ; 'C'
.dw @@renderer_metatile9 ; 'D'
.dw @@renderer_metatile10 ; 'E'
.dw @@renderer_metatile11 ; 'F'
.dw @@renderer_metatile12 ; 'G'
.dw @@renderer_metatile13 ; 'H'
.dw @@renderer_metatile14 ; 'I'
.dw @@renderer_metatile15 ; 'J'
.dw @@renderer_metatile16 ; 'K'
.dw @@renderer_metatile17 ; 'L'
.dw @@renderer_metatile18 ; 'M'
.dw @@renderer_metatile19 ; 'N'
.dw @@renderer_metatile20 ; 'O'
.dw @@renderer_metatile21 ; 'P'
.dw @@renderer_metatile22 ; 'R'
.dw @@renderer_metatile23 ; 'S'
.dw @@renderer_metatile24 ; 'T'
.dw @@renderer_metatile25 ; 'U'
.dw @@renderer_metatile26 ; 'V'
.dw @@renderer_metatile27 ; 'W'
.dw @@renderer_metatile28 ; 'Y'
.dw @@renderer_metatile29 ; '-'
.dw @@renderer_metatile30 ; heart
.dw @@renderer_metatile31 ; pow
.dw @@renderer_metatile32 ; star
.dw @@renderer_metatile33 ; note
@@renderer_metatile0: .db 0,0,0,0,0,0,0,0,0,0,0,0,0,0,0,0
@@renderer_metatile1: .db 0,1,2,0,0,3,0,0,0,0,0,0,0,0,0,0
@@renderer_metatile2: .db 0,4,5,0,0,6,0,0,0,6,0,0,0,3,5,0
@@renderer_metatile3: .db 0,7,8,0,0,1,2,0,0,1,2,0,0,9,0,0
@@renderer_metatile4: .db 0,0,0,0,0,0,0,0,0,1,2,0,0,3,0,0
@@renderer_metatile5: .db 10,11,9,12,3,5,0,6,0,10,11,5,0,10,8,0
@@renderer_metatile6: .db 10,11,12,0,6,0,1,2,6,9,7,2,9,0,3,5
@@renderer_metatile7: .db 6,9,7,8,6,13,4,5,6,0,1,2,9,9,9,0
@@renderer_metatile8: .db 10,11,7,8,6,0,0,0,7,8,10,8,0,9,9,0
@@renderer_metatile9: .db 6,9,12,0,6,0,1,2,6,0,4,5,9,9,5,0
@@renderer_metatile10: .db 6,9,9,5,6,13,13,0,6,0,0,0,9,9,9,5
@@renderer_metatile11: .db 6,9,9,5,6,13,13,0,6,0,0,0,9,0,0,0
@@renderer_metatile12: .db 10,11,9,5,6,0,13,8,7,8,1,2,0,9,9,5
@@renderer_metatile13: .db 6,0,1,2,6,13,4,2,6,0,1,2,9,0,3,5
@@renderer_metatile14: .db 0,7,11,0,0,1,2,0,0,1,2,0,0,9,9,0
@@renderer_metatile15: .db 0,3,7,2,0,0,1,2,6,0,1,2,3,9,9,0
@@renderer_metatile16: .db 6,0,4,5,6,4,5,0,6,3,12,0,9,0,3,5
@@renderer_metatile17: .db 1,2,0,0,1,2,0,0,1,2,0,0,3,9,9,5
@@renderer_metatile18: .db 6,8,4,2,6,6,6,2,6,3,1,2,9,0,3,5
@@renderer_metatile19: .db 6,8,1,2,6,6,4,2,6,3,6,2,9,0,3,5
@@renderer_metatile20: .db 4,9,7,8,6,0,1,2,6,0,1,2,3,9,9,0
@@renderer_metatile21: .db 6,9,7,8,6,13,4,5,6,0,0,0,9,0,0,0
@@renderer_metatile22: .db 6,9,7,8,6,13,4,5,6,3,12,0,9,0,3,5
@@renderer_metatile23: .db 4,9,12,0,7,13,13,0,13,0,1,2,3,9,9,0
@@renderer_metatile24: .db 3,7,11,5,0,1,2,0,0,1,2,0,0,3,5,0
@@renderer_metatile25: .db 6,0,1,2,6,0,1,2,6,0,1,2,3,9,9,0
@@renderer_metatile26: .db 6,0,1,2,6,8,4,2,3,6,11,0,0,3,0,0
@@renderer_metatile27: .db 6,0,1,2,6,4,4,2,6,11,6,2,9,0,3,5
@@renderer_metatile28: .db 1,2,1,2,3,12,4,5,0,1,2,0,0,3,5,0
@@renderer_metatile29: .db 0,0,0,0,13,13,13,0,9,9,9,0,0,0,0,0
@@renderer_metatile30: .db $10,$11,$12,$13,$20,$21,$22,$23,$30,$31,$32,$33,$40,$41,$42,$43
@@renderer_metatile31: .db $14,$15,$16,$17,$24,$25,$26,$27,$34,$35,$36,$37,$44,$45,$46,$47
@@renderer_metatile32: .db $18,$19,$1A,$1B,$28,$29,$2A,$2B,$38,$39,$3A,$3B,$48,$49,$4A,$4B
@@renderer_metatile33: .db $1C,$1D,$1E,$1F,$2C,$2D,$2E,$2F,$3C,$3D,$3E,$3F,$4C,$4D,$4E,$4F

@@renderer_metatile_attribs:
.db 0 ; 0
.db 0 ; 1
.db 0 ; 2
.db 0 ; 3
.db 0 ; 4
.db 0 ; 5
.db 0 ; 6
.db 0 ; 7
.db 0 ; 8
.db 0 ; 9
.db 0 ; 10
.db 0 ; 11
.db 0 ; 12
.db 0 ; 13
.db 0 ; 14
.db 0 ; 15
.db 0 ; 16
.db 0 ; 17
.db 0 ; 18
.db 0 ; 19
.db 0 ; 20
.db 0 ; 21
.db 0 ; 22
.db 0 ; 23
.db 0 ; 24
.db 0 ; 25
.db 0 ; 26
.db 0 ; 27
.db 0 ; 28
.db 0 ; 29
.db %01010101 ; 30
.db %10101010 ; 31
.db %11111111 ; 32
.db %10101010 ; 33

.proc noop
    rts
.endp

.endp

.proc on_page_scroll
    rts
.endp

.proc update_colors
    dec color_tick
    bne +
    lda #8
    sta color_tick
    dec color_timer
    bne +
    ldy #2
    lda [color_data_ptr],y
    pha
    lda color_data_ptr.lo
    ldy color_data_ptr.hi
    jsr copy_string_to_ppu_buffer
    pla
    clc
    adc #3
    adc color_data_ptr.lo
    sta color_data_ptr.lo
    bcc ++
    inc color_data_ptr.hi
 ++ ldy #0
    lda [color_data_ptr],y
    sta color_timer
    inc color_data_ptr.lo
    bne +
    inc color_data_ptr.hi
  + rts
.endp

.proc world_main
    jsr update_colors
    jsr reset_sprites
    jsr scroll_down
    jsr scroll_down
    jsr scroll_down
    jsr scroller_ppu_sync
    jsr process_scroll_event
    progbuf_load world_main
    jmp progbuf_push
.endp

.proc check_scroll_input
    lda joypad0
    and #(JOYPAD_BUTTON_LEFT | JOYPAD_BUTTON_RIGHT)
    beq @@check_y
    and #JOYPAD_BUTTON_LEFT
    beq @@scroll_right
    jsr scroll_left
    jmp @@check_y
    @@scroll_right:
    jsr scroll_right
    @@check_y:
    lda joypad0
    and #(JOYPAD_BUTTON_UP | JOYPAD_BUTTON_DOWN)
    beq @@done
    and #JOYPAD_BUTTON_UP
    beq @@scroll_down
    jmp scroll_up
    @@scroll_down:
    jmp scroll_down
    @@done:
    rts
.endp

.end
