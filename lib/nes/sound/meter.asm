; Description:
; Read-only channel state accessors for visual sound meters.
; Link meter.o only into ROM projects that display channel meters.

.include "mixer.h"

.dataseg

meter_tmp .byte

.codeseg

.public sound_get_channel_volume
.public sound_get_channel_instrument
.public sound_get_channel_period

.extrn volume_table:byte
.extrn sound_status:byte

channel_offsets:
.db 0 * sizeof tonal_state
.db 1 * sizeof tonal_state
.db 2 * sizeof tonal_state
.db 3 * sizeof tonal_state

.ifndef NO_MUTABLE_CHANNELS
channel_mute_masks:
.db $01, $02, $04, $08
.endif

; Returns the effective scaled output volume (0..15) for a tonal channel,
; matching mixer_tick's mute, channel master, envelope, and global master
; volume scaling.
; Params:   A = channel index (0..3)
; Returns:  A = effective volume (0..15)
; Clobbers: X, Y
.proc sound_get_channel_volume
    tay
    ldx channel_offsets,y
.ifndef NO_MUTABLE_CHANNELS
    lda sound_status
    and channel_mute_masks,y
    beq +
    lda #0
    rts
  +
.endif
    lda mixer.envelopes.vol,x
    lsr
    lsr
    lsr
    lsr
    sta meter_tmp
    lda mixer.envelopes.master,x
    and #$F0
    ora meter_tmp
    tay
    lda volume_table,y
    ora mixer.master_vol
    tay
    lda volume_table,y
    rts
.endp

; Returns the current instrument index for a tonal channel.
; Params:   A = channel index (0..3)
; Returns:  A = instrument index
; Clobbers: X, Y
.proc sound_get_channel_instrument
    tay
    ldx channel_offsets,y
    lda mixer.tonals.instrument,x
    rts
.endp

; Returns the current 16-bit period for a tonal channel.
; Params:   A = channel index (0..3)
; Returns:  A = period low byte, Y = period high byte
; Clobbers: X
.proc sound_get_channel_period
    tay
    ldx channel_offsets,y
    lda mixer.tonals.period.lo,x
    ldy mixer.tonals.period.hi,x
    rts
.endp

.end
