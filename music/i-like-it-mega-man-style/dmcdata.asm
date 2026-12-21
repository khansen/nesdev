.codeseg

sample0:
.incbin "bassdrum.dmc"
.public sample0_end
sample0_end:
.rept 127
    .db 0
.endm

; Keep the exact 513 bytes fetched at $FD00 in the original ROM.
sample1:
.incbin "snare.dmc"
sample1_end:

.public dmc_sample_table
.public dmc_sample_table_end
dmc_sample_table:
.db $0F,$00,(sample0-$C000)/64,(sample0_end-sample0-1)/16
.db $0F,$00,(sample1-$C000)/64,(sample1_end-sample1-1)/16
dmc_sample_table_end:

.end
