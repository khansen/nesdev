.include "common/ldc.h"
.include "common/ppu.h"
.include "common/progbuf.h"
.include "sound/sound.h"
.include "common/tablecall.h"

.dataseg

cloud_object_index .db
shooting_star_object_index .db
rescue_plane_object_index .db
nephew_object_indexes .db[3]
uncle_scrooge_object_index .db
twinkling_stars_state .db
scrooge_jump_counter .db
moon_object_index .db
erase_ppu_addr .dw

.codeseg

.extrn set_objects_action_table:proc
.extrn set_animator_loop_table:proc
.extrn set_animator_cel_table:proc
.extrn reset_objects:proc
.extrn alloc_object:proc
.extrn set_object_action:proc
.extrn set_object_loop:proc
.extrn set_object_status:proc
.extrn set_object_range:proc
.extrn set_object_pos_x:proc
.extrn set_object_pos_y:proc
.extrn set_object_speed_x:proc
.extrn set_object_speed_y:proc
.extrn set_object_accel_x:proc
.extrn set_object_accel_y:proc
.extrn free_object:proc
.extrn start_fade_to_black:proc
.extrn reset_sprites:proc
.extrn iterate_objects:proc
.extrn get_object_pos_y:proc
.extrn advance_object_animation:proc
.extrn move_object:proc
.extrn object_pos_to_screen:proc
.extrn render_object:proc

.public genesis

.public can_object_move_up
.public can_object_move_down
.public can_object_move_left
.public can_object_move_right

.extrn fill_all_nametables:proc
.extrn write_ppu_data_at:proc
.extrn set_palette:proc
.extrn start_timer:proc
.extrn set_timer_callback:proc
.extrn screen_on:proc
.extrn set_fade_range:proc
.extrn set_fade_delay:proc
.extrn start_fade_from_black:proc
.extrn begin_ppu_string:proc
.extrn put_ppu_string_byte:proc
.extrn end_ppu_string:proc
.extrn update_timers:proc
.extrn reset_timers:proc
.extrn ppu:ppu_state
.extrn palette:byte

.proc genesis
    lda ppu.ctrl0
    ora #PPU_CTRL0_SPRITE_TABLE_1000
    sta ppu.ctrl0
    jsr reset_timers
    lda #0
    jsr fill_all_nametables

    ldcay @@ppu_data
    jsr write_ppu_data_at

    ldcay @@palette
    jsr set_palette

    ldcay object_actions
    jsr set_objects_action_table

    ldcay animation_loops
    jsr set_animator_loop_table

    ldcay animation_cels
    jsr set_animator_cel_table

    jsr reset_objects

    jsr create_nephews
    jsr create_cloud

    lda #52
    ldy #16
    jsr start_timer
    ldcay lift_clouds
    jsr set_timer_callback

    ldcay noop
    jsr set_play_note_callback
    jsr sound_init
    lda #1
    jsr start_song
    jsr screen_on
    progbuf_load test_cycle
    jmp progbuf_push

@@ppu_data:
.charmap "moon.tbl"
.incbin "bg.dat"
; stars attrib
.db $23,$C0,$50,$AA ; stars in the sky
; moon attrib
.db $23,$C1,$02,$0A,$8A
.db $23,$C9,$02,$00,$88
; skyline + sea
.db $23,$D0,$60,$55
; log and ground
.db $23,$E8,$45,$F5
.db $23,$ED,$42,$FF
.db $23,$EF,$01,$F5
.db $23,$F0,$48,$FF
; eod
.db 0

@@palette:
.db $0F,$0F,$0F,$0F ; moon (initially faded out)
.db $0F,$02,$03,$04 ; skyline + mountains + sea
.db $0F,$0C,$0C,$0C ; stars
.db $0F,$07,$27,$1A ; ground
.db $0F,$0F,$20,$16 ; scrooge 0 (body)
.db $0F,$0F,$31,$27 ; scrooge 1 (face and feet)
.db $0F,$00,$18,$28 ; cloud, airplane
.db $0F,$0F,$20,$2A ; nephews (body)
.endp

.proc update_stars
    lda twinkling_stars_state
    bpl +
    ; stars should twinkle no more
    rts
  + ldy #$3F
    lda #$0A
    ldx #2
    jsr begin_ppu_string
    lda twinkling_stars_state
    tay
    lda @@colors,y
    jsr put_ppu_string_byte
    lda twinkling_stars_state
    clc
    adc #4
    and #7
    tay
    lda @@colors,y
    jsr put_ppu_string_byte
    jsr end_ppu_string
    lda twinkling_stars_state
    clc
    adc #1
    and #7
    sta twinkling_stars_state
; schedule next update
    lda #6
    ldy #5
    jsr start_timer
    ldcay update_stars
    jsr set_timer_callback
    rts
@@colors:
.db $0F,$00,$10,$28,$30,$20,$10,$00
.endp

.proc create_nephews
    lda #0
    @@create_nephew:
    pha
    jsr alloc_object
    tya
    tax
    pla
    pha
    tay
    txa
    sta nephew_object_indexes,y
    lda #0
    jsr set_object_action
    lda #26
    jsr set_object_loop
    lda #0
    jsr set_object_status
    lda #8
    ldy #12
    jsr set_object_range
    pla
    pha
    tay
    lda @@nephew_pos_x,y
    ldy #0
    jsr set_object_pos_x
    pla
    pha
    tay
    lda @@nephew_pos_y,y
    ldy #0
    jsr set_object_pos_y
    ldcay 0
    jsr set_object_speed_x
    jsr set_object_speed_y
    jsr set_object_accel_x
    jsr set_object_accel_y
    pla
    clc
    adc #1
    cmp #3
    bne @@create_nephew
    rts
@@nephew_pos_x:
.db 152,184,208
@@nephew_pos_y:
.db 168,148,148
.endp

.proc create_cloud
    jsr alloc_object
    tya
    sta cloud_object_index
    tax
    lda #0
    jsr set_object_action
    lda #32
    jsr set_object_loop ; cloud
    lda #0
    jsr set_object_status
    lda #16
    ldy #16
    jsr set_object_range
    ldcay 64
    jsr set_object_pos_x
    ldcay 40
    jsr set_object_pos_y
    ldcay 0
    jsr set_object_speed_x
    jsr set_object_speed_y
    jsr set_object_accel_x
    jsr set_object_accel_y
    rts
.endp

.proc lift_clouds
; start moving the cloud
    ldx cloud_object_index
    lda #$28
    ldy #$00 ; ### I'd like to move it left, but fractional negative speed seems to be broken...
    jsr set_object_speed_x
; switch to the shrinking animation
    lda #35
    jsr set_object_loop
; prepare to fade in the moon
    lda #12
    ldy #8
    jsr start_timer
    ldcay enter_moon
    jsr set_timer_callback
; prepare to kill the cloud
    lda #32
    ldy #8
    jsr start_timer
    ldcay kill_cloud
    jsr set_timer_callback
    rts
.endp

.proc enter_moon
; set the moon palette
    lda #$08
    sta palette+1
    lda #$18
    sta palette+2
    lda #$28
    sta palette+3
; start fading in the palette
    lda #1
    ldy #3
    jsr set_fade_range
    lda #25
    jsr set_fade_delay
    jsr start_fade_from_black
; prepare to update the stars
    lda #16
    ldy #12
    jsr start_timer
    ldcay update_stars
    jsr set_timer_callback
    rts
.endp

.proc kill_cloud
    lda cloud_object_index
    jsr free_object
; prepare to create the shooting star
    lda #90
    ldy #16
    jsr start_timer
    ldcay create_shooting_star
    jsr set_timer_callback
    rts
.endp

.proc create_shooting_star
    jsr alloc_object
    tya
    sta shooting_star_object_index
    tax
    lda #0
    jsr set_object_action
    lda #4
    jsr set_object_loop
    lda #0
    jsr set_object_status
    lda #4
    ldy #4
    jsr set_object_range
    ldcay 200
    jsr set_object_pos_x
    ldcay 20
    jsr set_object_pos_y
    lda #$00
    ldy #$FF
    jsr set_object_speed_x
    lda #$40
    ldy #$00
    jsr set_object_speed_y
    ldcay 0
    jsr set_object_accel_x
    jsr set_object_accel_y
; prepare to kill the shooting star
    lda #8
    ldy #11
    jsr start_timer
    ldcay kill_shooting_star
    jsr set_timer_callback
    rts
.endp

.proc kill_shooting_star
    lda shooting_star_object_index
    jsr free_object
; prepare to create the rescue plane
    lda #52
    ldy #20
    jsr start_timer
    ldcay create_rescue_plane
    jsr set_timer_callback
    rts
.endp

.proc create_rescue_plane
    jsr alloc_object
    tya
    sta rescue_plane_object_index
    tax
    lda #0
    jsr set_object_action
    lda #0
    jsr set_object_loop ; cloud
    lda #0
    jsr set_object_status
    lda #14
    ldy #6
    jsr set_object_range
    ldcay 255
    jsr set_object_pos_x
    ldcay 80
    jsr set_object_pos_y
    lda #$00
    ldy #$FF
    jsr set_object_speed_x
    lda #$10
    ldy #$00
    jsr set_object_speed_y
    jsr set_object_accel_x
    jsr set_object_accel_y
; prepare to kill rescue plane
    lda #25
    ldy #10
    jsr start_timer
    ldcay kill_rescue_plane
    jsr set_timer_callback
    rts
.endp

.proc kill_rescue_plane
    lda rescue_plane_object_index
    jsr free_object
; prepare to create uncle scrooge
    lda #35
    ldy #10
    jsr start_timer
    ldcay create_uncle_scrooge
    jsr set_timer_callback
    rts
.endp

.proc create_uncle_scrooge
    jsr alloc_object
    tya
    sta uncle_scrooge_object_index
    tax
    lda #0
    jsr set_object_action
    lda #45
    jsr set_object_loop ; walking
    lda #1
    jsr set_object_status
    lda #10
    ldy #15
    jsr set_object_range
    ldcay 0
    jsr set_object_pos_x
    ldcay 178
    jsr set_object_pos_y
    lda #$80
    ldy #$00
    jsr set_object_speed_x
    ldcay 0
    jsr set_object_speed_y
    jsr set_object_accel_x
    jsr set_object_accel_y
; prepare to stop uncle scrooge
    lda #20
    ldy #10
    jsr start_timer
    ldcay stop_uncle_scrooge
    jsr set_timer_callback
    rts
.endp

.proc stop_uncle_scrooge
    ldx uncle_scrooge_object_index
    ldcay 0
    jsr set_object_speed_x
    lda #42
    jsr set_object_loop ; standing
; prepare to turn around the nephews
    lda #10
    ldy #10
    jsr start_timer
    ldcay turn_around_nephew_0
    jsr set_timer_callback
    rts
.endp

.proc turn_around_nephew_0
    ldx nephew_object_indexes
    lda #29
    jsr set_object_loop
; prepare to turn around the 2nd nephew
    lda #5
    ldy #10
    jsr start_timer
    ldcay turn_around_nephew_1
    jsr set_timer_callback
    rts
.endp

.proc turn_around_nephew_1
    ldx nephew_object_indexes+1
    lda #29
    jsr set_object_loop
; prepare to turn around the 3rd nephew
    lda #5
    ldy #10
    jsr start_timer
    ldcay turn_around_nephew_2
    jsr set_timer_callback
    rts
.endp

.proc turn_around_nephew_2
    ldx nephew_object_indexes+2
    lda #29
    jsr set_object_loop
; prepare to have scrooge jump for joy
    lda #8
    sta scrooge_jump_counter
    lda #10
    ldy #10
    jsr start_timer
    ldcay celebrate_reunion
    jsr set_timer_callback
    rts
.endp

.proc celebrate_reunion
    ldx uncle_scrooge_object_index
    lda #51
    jsr set_object_loop ; jump!
    lda #$00
    ldy #$FB
    jsr set_object_speed_y
    lda #$40
    jsr set_object_accel_y
; prepare to have scrooge land
    lda #10
    ldy #5
    jsr start_timer
    dec scrooge_jump_counter
    beq @@done_jumping
    ldcay celebrate_reunion
    jsr set_timer_callback
    rts
    @@done_jumping:
    ldcay done_celebrating
    jsr set_timer_callback
    rts
.endp

.proc done_celebrating
    ldx uncle_scrooge_object_index
    ldcay 0
    jsr set_object_accel_y
    jsr set_object_speed_y
    lda #42
    jsr set_object_loop ; standing
; prepare to create moon face
    lda #10
    ldy #10
    jsr start_timer
    ldcay create_man_in_the_moon
    jsr set_timer_callback
    rts
.endp

.proc create_man_in_the_moon
    jsr alloc_object
    tya
    sta moon_object_index
    tax
    lda #0
    jsr set_object_action
    lda #54
    jsr set_object_loop
    lda #0
    jsr set_object_status
    lda #16
    ldy #16
    jsr set_object_range
    ldcay 56
    jsr set_object_pos_x
    ldcay 40
    jsr set_object_pos_y
    ldcay 0
    jsr set_object_speed_x
    jsr set_object_speed_y
    jsr set_object_accel_x
    jsr set_object_accel_y
; prepare to pause
    lda #12
    ldy #10
    jsr start_timer
    ldcay man_in_the_moon_came_alive
    jsr set_timer_callback
    rts
.endp

.proc man_in_the_moon_came_alive
    ldx moon_object_index
    lda #71
    jsr set_object_loop
; prepare to fade out
    lda #12
    ldy #10
    jsr start_timer
    ldcay fade_out_stuff
    jsr set_timer_callback
    rts
.endp

.proc fade_out_stuff
; turn off the twinkling
    lda twinkling_stars_state
    ora #$80
    sta twinkling_stars_state
; start the fade
    lda #4
    ldy #15
    jsr set_fade_range
    lda #16
    jsr set_fade_delay
    jsr start_fade_to_black
; prepare for moon to go to sleep
    lda #12
    ldy #10
    jsr start_timer
    ldcay good_night_moon
    jsr set_timer_callback
    rts
.endp

.proc good_night_moon
    ldx moon_object_index
    lda #74
    jsr set_object_loop
; prepare to put the moon to sleep
    lda #12
    ldy #10
    jsr start_timer
    ldcay man_in_the_moon_went_to_sleep
    jsr set_timer_callback
    rts
.endp

.proc man_in_the_moon_went_to_sleep
    ldx moon_object_index
    lda #91
    jsr set_object_loop
; prepare to erase bottom part of screen
    lda #$21
    sta erase_ppu_addr
    lda #$00
    sta erase_ppu_addr+1
    lda #1
    ldy #1
    jsr start_timer
    ldcay erase_screen_before_final_text
    jsr set_timer_callback
    rts
.endp

.proc erase_screen_before_final_text
    ldy erase_ppu_addr
    lda erase_ppu_addr+1
    ldx #$60
    jsr begin_ppu_string
    lda #$FF
    jsr put_ppu_string_byte
    jsr end_ppu_string

    lda erase_ppu_addr+1
    clc
    adc #$20
    sta erase_ppu_addr+1
    bcc +
    inc erase_ppu_addr
  + lda erase_ppu_addr
    cmp #$23
    bne +
    lda erase_ppu_addr+1
    cmp #$C0
    bne +
; prepare to print final words
    lda #1
    ldy #1
    jsr start_timer
    ldcay print_final_words
    jsr set_timer_callback
    rts
; prepare to erase some more
  + lda #1
    ldy #1
    jsr start_timer
    ldcay erase_screen_before_final_text
    jsr set_timer_callback
    rts
.endp

.proc print_final_words
; print final words
    ldy #$21
    lda #$86
    ldx #19
    jsr begin_ppu_string
    ldy #0
  - lda @@final_words_0,y
    jsr put_ppu_string_byte
    iny
    cpy #19
    bne -
    jsr end_ppu_string

    ldy #$21
    lda #$C8
    ldx #15
    jsr begin_ppu_string
    ldy #0
  - lda @@final_words_1,y
    jsr put_ppu_string_byte
    iny
    cpy #15
    bne -
    jsr end_ppu_string

; set attrib data
    ldy #$23
    lda #$D9
    ldx #$46
    jsr begin_ppu_string
    lda #$FF
    jsr put_ppu_string_byte
    jsr end_ppu_string

; prepare to fade in final words
    lda #12
    ldy #10
    jsr start_timer
    ldcay fade_in_final_words
    jsr set_timer_callback
    rts
.charmap "moon.tbl"
@@final_words_0:
.char "EVERYTHING IS GOING"
@@final_words_1:
.char "TO BE OK NOW..."
.endp

.proc fade_in_final_words
; set the palette entries
    lda #$02
    sta palette+13
    lda #$12
    sta palette+14
    lda #$22
    sta palette+15
; fade
    lda #13
    ldy #15
    jsr set_fade_range
    lda #16
    jsr set_fade_delay
    jsr start_fade_from_black
; once the fade is done, we are DONE TOO!
    rts
.endp

.proc noop
    rts
.endp

.proc test_cycle
    jsr update_timers
    jsr reset_sprites
    jsr iterate_objects
    progbuf_load test_cycle
    jmp progbuf_push
.endp

can_object_move_up:
can_object_move_left:
can_object_move_right:
    clc
    rts

can_object_move_down:
    jsr get_object_pos_y
    cmp #176
    rts

object_actions:
TC_SLOT default_object_action

.proc default_object_action
    jsr advance_object_animation
    jsr move_object
    jsr object_pos_to_screen
    jsr render_object
    rts
.endp

animation_loops:
.db 1,14,15,$FF ; rescue plane
.db 4,9,9,9,9,9,9,10,10,10,10,10,11,11,11,12,13,12,11,10,9,$FF ; shooting star
.db 64,7,$FF ; nephew (back)
.db 64,8,$FF ; nephew (front)
.db 64,4,$FF ; cloud still
.db 64,4,4,5,6,6,$FF ; cloud shrinking
.db 64,0,$FF ; scrooge stand
.db 16,1,2,3,2,$FF ; scrooge walk
.db 64,16,$FF ; scrooge jump
.db 10,17,17,18,18,19,19,20,21,22,22,22,23,23,24,25,$FF ; man in the moon coming to life
.db 64,25,$FF ; man in the moon is alive
.db 10,24,23,23,22,22,22,21,20,19,19,18,18,17,17,17,$FF ; man in the moon going to sleep
.db 10,26,26,27,28,29,29,28,27,26,26,26,26,26,26,26,$FF ; man in the moon sleeping

animation_cels:
.dw scrooge_stand_0 ; 0
.dw scrooge_walk_0 ; 1
.dw scrooge_walk_1 ; 2
.dw scrooge_walk_2 ; 3
.dw cloud_0 ; 4
.dw cloud_1 ; 5
.dw cloud_2 ; 6
.dw nephew_0 ; 7
.dw nephew_1 ; 8
.dw shooting_star_0 ; 9
.dw shooting_star_1 ; 10
.dw shooting_star_2 ; 11
.dw shooting_star_3 ; 12
.dw shooting_star_4 ; 13
.dw rescue_plane_0 ; 14
.dw rescue_plane_1 ; 15
.dw scrooge_jump_0 ; 16
.dw man_in_moon_alive_0 ; 17
.dw man_in_moon_alive_1 ; 18
.dw man_in_moon_alive_2 ; 19
.dw man_in_moon_alive_3 ; 20
.dw man_in_moon_alive_4 ; 21
.dw man_in_moon_alive_5 ; 22
.dw man_in_moon_alive_6 ; 23
.dw man_in_moon_alive_7 ; 24
.dw man_in_moon_alive_8 ; 25
.dw man_in_moon_sleep_0 ; 26
.dw man_in_moon_sleep_1 ; 27
.dw man_in_moon_sleep_2 ; 28
.dw man_in_moon_sleep_3 ; 29

scrooge_stand_0:
.db 11
.db $F0,$00,$00,$F4
.db $F0,$01,$00,$FC
.db $F8,$10,$00,$F4
.db $F8,$11,$00,$FC
.db $00,$20,$00,$F4
.db $00,$21,$00,$FC
.db $00,$22,$00,$04
.db $08,$30,$01,$F4
.db $08,$31,$01,$FC
.db $08,$32,$01,$04
.db $FA,$12,$01,$F5

scrooge_walk_0:
.db 11
.db $F0,$00,$00,$F4
.db $F0,$01,$00,$FC
.db $F8,$10,$00,$F4
.db $F8,$11,$00,$FC
.db $00,$40,$00,$F4
.db $00,$41,$00,$FC
.db $00,$42,$00,$04
.db $08,$50,$01,$F4
.db $08,$51,$01,$FC
.db $08,$52,$01,$04
.db $FA,$12,$01,$F5
scrooge_walk_1:
.db 11
.db $EF,$00,$00,$F4
.db $EF,$01,$00,$FC
.db $F7,$10,$00,$F4
.db $F7,$11,$00,$FC
.db $00,$60,$00,$F4
.db $00,$61,$00,$FC
.db $00,$62,$00,$04
.db $08,$70,$01,$F4
.db $08,$71,$01,$FC
.db $08,$72,$01,$04
.db $F9,$12,$01,$F5
scrooge_walk_2:
.db 11
.db $F0,$00,$00,$F4
.db $F0,$01,$00,$FC
.db $F8,$10,$00,$F4
.db $F8,$11,$00,$FC
.db $00,$80,$00,$F4
.db $00,$81,$00,$FC
.db $00,$82,$00,$04
.db $08,$90,$01,$F4
.db $08,$91,$01,$FC
.db $08,$92,$01,$04
.db $FA,$12,$01,$F5

scrooge_jump_0:
.db 12
.db $F0,$00,$00,$F4
.db $F0,$01,$00,$FC
.db $F8,$10,$00,$F4
.db $F8,$08,$00,$FC
.db $F8,$09,$00,$04
.db $00,$17,$01,$F4
.db $00,$18,$00,$FC
.db $00,$19,$01,$04
.db $08,$27,$01,$F4
.db $08,$28,$01,$FC
.db $08,$29,$01,$04
.db $FA,$12,$01,$F5

cloud_0:
.db 15
.db $F0,$C0,$02,$E0
.db $F0,$C1,$02,$E8
.db $F0,$C2,$02,$F0
.db $F0,$C3,$02,$F8
.db $F0,$C4,$02,$00
.db $F8,$D0,$02,$E0
.db $F8,$D1,$02,$E8
.db $F8,$D2,$02,$F0
.db $F8,$D3,$02,$F8
.db $F8,$D4,$02,$00
.db $00,$E0,$02,$E0
.db $00,$E1,$02,$E8
.db $00,$E2,$02,$F0
.db $00,$E3,$02,$F8
.db $00,$E4,$02,$00
cloud_1:
.db 8
.db $F4,$C5,$02,$E0
.db $F4,$C6,$02,$E8
.db $F4,$C7,$02,$F0
.db $F4,$C8,$02,$F8
.db $FC,$D5,$02,$E0
.db $FC,$D6,$02,$E8
.db $FC,$D7,$02,$F0
.db $FC,$D8,$02,$F8
cloud_2:
.db 3
.db $F8,$C9,$02,$E0
.db $F8,$CA,$02,$E8
.db $F8,$CB,$02,$F0

nephew_0: ; back
.db 7
.db $F4,$05,$03,$F8
.db $F4,$06,$03,$00
.db $FC,$15,$03,$F8
.db $FC,$16,$03,$00
.db $04,$25,$01,$F8
.db $04,$26,$01,$00
.db $04,$35,$03,$FA
nephew_1: ; front
.db 8
.db $F4,$03,$03,$F8
.db $F4,$04,$03,$00
.db $FC,$13,$03,$F8
.db $FC,$14,$03,$00
.db $04,$23,$01,$F8
.db $04,$24,$01,$00
.db $FC,$33,$01,$F8
.db $04,$34,$03,$FA

shooting_star_0:
.db 1
.db $FC,$F0,$03,$FC
shooting_star_1:
.db 1
.db $FC,$F1,$03,$FC
shooting_star_2:
.db 1
.db $FC,$F2,$03,$FC
shooting_star_3:
.db 1
.db $FC,$F3,$03,$FC
shooting_star_4:
.db 1
.db $FC,$F4,$03,$FC

rescue_plane_0:
.db 8
.db $F8,$A0,$02,$F0
.db $F8,$A1,$02,$F8
.db $F8,$A2,$02,$00
.db $F8,$A3,$02,$08
.db $00,$B0,$02,$F0
.db $00,$B1,$02,$F8
.db $00,$B2,$02,$00
.db $00,$B3,$02,$08
rescue_plane_1:
.db 8
.db $F8,$A4,$02,$F0
.db $F8,$A1,$02,$F8
.db $F8,$A2,$02,$00
.db $F8,$A3,$02,$08
.db $00,$B4,$02,$F0
.db $00,$B1,$02,$F8
.db $00,$B2,$02,$00
.db $00,$B3,$02,$08

man_in_moon_alive_0:
.db 2
.db $F8,$0A,$01,$F8
.db $F8,$0A,$01,$08
man_in_moon_alive_1:
.db 2
.db $F8,$0B,$01,$F8
.db $F8,$0B,$01,$08
man_in_moon_alive_2:
.db 2
.db $F8,$0C,$01,$F8
.db $F8,$0C,$01,$08
man_in_moon_alive_3:
.db 2
.db $F8,$0D,$01,$F8
.db $F8,$0D,$01,$08
man_in_moon_alive_4:
.db 2
.db $F8,$0E,$01,$F8
.db $F8,$0E,$01,$08
man_in_moon_alive_5:
.db 2
.db $F8,$0F,$01,$F8
.db $F8,$0F,$01,$08
man_in_moon_alive_6:
.db 3
.db $F8,$0F,$01,$F8
.db $F8,$0F,$01,$08
.db $06,$1A,$01,$00
man_in_moon_alive_7:
.db 4
.db $F8,$0F,$01,$F8
.db $F8,$0F,$01,$08
.db $06,$1B,$01,$FC
.db $06,$1C,$01,$04
man_in_moon_alive_8:
.db 5
.db $F8,$0F,$01,$F8
.db $F8,$0F,$01,$08
.db $06,$1D,$01,$F8
.db $06,$1E,$01,$00
.db $06,$1F,$01,$08

man_in_moon_sleep_0:
.db 3
.db $F8,$0B,$01,$F8
.db $F8,$0B,$01,$08
.db $06,$2A,$01,$00
man_in_moon_sleep_1:
.db 3
.db $F8,$0B,$01,$F8
.db $F8,$0B,$01,$08
.db $06,$2B,$01,$00
man_in_moon_sleep_2:
.db 3
.db $F8,$0B,$01,$F8
.db $F8,$0B,$01,$08
.db $06,$2C,$01,$00
man_in_moon_sleep_3:
.db 3
.db $F8,$0B,$01,$F8
.db $F8,$0B,$01,$08
.db $06,$2D,$01,$00

.end
