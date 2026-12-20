ram{start=$000,end=$1C0}
ram{start=$200,end=$800}

# PRG bank (16 KiB)
bank{size=$4000,origin=$C000}

# Keep the snare at $E900 and indexed table reads at $F1C0.
pad{origin=$E7C0}
link{file=dmcdata.o}
