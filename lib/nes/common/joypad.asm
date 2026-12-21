; Description:
; Reads joypad.

.include "joypad.h"

.dataseg

.public joypad0         .joypad
.ifndef NO_JOYPAD1
.public joypad1         .joypad
.endif
.public joypad0_posedge .joypad
.ifndef NO_JOYPAD1
.public joypad1_posedge .joypad
.endif

.codeseg

.public read_joypad
.proc read_joypad
    poll_controller JOYPAD0_IO_REG, joypad0, joypad0_posedge
    rts
.endp

.ifndef NO_JOYPAD1
.public read_joypad1
.proc read_joypad1
    poll_controller JOYPAD1_IO_REG, joypad1, joypad1_posedge
    rts
.endp
.endif

.end
