#!/usr/bin/env python
import sys
# devmem is from https://github.com/kylemanna/pydevmem/tree/master
# and should be installed in a virtualenv
import devmem
# dbe_proto_top_consts.py needs to be dumped in the local directory to match the loaded FPGA build
# it's deliberately not included in revision control
import dbe_proto_top_consts as dbe_mm

class dbe_intf_class:
    def __init__(self, base_addr):
        print(f"Initing Baseaddr = 0x{hex(base_addr)}")
        self.base_addr = base_addr #0xF9100000
        self.mem = devmem.DevMem(self.base_addr, dbe_mm.DBE_PROTO_TOP_SIZE, "/dev/mem", 0)
    def print_ver_info(self):
        print('Checking Versions')
        ver_base = dbe_mm.ADDR_DBE_PROTO_TOP_FPGA_VER
        build_day_month_year=self.mem.read(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR,1)
        build_hh_mm_ss=self.mem.read(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_HH_MM_SS,1)
        build_semantic_ver=self.mem.read(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_SEMANTIC_VERSION,1)
        build_git_hash=self.mem.read(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_GIT_HASH,1)
        print(f"build_day_month_year = {build_day_month_year.hexdump(1)}")
        print(f"build_hh_mm_ss = {build_hh_mm_ss.hexdump(1)}")
        print(f"build_semantic_ver = {build_semantic_ver.hexdump(1)}")
        print(f"build_git_hash = {build_git_hash.hexdump(1)}")
        



if __name__=="__main__":
    print('Running Main')
    dbe=dbe_intf_class(0xF9100000)
    dbe.print_ver_info()

