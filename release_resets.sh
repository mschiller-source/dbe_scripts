#!/bin/sh

# Read/write the Datacollector AXI Reset
echo -e "\nReading Datacollector Axi Reset Control Register\n"
./devmem2 0xF9102000
echo -e "\nReading Datacollector Axi Reset Status Register\n"
./devmem2 0xF9102004
# Release all the resets in the Datacollector
echo -e "\nReleasing Datacollector Axi Reset\n"
./devmem2 0xF9102000 w 0xFF
echo -e "\nReading Datacollector Axi Reset Control Register\n"
./devmem2 0xF9102000
echo -e "\nReading Datacollector Axi Reset Status Register\n"
./devmem2 0xF9102004

# Read/write the NCI AXI Reset
echo -e "\nReading NCI Axi Reset Control Register\n"
./devmem2 0xF9101060
echo -e "\nReading NCI Axi Reset Status Register\n"
./devmem2 0xF9101064
# Release all the resets in the Datacollector
echo -e "\nReleasing NCI Axi Reset\n"
./devmem2 0xF9101060 w 0xFF
echo -e "\nReading NCI Axi Reset Control Register\n"
./devmem2 0xF9101060
echo -e "\nReading NCI Axi Reset Status Register\n"
./devmem2 0xF9101064

# Release the NCI FIFO Reset
echo -e "\nReading NCI Data FIFO Flags Register\n"
./devmem2 0xF910106C
echo -e "\nReleasing NCI Data FIFO Flags Reset\n"
./devmem2 0xF910106C w 0x80000000
echo -e "\nReading NCI Data FIFO Flags Register\n"
./devmem2 0xF910106C

# Read/write the FFT AXI Reset
echo -e "\nReading FFT Axi Reset Control Register\n"
./devmem2 0xF9101000
echo -e "\nReading FFT Axi Reset Status Register\n"
./devmem2 0xF9101004
# Release all the resets in the FFT
echo -e "\nReleasing FFT Axi Reset\n"
./devmem2 0xF9101000 w 0xFF
echo -e "\nReading FFT Axi Reset Control Register\n"
./devmem2 0xF9101000
echo -e "\nReading FFT Axi Reset Status Register\n"
./devmem2 0xF9101004


# Read/write the InputProc AXI Reset
echo -e "\nReading InputProc Axi Reset Control Register\n"
./devmem2 0xF9100800
echo -e "\nReading InputProc Axi Reset Status Register\n"
./devmem2 0xF9100804
# Release all the resets in the FFT
echo -e "\nReleasing InputProc Axi Reset\n"
./devmem2 0xF9100800 w 0xFF
echo -e "\nReading InputProc Axi Reset Control Register\n"
./devmem2 0xF9100800
echo -e "\nReading InputProc Axi Reset Status Register\n"
./devmem2 0xF9100804
