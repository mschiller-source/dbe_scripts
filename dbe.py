#!/usr/bin/env python
import sys
import time
import os
import mmap

# dbe_proto_top_consts.py needs to be dumped in the local directory to match the loaded FPGA build
# it's deliberately not included in revision control in the dbe_scripts repository
# but is generated in the siriushdl/sirius_python directory by /siriushdl/ip/dbe_proto_top/cheby/build_memorymap_1_0.sh
# (It is checked in under siriushdl, but since this script is designed to run on the SoC the loaded FPGA can change siriushdl versions)
import dbe_proto_top_consts as dbe_mm
import struct
import argparse

class dbe_intf_class:
    def __init__(self, base_addr):
        #print(f"Initing Baseaddr = 0x{hex(base_addr)}")
        self.base_addr = base_addr #0xF9100000
        self.fd = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
        self.mapping = mmap.mmap(self.fd, 2**20, flags=mmap.MAP_SHARED, prot=(mmap.PROT_READ | mmap.PROT_WRITE), offset=self.base_addr)
        self.mv = memoryview(self.mapping)

    def write_reg32(self,address,data):
        for i in range(len(data)):
            mv_as_int32 = self.mv.cast('I')  # Note "I" works as intended, "L" still results in duplicate writes; "LL" is not an option
            mv_as_int32[i+(address // 4)] = data[i]
    
    def read_reg32(self,address,num_words):
        self.mapping.seek(address)
        read_bytes = self.mapping.read(num_words*4)
        fmt = "<%dI" % (num_words)
        data = list(struct.unpack(fmt, read_bytes))
        return data
        #mv_as_int32 = self.mv.cast('I')
        #data = []
        #for i in range(num_words):
        #    idx_to_read = (address//4)+i
        #    #print(f'Attempting read {i} from address {idx_to_read*4}')
        #    datatmp = mv_as_int32[idx_to_read]
        #    data.append(datatmp)
        #return data
    def read_bytes(self,address,num_bytes):
        self.mapping.seek(address)
        read_bytes = self.mapping.read(num_bytes)    
        return read_bytes   

    def release_axi_reset(self,baseaddr,data=255):
        # This could be customized to control reset order
        reset_status = self.read_reg32(baseaddr+dbe_mm.ADDR_AXIMM_RESET_RESETSTATUS,1)
        print(f"Reset Status Pre release Addr = {baseaddr:0>8x} data = {reset_status[0]:0>8x}")
        self.write_reg32(baseaddr+dbe_mm.ADDR_AXIMM_RESET_RESETCONTROL,[data])
        # In the CocoTB we deliberately waited 1uS here, but in hardware I don't think we need to do anything
        reset_status = self.read_reg32(baseaddr+dbe_mm.ADDR_AXIMM_RESET_RESETSTATUS,1)
        print(f"Reset Status Post Release Addr = {baseaddr:0>8x} data = {reset_status[0]:0>8x}")
    
    def check_ddr_busy(self):
        busy_flag = 1
        wait_idx=0
        while busy_flag>0:
            if wait_idx%10==9:
                print(f"Waiting for Ram to be not busy")
            ctrl_reg = self.read_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1,1)
            busy_flag = (ctrl_reg[0] & dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_BUSY_FLAG) >> dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_BUSY_FLAG_OFFSET
            wait_idx=wait_idx+1
            #print(f"waitidx = {wait_idx}")

    def write_extddr(self,address:int,bytes_to_write:bytes, ram_to_test:int):
        #print(f"write_extddr called  address={address} bytes_to_write={len(bytes_to_write)} ram_to_test={ram_to_test}")
        # The write interface is always 512-bits, we zero extend any data to a 512-byte boundary
        bytes_written = 0
        cur_address = address
        while len(bytes_to_write)>bytes_written:
            # Verify not busy
            #self.check_ddr_busy()
            #if bytes_written%(2**16)==0:
                #print(f"write_extddr: Bytes Written = {bytes_written}")
            # Write new data to write data registers
            if len(bytes_to_write)>=(bytes_written+64):
                burst_bytes = bytes_to_write[bytes_written:bytes_written+64]
                #print(f"Bursting of len {len(burst_bytes)}")
                self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTDATAW_0_HOSTWRITEDATA,struct.unpack("I"*(len(burst_bytes)//4),burst_bytes))
                bytes_written = bytes_written + 64
            else:
                bytes_to_extend = 64 - (len(bytes_to_write)-bytes_written)
                burst_bytes = bytes_to_write[bytes_written:len(bytes_to_write)]
                #print(f"Bursting of len {len(burst_bytes)} being extended by {bytes_to_extend}")
                burst_bytes += bytes(bytes_to_extend)
                self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTDATAW_0_HOSTWRITEDATA,struct.unpack("I"*(len(burst_bytes)//4),burst_bytes))
                bytes_written = bytes_written + 64
            #Execute the actual write
            low_address = cur_address % (2**32)
            self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL0,[low_address])
            ctrl_word = cur_address >> 32
            if ctrl_word>=1024:
                raise AssertionError
            # set the write flag
            ctrl_word = ctrl_word + 2**dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_RW_FLAG_OFFSET
            # set the ram flag
            if ram_to_test>1:
                raise AssertionError
            if ram_to_test<0:
                raise AssertionError
            ctrl_word = ctrl_word + ram_to_test*(2**dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_RAMSELECT_OFFSET)
            self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1,[ctrl_word])
            cur_address = cur_address + 64
        #print(f"write_extddr: Bytes Written = {bytes_written}")
        
        
    def read_extddr(self,address:int, bytes_to_read:int,ram_to_test:int):
        #print(f"read_extddr called  address={address} bytes_to_read={bytes_to_read} ram_to_test={ram_to_test}")
        bytes_left_to_read = bytes_to_read
        #bytes_completed = 0
        cur_address = address
        bytedata = bytes(0)
        while bytes_left_to_read>0:
            #if bytes_completed%(2**16)==0:
            #    print(f"read_extddr: Bytes Completed {bytes_completed} bytes left to read {bytes_left_to_read}")
            # Verify not busy
            #self.check_ddr_busy()
            # read 64 bytes from ram at the cur address
            low_address = cur_address % (2**32)
            self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL0,[low_address])
            ctrl_word = cur_address >> 32
            if ctrl_word>=1024:
                raise AssertionError
            # set the ram flag
            if ram_to_test>1:
                raise AssertionError
            if ram_to_test<0:
                raise AssertionError
            ctrl_word = ctrl_word + ram_to_test*(2**dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_RAMSELECT_OFFSET)
            self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1,[ctrl_word])
            cur_address = cur_address + 64            
            # Verify not busy
            # Verify not busy
            #self.check_ddr_busy()
            # Capture the 64 bytes we've read and convert to bytes
            data = self.read_bytes(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTDATAR_0_HOSTREADDATA,64)
            bytedata += data
            bytes_left_to_read = bytes_left_to_read - 64
            #bytes_completed = bytes_completed + 64
        #print(f"read_extddr: Read Complete")
        return bytedata[0:bytes_to_read]
    
    def write_file_ddr(self,ram_to_test,filename):
        address_to_write = 0
        total_bytes = 0
        t0 = time.time()
        with open(filename,"rb") as f:
            while (bytes_to_write := f.read(2**12)):
                total_bytes = total_bytes + len(bytes_to_write)
                if address_to_write%(2**20)==0:
                    print(f"write_file_ddr: Writing to Address {address_to_write}")
                #print(f"Writing {len(bytes_to_write)} from {filename} to DDR {ram_to_test}")                
                self.write_extddr(address_to_write,bytes_to_write,ram_to_test) 
                address_to_write = address_to_write + len(bytes_to_write)
        t1 = time.time()
        print(f"write_file_ddr: Writing of {filename} to DDR {ram_to_test} complete! Total Bytes written {total_bytes} in {t1-t0} seconds")
    def read_file_ddr(self,ram_to_test,bytes_to_read,filename):
        address_to_read = 0
        t0 = time.time()
        with open(filename,"wb") as f:
            while bytes_to_read>0:
                if bytes_to_read>2**12:
                    bytes_in_burst = 2**12
                else:
                    bytes_in_burst = bytes_to_read
                #print(f"read_file_ddr: Reading {bytes_in_burst} to {filename} from DDR {ram_to_test}")
                if address_to_read%(2**20)==0:
                    print(f"read_file_ddr: Reading from Address {address_to_read}")
                data=self.read_extddr(address_to_read,bytes_in_burst,ram_to_test) 
                address_to_read = address_to_read + bytes_in_burst
                bytes_to_read = bytes_to_read - bytes_in_burst
                #print(type(data))
                #print(type(data[0]))
                f.write(data)
        t1 = time.time()
        print(f"read_file_ddr: Read of DDR {ram_to_test} to {filename} complete in {t1-t0} seconds!")
                           
    def release_resets(self):
        # some blocks have their own reset which we probably should release
        print(f"Releasing DC Resets")
        self.release_axi_reset(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_DATACOLLECTOR_RESET)
        print(f"Releasing NCI Resets")
        self.release_axi_reset(dbe_mm.ADDR_DBE_PROTO_TOP_NCI_PROCESSOR+dbe_mm.ADDR_DSP_NCI_SPEC_ANALYZER_NCI_DATA_FIFO+dbe_mm.ADDR_AXIMM_FIFO_FPGA_TO_SW_INPUTRESET)
        # the fifo flags has a reset bit in bit 31, release it.
        print(f"Releasing NCI Fifo Flag Reset")
        self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_NCI_PROCESSOR+dbe_mm.ADDR_DSP_NCI_SPEC_ANALYZER_NCI_DATA_FIFO+dbe_mm.ADDR_AXIMM_FIFO_FPGA_TO_SW_FIFO_FLAGS,[0x80000000])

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
        self.write_reg32(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,data_to_write)
        data_to_write = [sysrefdelay + 2**31 + bitrev*2**28]
        print(f"Enabling JESD at 0x{baseaddr:0>8X} with 0x{data_to_write[0]:0>8X}")
        # Enable JESD with the asked for Sysref Delay
        self.write_reg32(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,data_to_write)

    def check_jesd_status(self,baseaddr,clearerror):
        print(f"Checking Current JESD Status for JESD addr 0x{baseaddr:0>8X}")
        jesd_status_reg=self.read_reg32(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,8)
        print(f"JESDControl = 0x{jesd_status_reg[0]:0>8X}")
        print(f"LaneLock = 0x{jesd_status_reg[1]:0>8X}")
        print(f"FrameLock = 0x{jesd_status_reg[2]:0>8X}")
        print(f"FrameCRCError = 0x{jesd_status_reg[3]:0>8X}")
        print(f"FrameBITError = 0x{jesd_status_reg[4]:0>8X}")
        print(f"LaneFIFO_OVF = 0x{jesd_status_reg[5]:0>8X}")
        print(f"LaneFIFO_UF = 0x{jesd_status_reg[6]:0>8X}")
        print(f"JESDParseErrors = 0x{jesd_status_reg[7]:0>8X}")
        lane_fifo_count_reg = self.read_reg32(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_LANEFIFO_0,8)
        for fifoidx in range(8):
            print(f"Lane {fifoidx} FifoCount = 0x{lane_fifo_count_reg[fifoidx]:0>8X}")
        if clearerror==1:
            # Ack errors we found on Or'clear registers
            for idx in range(3,8):
                cur_control = jesd_status_reg[idx]
                self.write_reg32(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL+idx*4,[cur_control])

    def print_ver_info(self):
        #print('Checking Versions')
        ver_base = dbe_mm.ADDR_DBE_PROTO_TOP_FPGA_VER
        versions=self.read_reg32(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR,4) #assumes all interesting registers are in the first 4 registers
        #print(f"build_day_month_year = {build_day_month_year.hexdump(4)}")
        #print(f"build_hh_mm_ss = {build_hh_mm_ss.hexdump(4)}")
        #print(f"build_semantic_ver = {build_semantic_ver.hexdump(4)}")
        #print(f"build_git_hash = {build_git_hash.hexdump(4)}")
        
        # Print the Raw Data, beside decoded versions of Build Time 
        vyear = versions[0] // 65536
        vday = (versions[0] // 256) % 32
        vmonth = (versions[0]) % 16
        vhour = (versions[1] // 65536) % 32
        vminute = (versions[1] // 256) % 64
        vsecond = (versions[1] % 64)
        flags = (versions[1] >>24)
        #Parse the Branch/autobuild flags
        autobuild = flags % 2
        releasebuild = (flags//2)%2
        devbuild = (flags//4)%2
        mainbuild = (flags//8)%2

        vmajor = (versions[2]//65536) % 256
        vminor = (versions[2]//256) % 256
        vpatch = versions[2] % 256
                  
        print(f"FPGA Version:\ndmy:       0x{versions[0]:0>8X}  {vmonth}-{vday}-{vyear} \nhhmmss:    0x{versions[1]:0>8X}  {vhour}:{vminute}:{vsecond} \nsemanticv: 0x{versions[2]:0>8X}   {vmajor}.{vminor}.{vpatch}\ngithash:   0x{versions[3]:0>8X}")
        if autobuild==1:
            print("Automatic Build Detected")
        if releasebuild==1:
            print("Release build detected")
        if devbuild==1:
            print("Dev build detected")
        if mainbuild==1:
            print("Main build detected")
        print("----- ROM Content -----")
        vrom = self.read_reg32(ver_base+dbe_mm.ADDR_AXIMM_FPGA_VERSION_GITDESCRIBESTRING,256)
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


        #print(type(vrom))
        #print(type(vrom[0]))



    def estimate_clock_frequency(self,sleeptime_in_seconds):
        print(f"Estimated Clock Frequency over {sleeptime_in_seconds} seconds")
        if sleeptime_in_seconds>4:
            print('Possible uncorrected counter overflows!')
        start_status=self.read_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK,7)
        time.sleep(sleeptime_in_seconds)
        end_status=self.read_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK,7)
        print(f"StartPllStatus = 0x{start_status[0]:0>8X}\nEndPllStatus   = 0x{start_status[0]:0>8X}")
        if end_status[1]<start_status[1]:
            #print(f"Wrapping!")
            tend=int(end_status[1])+2**32
            tstart=int(start_status[1])
        else:
            tend=int(end_status[1])
            tstart=int(start_status[1])         
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"AXICountStart = 0x{start_status[1]:0>8X}\nAXICountEnd   = 0x{end_status[1]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated AXI Clock Frequency = {tcycles_per_second} Expected 100M")

        if end_status[2]<start_status[2]:
            #print(f"Wrapping!")
            tend=int(end_status[2])+2**32
            tstart=int(start_status[2])
        else:
            tend=int(end_status[2])
            tstart=int(start_status[2])            
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"DSPCountStart = 0x{start_status[2]:0>8X}\nDSPCountEnd   = 0x{end_status[2]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated DSP/2 Clock Frequency = {tcycles_per_second} Expected 275M")

        if end_status[3]<start_status[3]:
            #print(f"Wrapping!")
            tend=int(end_status[3])+2**32
            tstart=int(start_status[3])
        else:
            tend=int(end_status[3])
            tstart=int(start_status[3])            
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"JESDFrameCountStart = 0x{start_status[3]:0>8X}\nJESDFrameCountEnd   = 0x{end_status[3]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated JESDFrame Clock Frequency = {tcycles_per_second} Expected 200M")

        if end_status[4]<start_status[4]:
            #print(f"Wrapping!")
            tend=int(end_status[4])+2**32
            tstart=int(start_status[4])
        else:
            tend=int(end_status[4])
            tstart=int(start_status[4])           
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"JESDXCVRCountStart = 0x{start_status[4]:0>8X}\nJESDXCVRCountEnd   = 0x{end_status[4]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated JESDXCVR Clock Frequency = {tcycles_per_second} Expected: 412.5M")       

        if end_status[5]<start_status[5]:
            #print(f"Wrapping!")
            tend=int(end_status[5])+2**32
            tstart=int(start_status[5])
        else:
            tend=int(end_status[5])
            tstart=int(start_status[5])           
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"DDRACountStart = 0x{start_status[5]:0>8X}\nDDRACountEnd   = 0x{end_status[5]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated DDRA Clock Frequency = {tcycles_per_second} Expected: 333.33M") 

        if end_status[6]<start_status[6]:
            #print(f"Wrapping!")
            tend=int(end_status[6])+2**32
            tstart=int(start_status[6])
        else:
            tend=int(end_status[6])
            tstart=int(start_status[6])           
        tcycles_elapsed = tend-tstart
        tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1000000
        print(f"DDRBCountStart = 0x{start_status[6]:0>8X}\nDDRBCountEnd   = 0x{end_status[6]:0>8X}\nTcycles_elapsed = {tcycles_elapsed}\nEstimated DDRB Clock Frequency = {tcycles_per_second} Expected: 333.33M") 

if __name__=="__main__":
    #print('Running Main')
    parser = argparse.ArgumentParser()
    parser.add_argument("-c", "--clocks", type=int, choices=range(1, 5), help = "Verify Clock Outputs, parameter programs average time")
    parser.add_argument("-v", "--version", action='store_true', help = "Print Versions")
    parser.add_argument("-r", "--release_reset", action='store_true', help = "Release Reset Versions")
    #parser.add_argument("-jr","--bit_rev_jesd", type=int, choices=range(4), help="BitReverse JESD")
    #parser.add_argument("-ja", "--Enable_JesdA", type=int, choices=range(65536), metavar="[0-65535]",help = "Enable Jesd on port A with sysref delay N")
    #parser.add_argument("-jb", "--Enable_JesdB", type=int, choices=range(65536), metavar="[0-65535]",help = "Enable Jesd on port B with sysref delay N")
    parser.add_argument("-j", "--Enable_Jesd",nargs=3, help="Enables JESD, takes 3 positional parameters <jesd_port> <bit_rev> <sys_ref_pos>  where all three are integers")
    parser.add_argument("-s", "--Status_Jesd", nargs=2, help = "Print JESD Status, takes 2 positional parameters <jesd_port> <reset_status_regs> ")
    parser.add_argument("-d", "--Read_DDR", nargs=3, help = "Read DDR Ram to File, takes 3 positional parameters <ram_port> <bytes_to_read> <filename>  ")
    parser.add_argument("-w", "--Write_DDR", nargs=2, help = "Read DDR Ram to File, takes 2 positional parameters <ram_port> <filename>  ")
    #parser.add_argument("-s", "--Status_JesdB", type=int, choices=range(2), help = "Print JESD Status for port B")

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
    if args.Enable_Jesd != None:
        if int(args.Enable_Jesd[0])==0:
            dbe.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,int(args.Enable_Jesd[2]),int(args.Enable_Jesd[1]))
        else:
            dbe.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,int(args.Enable_Jesd[2]),int(args.Enable_Jesd[1]))
        valid_arg=True
    if args.Status_Jesd != None:
        if int(args.Status_Jesd[0])==0:
            dbe.check_jesd_status(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,int(args.Status_Jesd[1]))
        else:
            dbe.check_jesd_status(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,int(args.Status_Jesd[1]))
        valid_arg=True
    if args.Read_DDR != None:
        dbe.read_file_ddr(int(args.Read_DDR[0]),int(args.Read_DDR[1]),args.Read_DDR[2])
        valid_arg=True
    if args.Write_DDR != None:
        dbe.write_file_ddr(int(args.Write_DDR[0]),args.Write_DDR[1])
        valid_arg=True
    if valid_arg==False:
        parser.print_help(sys.stderr)
                  

