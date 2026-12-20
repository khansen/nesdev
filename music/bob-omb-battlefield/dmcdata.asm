sample0:
.incbin "adjusted_quiet_x2.dmc"
sample0_end:
; Align the next DMC start to 64 bytes.
.rept 16
    .db 0
.endm
sample1:
.incbin "clap.dmc"
sample1_end:
; Align the next DMC start to 64 bytes.
.rept 31
    .db 0
.endm
sample2:
.incbin "Kirby_$FE80.dmc"
sample2_end:

.public dmc_sample_table
.public dmc_sample_table_end
dmc_sample_table:
.db $0F,$48,(sample0-$C000)/64,(sample0_end-sample0)/16-1 ; 0=bass drum
.db $0F,$48,(sample1-$C000)/64,(sample1_end-sample1)/16-1 ; 1=snare drum
.db $0F,$48,(sample2-$C000)/64,(sample2_end-sample2)/16-1 ; 2=conga
dmc_sample_table_end:
