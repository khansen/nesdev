; Description:
; Handles pattern commands for channels 0,1,2,3.

.include <common/tablecall.h>
.include "mixer.h"
.include "track.h"

.dataseg

global_transpose .db

.public global_transpose

play_note_callback .ptr

.codeseg

.public process_tonal_pattern_byte
.public set_play_note_callback

.extrn mixer:mixer_state
.extrn table_call:proc
.extrn fetch_pattern_byte:proc
.extrn set_track_speed:proc
.extrn set_all_tracks_speed:proc
.extrn period_table_lo:byte
.extrn period_table_hi:byte
.extrn instrument_table:ptr
.extrn tracks:track_state

; Processes one byte received on channel.
; Params:   A = byte
;           X = offset of channel data
; Returns: CF = 0 if stop processing pattern data
.proc process_tonal_pattern_byte
    cmp     #$B0
    bcc     is_note
    cmp     #$C0
    bcc     is_set_instrument_command
    cmp     #$D0
    bcc     is_set_speed_command
    cmp     #$E0
    bcc     is_set_volume_command
    cmp     #$F0
    and     #$0F
    bcs     is_other_command
    ; set effect + param
.ifndef SOUND_ARPEGGIO_RESET_CMD
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    ldy     mixer.tonals.effect.kind,x
    sta     mixer.tonals.effect.kind,x
    ora     #0
    beq     +
    tya
    pha
.else
    sta     mixer.tonals.effect.kind,x
    beq     +
.endif
.else
    sta     mixer.tonals.effect.kind,x
    beq     +
.endif
    jsr     fetch_pattern_byte
    sta     mixer.tonals.effect.slide.amount,x      ; this is a union
.ifdef SOUND_LEGACY_EFFECT_HANDLER
.ifdef SOUND_ARPEGGIO_RESET_CMD
    lda     mixer.tonals.effect.kind,x
    cmp     #ARPEGGIO_EFFECT
    bne     @@leg_no_arp_c
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@leg_no_arp_c:
.else
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    pla
    tay
    lda     mixer.tonals.effect.kind,x
    cmp     #ARPEGGIO_EFFECT
    bne     @@leg_no_arp_f
    cpy     #ARPEGGIO_EFFECT
    beq     @@leg_no_arp_f
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@leg_no_arp_f:
.endif
.endif
    ldy     mixer.tonals.effect.kind,x
    cpy     #CUT_EFFECT
    bne     @@legacy_effect_init
    lda     #0
    sta     mixer.tonals.effect.vibrato.pos,x
    beq     +
    @@legacy_effect_init:
.ifdef SOUND_ISOLATED_VIBRATO_DELAY
    cpy     #VIBRATO_EFFECT
    bne     @@legacy_zero_state
    jsr     load_instrument_vibrato_delay
    sta     mixer.tonals.effect.vibrato.counter,x
    lda     #0
    sta     mixer.tonals.effect.vibrato.pos,x
    beq     +
    @@legacy_zero_state:
    lda     #0
    sta     mixer.tonals.effect.vibrato.counter,x
    sta     mixer.tonals.effect.vibrato.pos,x
.else
    lda     mixer.tonals.effect.vibrato.delay,x
    sta     mixer.tonals.effect.vibrato.counter,x
    sta     mixer.tonals.effect.vibrato.pos,x
.endif
.else
.ifdef SOUND_ISOLATED_VIBRATO_DELAY
.ifndef SOUND_ARPEGGIO_RESET_CMD
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    pla
.endif
.endif
    jsr     init_effect_state
.else
.ifdef SOUND_ARPEGGIO_RESET_CMD
    lda     mixer.tonals.effect.kind,x
    cmp     #ARPEGGIO_EFFECT
    bne     @@no_cmd_arp
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@no_cmd_arp:
.else
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    pla
    tay
    lda     mixer.tonals.effect.kind,x
    cmp     #ARPEGGIO_EFFECT
    bne     @@no_fresh_arp
    cpy     #ARPEGGIO_EFFECT
    beq     @@no_fresh_arp
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@no_fresh_arp:
.endif
.endif
    lda     #0
    ldy     mixer.tonals.effect.kind,x
    cpy     #VIBRATO_EFFECT
    bne     @@check_cut
    sta     mixer.tonals.effect.vibrato.counter,x
    beq     +
    @@check_cut:
    cpy     #CUT_EFFECT
    bne     +
    sta     mixer.tonals.effect.vibrato.pos,x
.endif
.endif
  + sec
    rts

    is_set_instrument_command:
    and     #$0F ; instrument in lower 4 bits
    jsr     set_instrument
    sec
    rts

    is_set_speed_command:
    and     #$0F ; new speed - 1 in lower 4 bits
.ifndef NO_SPEED_ADJUSTMENT
    adc     #1
.endif
    jsr     set_speed
    sec
    rts

    is_set_volume_command:
    and     #$0F
    asl : asl : asl : asl
    ora     #1 ; indicates that volume was explicitly set
    sta     mixer.envelopes.master,x
    sec
    rts

    is_other_command:
    jsr     go_command
    sec
    rts

    is_note:
    clc
    adc     tracks.pattern.transpose,x
    adc     global_transpose
    pha
    lda     #$80
    sta     mixer.tonals.square.period_save,x ; this is a union
    lda     mixer.envelopes.master,x
    lsr     ; CF=1 if the volume has been overridden by a previous volume command
    bcs     +
    lda     #$78
  + asl
    sta     mixer.envelopes.master,x
    lda     #ENV_RESET
    sta     mixer.envelopes.phase,x             ; volume envelope phase = init
    lda     #0
    sta     mixer.tonals.effect.vibrato.pos,x        ; reset vibrato position
.ifdef SOUND_ISOLATED_VIBRATO_DELAY
    jsr     load_instrument_vibrato_delay
.else
    lda     mixer.tonals.effect.vibrato.delay,x
.endif
    sta     mixer.tonals.effect.vibrato.counter,x          ; reset vibrato delay
.ifdef SOUND_ARPEGGIO_RESET_CMD
    ldy     mixer.tonals.effect.kind,x
    cpy     #ARPEGGIO_EFFECT
    bne     @@no_note_arp_c
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@no_note_arp_c:
    pla
.else
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    ldy     mixer.tonals.effect.kind,x
    cpy     #ARPEGGIO_EFFECT
    bne     @@no_note_arp_f
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@no_note_arp_f:
    pla
.else
    pla
    ldy     mixer.tonals.effect.kind,x
.endif
.endif
    cpy     #PORTAMENTO_EFFECT  ; if slide parameter present...
    beq     init_slide          ; ... slide from old to new note
; no slide, set new period immediately
    sta     mixer.tonals.period_index,x
    tay
    lda     period_table_lo,y
    sta     mixer.tonals.period.lo,x
    lda     period_table_hi,y
    sta     mixer.tonals.period.hi,x
; channel-specific init
; ### consider making a plain effect
    lda     mixer.tonals.square.duty_ctrl,x
    pha
    and     #$C0 ; initial duty cycle
    sta     mixer.tonals.square.duty,x
    pla
    and     #$0C
    lsr : lsr ; initial counter
    sta     mixer.tonals.square.counter,x
;
    txa
    pha
    jsr call_play_note_callback
    pla
    tax
    clc
    rts

    init_slide:
    cmp     mixer.tonals.period_index,x              ; CF = slide direction (0=down,1=up)
    sta     mixer.tonals.period_index,x
    tay
    lda     period_table_lo,y
    sta     mixer.tonals.effect.portamento.target.lo,x
    lda     period_table_hi,y
    sta     mixer.tonals.effect.portamento.target.hi,x
;
    lda     #$40
    rol     ; bit 0 = slide direction
    sta     mixer.tonals.effect.portamento.ctrl,x
    rts
.endp

.proc set_play_note_callback
    sta play_note_callback.lo
    sty play_note_callback.hi
    rts
.endp

.proc call_play_note_callback
    jmp [play_note_callback]
.endp

; Processes a channel command.

.proc go_command
    jsr     table_call
TC_SLOT set_instr_command
TC_SLOT release_command
TC_SLOT set_speed_command
TC_SLOT end_row_command
.endp

; Sets instrument.

set_instr_command:
    jsr     fetch_pattern_byte
; fall-through
.proc set_instrument
    sta     mixer.tonals.instrument,x
    asl
    asl
    asl                     ; each instrument is 8 bytes long
    tay
    lda     [instrument_table],y
    sta     mixer.envelopes.ptr.lo,x
    iny
    lda     [instrument_table],y
    sta     mixer.envelopes.ptr.hi,x
    iny
.ifndef SOUND_ISOLATED_VIBRATO_DELAY
    lda     [instrument_table],y
    sta     mixer.tonals.effect.vibrato.delay,x
.else
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
.endif
    iny
    lda     [instrument_table],y
    sta     mixer.tonals.effect.kind,x
    iny
    lda     [instrument_table],y
    sta     mixer.tonals.effect.slide.amount,x
    iny
    lda     [instrument_table],y
    sta     mixer.tonals.square.duty_ctrl,x ; this is a union
.ifdef SOUND_ISOLATED_VIBRATO_DELAY
.ifndef SOUND_LEGACY_EFFECT_HANDLER
.ifndef SOUND_ARPEGGIO_RESET_CMD
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    lda     #0
.endif
.endif
    jmp     init_effect_state
.else
    rts
.endif
.else
.ifdef SOUND_ARPEGGIO_RESET_CMD
    ldy     mixer.tonals.effect.kind,x
    cpy     #ARPEGGIO_EFFECT
    bne     @@no_inst_arp_c
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@no_inst_arp_c:
.else
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    ldy     mixer.tonals.effect.kind,x
    cpy     #ARPEGGIO_EFFECT
    bne     @@no_inst_arp_f
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
    @@no_inst_arp_f:
.endif
.endif
    rts
.endif
.endp

.ifdef SOUND_ISOLATED_VIBRATO_DELAY
.ifndef SOUND_LEGACY_EFFECT_HANDLER
; Initializes effect-specific state for mixer.tonals.effect.kind,x.
; Params:   X = offset of tonal channel
;           (if SOUND_ARPEGGIO_RESET_FRESH without CMD: A = previous effect kind)
.proc init_effect_state
.ifndef SOUND_ARPEGGIO_RESET_CMD
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    tay
.endif
.endif
    lda     mixer.tonals.effect.kind,x
    cmp     #VIBRATO_EFFECT
    bne     @@not_vib
    jsr     load_instrument_vibrato_delay
    sta     mixer.tonals.effect.vibrato.counter,x
    rts
    @@not_vib:
    cmp     #CUT_EFFECT
    bne     @@not_cut
    lda     #0
    sta     mixer.tonals.effect.vibrato.pos,x
    rts
    @@not_cut:
.ifdef SOUND_ARPEGGIO_RESET_CMD
    cmp     #ARPEGGIO_EFFECT
    bne     @@done
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
.else
.ifdef SOUND_ARPEGGIO_RESET_FRESH
    cmp     #ARPEGGIO_EFFECT
    bne     @@done
    cpy     #ARPEGGIO_EFFECT
    beq     @@done
    lda     #0
    sta     mixer.tonals.effect.arpeggio.pos,x
.endif
.endif
    @@done:
    rts
.endp
.endif

; Loads the authored vibrato delay (offset 2 in the 8-byte instrument record)
; for channel X without reading the shared effect union byte.
; Params:   X = offset of tonal channel
; Returns:  A = authored vibrato delay
; Destroys: Y
.proc load_instrument_vibrato_delay
    lda     mixer.tonals.instrument,x
    asl
    asl
    asl
    ora     #2
    tay
    lda     [instrument_table],y
    rts
.endp
.endif

; Disables volume envelope looping.

.proc release_command
    lda     #1
    sta     mixer.envelopes.hold,x
    rts
.endp

; Sets the speed.

set_speed_command:
    jsr     fetch_pattern_byte
.ifndef NO_SPEED_ADJUSTMENT
    clc
    adc #1
.endif
; fall-through
.proc set_speed
; ### this is buggy
.if 0
    jsr     set_track_speed
.else
    jsr     set_all_tracks_speed
.endif
    rts
.endp

; this command is used when there is no note for the row, only commands
.proc end_row_command
    lda     mixer.envelopes.master,x
    and     #$FE
    sta     mixer.envelopes.master,x
    pla
    pla
    clc
    rts
.endp

.end
