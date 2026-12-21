ram{start=$000,end=$1C0}
ram{start=$200,end=$800}

output{file=MoonMagic.nes}

# iNES header
copy{file=header.bin}

# PRG bank (32 KiB NROM-256)
bank{size=$8000,origin=$8000}

link{file=progbuf.o}
link{file=bitmasktable.o}
link{file=sprite.o}
link{file=tablecall.o}
link{file=joypad.o}
link{file=ppu.o}
link{file=ppuwrite.o}
link{file=ppubuffer.o}
link{file=irq.o}
link{file=nmi.o}
link{file=reset.o}
link{file=periodtable.o}
link{file=volumetable.o}
link{file=envelope.o}
link{file=effect.o}
link{file=tonal.o}
link{file=dmc.o}
link{file=mixer.o}
link{file=sequencer.o}
link{file=sound.o}
link{file=palette.o}
link{file=timer.o}
link{file=fade.o}
link{file=object.o}
link{file=movement.o}
link{file=animator.o}
link{file=main.o}
link{file=songtable.o}
link{file=song.o}

pad{origin=$F700}
link{file=dmcdata.o}

pad{origin=$FFFA}
link{file=vectors.o}

# CHR bank (8 KiB)
bank{size=$2000}
copy{file=graphics.chr}
