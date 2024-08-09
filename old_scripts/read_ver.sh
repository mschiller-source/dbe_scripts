#!/bin/sh
echo Build Year/Day/Month
./devmem2 0xF9101800
echo Flags/Hours/Minutes/Seconds
./devmem2 0xF9101804
echo Build Semantic Version 
./devmem2 0xF9101808
echo Build GIT Hash
./devmem2 0xF910180C
