#!/bin/sh
echo Build Year/Day/Month
./devmem2 0xF9101800
echo Flags/Hours/Minutes/Seconds
./devmem2 0xF9101804
