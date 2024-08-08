#!/bin/sh
echo Arguments: $#
if [ "$#" -eq 0 ]; then
    loops=1
    delay=1
elif [ "$#" -eg 1 ]; then
    loops=$1
    delay=10
else
    loops=$1
    delay=$2
fi
echo Loops: $loops
echo Delay: $delay

for i in {1..10}
do

    echo PLLStatus
    ./devmem2 0xF9102080
    echo ClockCount_AXI
    ./devmem2 0xF9102084
    echo ClockCount DSP
    ./devmem2 0xF9102088
    echo ClockCount JESDFrame
    ./devmem2 0xF910208C
    echo ClockCount JESDXCVR
    ./devmem2 0xF9102090
done
