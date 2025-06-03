# dbe_mmap

This package is intentionally left blank. The contents of siriushdl/sirius_python/sirius_mmap/ needs to be dumped into the local directory to match the loaded FPGA build. It's deliberately not included in revision control in the dbe_scripts repository. It is checked in under siriushdl, but since this script is designed to run on the SoC the loaded FPGA can change siriushdl versions.

## Generating dbe_mmap contents

1. Run /siriushdl/ip/dbe_proto_top/cheby/build_memorymap_1_0.sh if you need to generate updates to the memory map.
   You can skip this step if the correct memory map already exists in /siriushdl/sirius_python/sirius_mmap/.
   
2. Copy contents of /siriushdl/sirius_python/sirius_mmap/ to dbe_scripts/packages/dbe_ip_utils/src/dbe_ip_utils/dbe_mmap/ on the target FPGA.

