ram{start=$000,end=$1C0}
ram{start=$200,end=$800}

# PRG bank (16 KiB)
bank{size=$4000,origin=$C000}

pad{origin=$E800}
link{file=dmcdata.o}
