# Engine allocations only. The cartridge owns $E0..$FF and $400 onward.
ram{start=$000,end=$0E0}
ram{start=$300,end=$400}
output{file=fixed.bin}
# Link at CPU addresses. The builder installs the two outer 8 KiB pages.
bank{size=$8000,origin=$8000}
copy{file=patterns.bin}
link{file=bitmasktable.o}
link{file=tablecall.o}
link{file=periodtable.o}
link{file=volumetable.o}
link{file=envelope.o}
link{file=effect.o}
link{file=tonal.o}
link{file=dmc.o}
link{file=mixer.o}
link{file=sequencer.o}
link{file=sound.o}
link{file=meter.o}
pad{origin=$9000}
copy{file=screens.bin}
pad{origin=$E000}
copy{file=menu.bin}
link{file=player.o}
pad{origin=$FFFA}
link{file=vectors.o}
