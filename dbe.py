#!/usr/bin/env python
import sys
import time
# devmem is from https://github.com/kylemanna/pydevmem/tree/master
# and should be installed in a virtualenv
import devmem

# dbe_proto_top_consts.py needs to be dumped in the local directory to match the loaded FPGA build
# it's deliberately not included in revision control in the dbe_scripts repository
# but is generated in the siriushdl/sirius_python directory by /siriushdl/ip/dbe_proto_top/cheby/build_memorymap_1_0.sh
# (It is checked in under siriushdl, but since this script is designed to run on the SoC the loaded FPGA can change siriushdl versions)
import dbe_proto_top_consts as dbe_mm

import argparse

class dbe_intf_class:
    def __init__(self, base_addr):
        #print(f"Initing Baseaddr = 0x{hex(base_addr)}")
        self.base_addr = base_addr #0xF9100000
        self.mem = devmem.DevMem(self.base_addr, dbe_mm.DBE_PROTO_TOP_SIZE, "/dev/mem", 0)
    def release_axi_reset(self,baseaddr,data=255):
        # This could be customized to control reset order
        reset_status = self.mem.read(baseaddr+dbe_mm.ADDR_AXIMM_RESET_RESETSTATUS,1)
        print(f"Reset Status Pre release Addr = {baseaddr:0>8x} data = {reset_status.data[0]:0>8x}")
        self.mem.write(baseaddr+dbe_mm.ADDR_AXIMM_RESET_RESETCONTROL,[data])
        # In the CocoTB we deliberately waited 1uS here, but in hardware I don't think we need to do anything
        reset_status = self.mem.read(baseaddr+dbe_mm.ADDR_AXIMM_RESET_RESETSTATUS,1)
        print(f"Reset Status Post Release Addr = {baseaddr:0>8x} data = {reset_status.data[0]:0>8x}")
    def release_resets(self):
        # some blocks have their own reset which we probably should release
        print(f"Releasing DC Resets")
        self.release_axi_reset(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_DATACOLLECTOR_RESET)
        print(f"Releasing NCI Resets")
        self.release_axi_reset(dbe_mm.ADDR_DBE_PROTO_TOP_NCI_PROCESSOR+dbe_mm.ADDR_DSP_NCI_SPEC_ANALYZER_NCI_DATA_FIFO+dbe_mm.ADDR_AXIMM_FIFO_FPGA_TO_SW_INPUTRESET)
        # the fifo flags has a reset bit in bit 31, release it.
        print(f"Releasing NCI Fifo Flag Reset")
        self.mem.write(dbe_mm.ADDR_DBE_PROTO_TOP_NCI_PROCESSOR+dbe_mm.ADDR_DSP_NCI_SPEC_ANALYZER_NCI_DATA_FIFO+dbe_mm.ADDR_AXIMM_FIFO_FPGA_TO_SW_FIFO_FLAGS,[0x80000000])

        print(f"Releasing FFT Resets")
        self.release_axi_reset(dbe_mm.ADDR_DBE_PROTO_TOP_FFT_PROCESSOR+dbe_mm.ADDR_MATH_CASPER_WB_FFT_DBE_AXI_FFTRESET)
        print(f"Releasing Input Processor Resets")
        self.release_axi_reset(dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+dbe_mm.ADDR_DBE_INPUT_PROCESSOR_DBEINPUTRESETGEN)    
        print(f"Clock Count Resets")
        self.release_axi_reset(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK+dbe_mm.ADDR_CLOCK_CHECKER_CLKCNTRESET)    

    def enable_jesd(self,baseaddr,sysrefdelay,bitrev):
        print(f"Disabling JESD at 0x{baseaddr:0>8X}")
        data_to_write = [sysrefdelay]
        # Initially ensure that jesd is disabled.
        self.mem.write(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,data_to_write)
        data_to_write = [sysrefdelay + 2**31 + bitrev*2**28]
        print(f"Enabling JESD at 0x{baseaddr:0>8X} with 0x{data_to_write[0]:0>8X}")
        # Enable JESD with the asked for Sysref Delay
        self.mem.write(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,data_to_write)

    def check_jesd_status(self,baseaddr,clearerror):
        print(f"Checking Current JESD Status for JESD addr 0x{baseaddr:0>8X}")
        jesd_status_reg=self.mem.read(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,8)
        print(f"JESDControl = 0x{jesd_status_reg.data[0]:0>8X}")
        print(f"LaneLock = 0x{jesd_status_reg.data[1]:0>8X}")
        print(f"FrameLock = 0x{jesd_status_reg.data[2]:0>8X}")
        print(f"FrameCRCError = 0x{jesd_status_reg.data[3]:0>8X}")
        print(f"FrameBITError = 0x{jesd_status_reg.data[4]:0>8X}")
        print(f"LaneFIFO_OVF = 0x{jesd_status_reg.data[5]:0>8X}")
        print(f"LaneFIFO_UF = 0x{jesd_status_reg.data[6]:0>8X}")
        print(f"JESDParseErrors = 0x{jesd_status_reg.data[7]:0>8X}")
        lane_fifo_count_reg = self.mem.read(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_LANEFIFO_0,8)
        for fifoidx in range(8):
            print(f"Lane {fifoidx} FifoCount = 0x{lane_fifo_count_reg.data[fifoidx]:0>8X}")
        if clearerror==1:
            # Ack errors we found on Or'clear registers
            for idx in range(3,8):
                cur_control = jesd_status_reg.data[idx]
                self.mem.write(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL+idx*4,[cur_control])

    def print_ver_info(self):
        #print('Checking Versions')
        ver_base = dbe_mm.ADDR_DBE_PROTO_TOP_FPGA_VER
        versions=self.mem.read(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR,4) #assumes all interesting registers are in the first 4 registers
        #print(f"build_day_month_year = {build_day_month_year.hexdump(4)}")
        #print(f"build_hh_mm_ss = {build_hh_mm_ss.hexdump(4)}")
        #print(f"build_semantic_ver = {build_semantic_ver.hexdump(4)}")
        #print(f"build_git_hash = {build_git_hash.hexdump(4)}")
        
        # Print the Raw Data, beside decoded versions of Build Time 
        vyear = versions.data[0] // 65536
        vday = (versions.data[0] // 256) % 32
        vmonth = (versions.data[0]) % 16
        vhour = (versions.data[1] // 65536) % 32
        vminute = (versions.data[1] // 256) % 64
        vsecond = (versions.data[1] % 64)
        flags = (versions.data[1] >>24)
        #Parse the Branch/autobuild flags
        autobuild = flags % 2
        releasebuild = (flags//2)%2
        devbuild = (flags//4)%2
        mainbuild = (flags//8)%2

        vmajor = (versions.data[2]//65536) % 256
        vminor = (versions.data[2]//256) % 256
        vpatch = versions.data[2] % 256
                  
        print(f"FPGA Version:\ndmy:       0x{versions.data[0]:0>8X}  {vmonth}-{vday}-{vyear} \nhhmmss:    0x{versions.data[1]:0>8X}  {vhour}:{vminute}:{vsecond} \nsemanticv: 0x{versions.data[2]:0>8X}   {vmajor}.{vminor}.{vpatch}\ngithash:   0x{versions.data[3]:0>8X}")
        if autobuild==1:
            print("Automatic Build Detected")
        if releasebuild==1:
            print("Release build detected")
        if devbuild==1:
            print("Dev build detected")
        if mainbuild==1:
            print("Main build detected")
        print("----- ROM Content -----")
        vrom = self.mem.read(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_GITDESCRIBESTRING,256)
        string_to_build = ''
        for tempint in vrom:
            for byteidx in range(4):
                temp_char = tempint % 256
                tempint = tempint>>8
                if temp_char==0:
                    # Don't add null characters to string
                    # we could break out of both loops, but I don't know how to do that..... so this is going to run alot of times as the rom is filled with null characters.. oh well.
                    break                    
                string_to_build = string_to_build + chr(temp_char)
        print(string_to_build)


        #print(type(vrom.data))
        #print(type(vrom.data[0]))



    def estimate_clock_frequency(self,sleeptime_in_seconds):
        print(f"Estimated Clock Frequency over {sleeptime_in_seconds} seconds")
        if sleeptime_in_seconds>4:
            print('Possible uncorrected counter overflows!')
        start_status=self.mem.read(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK,7)
        time.sleep(sleeptime_in_seconds)
        end_status=self.mem.read(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK,7)
        print(f"StartPllStatus = 0x{start_status.data[0]:0>8X}\nEndPllStatus   = 0x{start_status.data[0]:0>8X}")
        if end_status.data[1]<start_status.data[1]:
            #print(f"Wrapping!")
            tend=int(end_status.data[1])+2**32
            tstart=int(start_status.data[1])
        else:
            tend=int(end_status.data[1])
            tstart=int(start_status.data[1])         
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"AXICountStart = 0x{start_status.data[1]:0>8X}\nAXICountEnd   = 0x{end_status.data[1]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated AXI Clock Frequency = {tcycles_per_second} Expected 100M")

        if end_status.data[2]<start_status.data[2]:
            #print(f"Wrapping!")
            tend=int(end_status.data[2])+2**32
            tstart=int(start_status.data[2])
        else:
            tend=int(end_status.data[2])
            tstart=int(start_status.data[2])            
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"DSPCountStart = 0x{start_status.data[2]:0>8X}\nDSPCountEnd   = 0x{end_status.data[2]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated DSP/2 Clock Frequency = {tcycles_per_second} Expected 275M")

        if end_status.data[3]<start_status.data[3]:
            #print(f"Wrapping!")
            tend=int(end_status.data[3])+2**32
            tstart=int(start_status.data[3])
        else:
            tend=int(end_status.data[3])
            tstart=int(start_status.data[3])            
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"JESDFrameCountStart = 0x{start_status.data[3]:0>8X}\nJESDFrameCountEnd   = 0x{end_status.data[3]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated JESDFrame Clock Frequency = {tcycles_per_second} Expected 200M")

        if end_status.data[4]<start_status.data[4]:
            #print(f"Wrapping!")
            tend=int(end_status.data[4])+2**32
            tstart=int(start_status.data[4])
        else:
            tend=int(end_status.data[4])
            tstart=int(start_status.data[4])           
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"JESDXCVRCountStart = 0x{start_status.data[4]:0>8X}\nJESDXCVRCountEnd   = 0x{end_status.data[4]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated JESDXCVR Clock Frequency = {tcycles_per_second} Expected: 412.5M")       

        if end_status.data[5]<start_status.data[5]:
            #print(f"Wrapping!")
            tend=int(end_status.data[5])+2**32
            tstart=int(start_status.data[5])
        else:
            tend=int(end_status.data[5])
            tstart=int(start_status.data[5])           
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"DDRACountStart = 0x{start_status.data[5]:0>8X}\nDDRACountEnd   = 0x{end_status.data[5]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated DDRA Clock Frequency = {tcycles_per_second} Expected: 333.33M") 

        if end_status.data[6]<start_status.data[6]:
            #print(f"Wrapping!")
            tend=int(end_status.data[6])+2**32
            tstart=int(start_status.data[6])
        else:
            tend=int(end_status.data[6])
            tstart=int(start_status.data[6])           
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"DDRBCountStart = 0x{start_status.data[6]:0>8X}\nDDRBCountEnd   = 0x{end_status.data[6]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated DDRB Clock Frequency = {tcycles_per_second} Expected: 333.33M") 

if __name__=="__main__":
    #print('Running Main')
    parser = argparse.ArgumentParser()
    parser.add_argument("-c", "--clocks", type=int, choices=range(1, 5), help = "Verify Clock Outputs, parameter programs average time")
    parser.add_argument("-v", "--version", action='store_true', help = "Print Versions")
    parser.add_argument("-r", "--release_reset", action='store_true', help = "Release Reset Versions")
    parser.add_argument("-jr","--bit_rev_jesd", type=int, choices=range(4), help="BitReverse JESD")
    parser.add_argument("-ja", "--Enable_JesdA", type=int, choices=range(65536), metavar="[0-65535]",help = "Enable Jesd on port A with sysref delay N")
    parser.add_argument("-jb", "--Enable_JesdB", type=int, choices=range(65536), metavar="[0-65535]",help = "Enable Jesd on port B with sysref delay N")
    parser.add_argument("-sja", "--Status_JesdA", type=int, choices=range(2), help = "Print JESD Status for port A")
    parser.add_argument("-sjb", "--Status_JesdB", type=int, choices=range(2), help = "Print JESD Status for port B")

    dbe=dbe_intf_class(0xF9100000)
    args = parser.parse_args()
    valid_arg=False
    if args.clocks != None:
        dbe.estimate_clock_frequency(int(args.clocks))
        valid_arg=True
    if args.version:
        dbe.print_ver_info()
        valid_arg=True
    if args.release_reset:
        dbe.release_resets()
        valid_arg=True
    jesd_bit_rev = 0
    if args.bit_rev_jesd != None:
        jesd_bit_rev = int(args.bit_rev_jesd)
    if args.Enable_JesdA != None:
        dbe.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,int(args.Enable_JesdA),jesd_bit_rev)
        valid_arg=True
    if args.Enable_JesdB != None:
        dbe.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,int(args.Enable_JesdB),jesd_bit_rev)
        valid_arg=True
    if args.Status_JesdA != None:
        dbe.check_jesd_status(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,int(args.Status_JesdA))
        valid_arg=True
    if args.Status_JesdB != None:
        dbe.check_jesd_status(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,int(args.Status_JesdA))
        valid_arg=True
    if valid_arg==False:
        parser.print_help(sys.stderr)
                  

