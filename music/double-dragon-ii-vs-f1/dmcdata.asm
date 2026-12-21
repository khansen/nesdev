.codeseg

sample0:
.incbin "bassdrum.dmc"
.public sample0_end
sample0_end:
.rept 63
    .db 0
.endm

; The ROM's second fetch began 48 bytes before the old clap file.
; Store that exact stream independently at the aligned address.
sample1:
.incbin "clap.dmc"
sample1_end:

.public dmc_sample_table
.public dmc_sample_table_end
dmc_sample_table:
.db $0F,$48,(sample0-$C000)/64,(sample0_end-sample0-1)/16
.db $0F,$48,(sample1-$C000)/64,(sample1_end-sample1-1)/16
dmc_sample_table_end:

.end
