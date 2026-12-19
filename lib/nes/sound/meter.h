.ifndef METER_H
.define METER_H

; Read-only channel state accessors for visual sound meters.
; All procedures take A = tonal channel index (0..3).
.extrn sound_get_channel_volume:proc
.extrn sound_get_channel_instrument:proc
.extrn sound_get_channel_period:proc

.endif  ; !METER_H
