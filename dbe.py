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
import easy_scpi as scpi 
import numpy as np

class dbe_intf_class:
    def __init__(self, base_addr,num_input_processors):
        #print(f"Initing Baseaddr = 0x{hex(base_addr)}")
        self.base_addr = base_addr #0xF9100000
        self.fd = os.open("/dev/mem", os.O_RDWR | os.O_SYNC)
        self.mapping = mmap.mmap(self.fd, 2**20, flags=mmap.MAP_SHARED, prot=(mmap.PROT_READ | mmap.PROT_WRITE), offset=self.base_addr)
        self.mv = memoryview(self.mapping)
        self.num_input_processors = num_input_processors
        self.amplitude=-5

    def write_reg32(self,address,data,debug=0):
        #if address==0x880:
        #    debug=1
        for i in range(len(data)):
            if debug==1:
                data_tmp = data[i]
                address_temp = address + 4*i
                print(f'write_reg32: W32 0x{address_temp:0>8X} 0x{data_tmp:0>8X}')
            mv_as_int32 = self.mv.cast('I')  # Note "I" works as intended, "L" still results in duplicate writes; "LL" is not an option
            mv_as_int32[i+(address // 4)] = data[i]
    
    def read_reg32(self,address,num_words):
        #self.mapping.seek(address)
        #read_bytes = bytes(0)
        #for i in range(num_words):
        #     self.mapping.seek(address+4*i)
        #     read_bytes += self.mapping.read(4)       
        #fmt = "<%dI" % (num_words)
        #data = list(struct.unpack(fmt, read_bytes))
        #return data
        mv_as_int32 = self.mv.cast('I')
        data = []
        for i in range(num_words):
            idx_to_read = (address//4)+i
            #print(f'Attempting read {i} from address {idx_to_read*4}')
            datatmp = mv_as_int32[idx_to_read]
            data.append(datatmp)
        return data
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

    def write_extddr(self,address:int,bytes_to_write:bytes, ram_to_test:int, use_address:bool):
        #print(f"write_extddr called  address={address} bytes_to_write={len(bytes_to_write)} ram_to_test={ram_to_test}")
        # The write interface is always 512-bits, we zero extend any data to a 512-byte boundary
        bytes_written = 0
        cur_address = address
        if ram_to_test>1:
            raise AssertionError
        if ram_to_test<0:
            raise AssertionError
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
            if use_address:
                low_address = cur_address % (2**32)
                self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL0,[low_address])
                ctrl_word = cur_address >> 32               
                if ctrl_word>=256:
                    raise AssertionError
                ctrl_word = ctrl_word + 2**dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_SETADDRESS_OFFSET
            else:
                ctrl_word = 0
            # set the write flag
            ctrl_word = ctrl_word + 2**dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_RW_FLAG_OFFSET
            # set the ram flag

            ctrl_word = ctrl_word + ram_to_test*(2**dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_RAMSELECT_OFFSET)
            self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1,[ctrl_word])
            cur_address = cur_address + 64
        #print(f"write_extddr: Bytes Written = {bytes_written}")
        
        
    def read_extddr(self,address:int, bytes_to_read:int,ram_to_test:int, use_address:bool):
        #print(f"read_extddr called  address={address} bytes_to_read={bytes_to_read} ram_to_test={ram_to_test}")
        # set the ram flag
        if ram_to_test>1:
            raise AssertionError
        if ram_to_test<0:
            raise AssertionError        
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
            if use_address:
                low_address = cur_address % (2**32)
                self.write_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_HOSTCTRL0,[low_address])
                ctrl_word = cur_address >> 32
                if ctrl_word>=256:
                    raise AssertionError
                ctrl_word = ctrl_word + 2**dbe_mm.AXIMM_DATACOLLECTOR_DDR_HOSTCTRL1_SETADDRESS_OFFSET
            else:
                ctrl_word = 0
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
        use_address = True
        with open(filename,"rb") as f:
            while (bytes_to_write := f.read(2**12)):
                total_bytes = total_bytes + len(bytes_to_write)
                if address_to_write%(2**20)==0:
                    print(f"write_file_ddr: Writing to Address {address_to_write}")
                #print(f"Writing {len(bytes_to_write)} from {filename} to DDR {ram_to_test}")                
                self.write_extddr(address_to_write,bytes_to_write,ram_to_test,use_address)
                use_address = False 
                address_to_write = address_to_write + len(bytes_to_write)
        t1 = time.time()
        print(f"write_file_ddr: Writing of {filename} to DDR {ram_to_test} complete! Total Bytes written {total_bytes} in {t1-t0} seconds")
    def read_file_ddr(self,ram_to_test,bytes_to_read,filename):
        address_to_read = 0
        use_address = True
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
                data=self.read_extddr(address_to_read,bytes_in_burst,ram_to_test,use_address)
                use_address = False 
                address_to_read = address_to_read + bytes_in_burst
                bytes_to_read = bytes_to_read - bytes_in_burst
                #print(type(data))
                #print(type(data[0]))
                f.write(data)
        t1 = time.time()
        print(f"read_file_ddr: Read of DDR {ram_to_test} to {filename} complete in {t1-t0} seconds!")

    def start_AXIS_MM_capture(self,ram_to_enable,bytes_to_capture,address):
        if ram_to_enable==0:
            baseaddr = dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_AXIS_MM_I
        else:
            baseaddr = dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_AXIS_MM_Q
        temp=0
        if bytes_to_capture>=2**32:
            raise AssertionError
        self.write_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_ADDR,[address,0])
        self.write_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_LEN,[bytes_to_capture,0])
        cmd_flags = dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_BUSY
        self.write_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_CONTROL,[cmd_flags])
        print(f'start_AXIS_MM_capture: Capture Started on Ram {ram_to_enable}')
    def checkAXIS_MM_status(self,ram_to_check,debug=0):
        if ram_to_check==0:
            baseaddr = dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_AXIS_MM_I
        else:
            baseaddr = dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_AXIS_MM_Q
        if debug==1:
            temp=self.read_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_ADDR,2)
            print(f'checkAXIS_MM_status: Cur Address 0x{temp[1]:0>8X}{temp[0]:0>8X}')
            temp=self.read_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_LEN,2)
            print(f'checkAXIS_MM_status: Total Bytes to Write 0x{temp[1]:0>8X}{temp[0]:0>8X}')
        cmd_reg = self.read_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_CONTROL,1)
        fifo_size = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_LGFIFO_SIZE)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_LGFIFO_SIZE_OFFSET)
        abort_in_progress = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_ABORT_IN_PROGRESS)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_ABORT_IN_PROGRESS_OFFSET)
        fifo_overflow = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_OVERFLOW_ERROR)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_OVERFLOW_ERROR_OFFSET)
        slave_error = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_SLAVE_ERROR)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_SLAVE_ERROR_OFFSET)
        decode_error = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_DECODE_ERROR)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_DECODE_ERROR_OFFSET)
        tlast_syncd_n = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_TLAST_SYNCD_N)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_TLAST_SYNCD_N_OFFSET)
        r_incr_n = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_INCREMENT_N)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_INCREMENT_N_OFFSET)
        r_cont = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_CONTINUOUS)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_CONTINUOUS_OFFSET)
        r_compl = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_COMPLETE)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_COMPLETE_OFFSET)
        r_err = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_ERR)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_ERR_OFFSET)
        r_busy = ((cmd_reg[0] & dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_BUSY)>>dbe_mm.AXIS_TO_AXIMM_CMD_CONTROL_R_BUSY_OFFSET)
        if debug==1:
            print(f'checkAXIS_MM_status: fifo_size={fifo_size} abort_in_progress={abort_in_progress} fifo_overflow={fifo_overflow} slave_error={slave_error}')
            print(f'checkAXIS_MM_status: decode_error={decode_error} tlast_syncd_n={tlast_syncd_n} r_incr_n={r_incr_n} r_cont={r_cont}')
            print(f'checkAXIS_MM_status: r_compl={r_compl} r_err={r_err} r_busy={r_busy}')
        return r_busy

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

    def enable_jesd(self,baseaddr,sysrefdelay,bitrev,delaydata):
        print(f"Disabling JESD at 0x{baseaddr:0>8X}")
        data_to_write = [sysrefdelay]
        # Initially ensure that jesd is disabled.
        self.write_reg32(baseaddr+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,data_to_write)
        data_to_write = [sysrefdelay + (2**31) + bitrev*(2**28) + delaydata*(2**27)]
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

    def set_input_processor_settings(self,input_mapping):
        #input_settings.mux_control          := (0=>0,1=>1,others => 1);
        #input_settings.resize_message_size  := (others => c_datasamples_in_packet);
        #input_settings.resize_input_mapping := (others => g_input_mapping);
        #input_settings.length_of_second     := (others => 200000);
        #input_settings.delay_time           := (others => 199960);
        #input_settings.stream_number        := (others => x"DEADBEEF");
        #input_settings.epoch_sec            := (others => x"12345678");
        #input_settings.sample_count         := (others => x"00000000");\
        c_input_samples_wide    : int = 40
        c_out_packet_size       : int = 7  
        c_sample_Width          : int = 12
        c_output_samples_wide   : int = 16
        c_jesd_input_mux_cnt    : int = 1
        c_input_processor_cnt   : int = self.num_input_processors
        c_mult_frame_phase      : list[int] = (c_jesd_input_mux_cnt*c_input_processor_cnt)*[16]
        c_datasamples_in_packet : int = (2**c_out_packet_size)*c_input_samples_wide
        c_length_of_second      : int = 200000000 # cycles in a second, frame clock is 200MHz
        c_delay_time            : list[int] = (c_input_processor_cnt)*[199999960]
        c_stream_base           : int = 0xDEADBE00
        c_sync_sample           : list[int] = c_input_processor_cnt*[0]
        print(f"set_input_processor_settings: Configureing Input Processor")

        #set Mux Control Flags, the prototype doesn't use Muxes, so for now, just write 0 to all mux controls
        
        for idx in range(c_input_processor_cnt):
            print("Configuring Mux Control")
            a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0_MUXCONTROL + ((dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_1_MUXCONTROL - dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0_MUXCONTROL)*idx)
            d_to_write_aximm = 0 
            self.write_reg32(a_to_write_aximm,[d_to_write_aximm])
        
        # configure IQ Message Resizers
        for idx in range(c_input_processor_cnt//2):
            print("set_input_processor_settings: Configuring Message Resizers")
            a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_0_MESSAGESIZE + ((dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_1_MESSAGESIZE - dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_0_MESSAGESIZE)*idx)
            d_to_write_aximm = c_datasamples_in_packet
            self.write_reg32(a_to_write_aximm,[d_to_write_aximm])
            a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_0_INPUTMAPPING + ((dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_1_INPUTMAPPING - dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_0_INPUTMAPPING)*idx)
            d_to_write_aximm = input_mapping[idx]
            self.write_reg32(a_to_write_aximm,[d_to_write_aximm])
        

        for idx in range(c_input_processor_cnt):
            print("set_input_processor_settings: Configuring Main Input Processor settings")
            a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0_JESD_INPUT_PROCESSOR+(dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_1_JESD_INPUT_PROCESSOR- dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0_JESD_INPUT_PROCESSOR)*idx
            d_to_write_aximm = c_length_of_second
            print(f"set_input_processor_settings: Setting Length of Second Register 0x{a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_LENGTH_OF_SECOND:0>8X} to 0x{d_to_write_aximm:0>8X}")
            self.write_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_LENGTH_OF_SECOND,[d_to_write_aximm])

            d_to_write_aximm = c_delay_time[idx]
            print(f"set_input_processor_settings: Setting SecondDelay Register 0x{a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_LENGTH_OF_SECOND:0>8X} to 0x{d_to_write_aximm:0>8X}")
            self.write_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_SECOND_DELAY_TIME,[d_to_write_aximm])
 
            d_to_write_aximm = c_stream_base + idx
            self.write_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_STREAM_NUMBER,[d_to_write_aximm])
            
            #configure for +1 second from current time, we'll loop until 0.5 of a second before starting channel in the channel start code
            d_to_write_aximm = int(time.time())+1
            self.write_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_EPOCH_SEC,[d_to_write_aximm])

            # sync sample is set to 0 for now.

            d_to_write_aximm = c_sync_sample[idx]
            self.write_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_SYNC_SAMPLE_COUNT,[d_to_write_aximm])


    def send_start_input_proc_cmd(self,input_proc_num:int,fpga_chan_num:int,channel_change:bool,pps_sync:bool,delay_mux:int):
        if fpga_chan_num>=(2**dbe_mm.JESD_INPUT_PROCESSOR_WITH_AXIMM_STARTCHANNEL_REG_FPGA_CHANNEL_NUM_WIDTH):
            raise AssertionError
        dtemp = fpga_chan_num
        if channel_change:
            timenow=time.time()
            tfrac = timenow - int(timenow)
            if tfrac<0.5:
                print('send_start_input_proc: Must set time past 0.5second past the second')
                raise AssertionError
            if tfrac>0.7:
                print('Must set time before 0.7seconds past the second')
                raise AssertionError
            dtemp = dtemp + 2**dbe_mm.JESD_INPUT_PROCESSOR_WITH_AXIMM_STARTCHANNEL_REG_CHANNEL_CHANGING_FLAG_OFFSET
        if pps_sync:
            dtemp = dtemp + 2**dbe_mm.JESD_INPUT_PROCESSOR_WITH_AXIMM_STARTCHANNEL_REG_PPS_SYNC_REQ_OFFSET
            timenow=time.time()
            tfrac = timenow - int(timenow)
            if tfrac<0.5:
                print('send_start_input_proc: Must set time past 0.5second past the second')
                raise AssertionError
            if tfrac>0.7:
                print('Must set time before 0.7seconds past the second')
                raise AssertionError
        if delay_mux>=(2**dbe_mm.JESD_INPUT_PROCESSOR_WITH_AXIMM_STARTCHANNEL_REG_DELAY_MUX_REG_WIDTH):
            raise AssertionError
        dtemp = dtemp + delay_mux*(2**dbe_mm.JESD_INPUT_PROCESSOR_WITH_AXIMM_STARTCHANNEL_REG_DELAY_MUX_REG_OFFSET)
        a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+ dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0+(dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_1-dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0)*input_proc_num; 
        self.write_reg32(dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_STARTCHANNEL_REG+a_to_write_aximm,[dtemp]);        

    def waituntiltime(self,t_time_frac):
        timenow=time.time()
        print(f"waituntiltime:Start time {timenow}")
        tfrac = timenow - int(timenow)
        while tfrac>t_time_frac:
            timenow=time.time()
            tfrac = timenow - int(timenow)
        while tfrac<t_time_frac:
            timenow=time.time()
            tfrac = timenow - int(timenow)
        print(f"waituntiltime: Start time {timenow}")
                                    
    def start_input_proc(self,input_mapping,sysrefdelay,bitrev):
        print(f"Starting Input processor")
        self.waituntiltime(0.6)
        input_mapping_list = (self.num_input_processors//2)*[input_mapping]
        self.set_input_processor_settings(input_mapping_list)
        self.waituntiltime(0.1)
        
        for input_proc_idx in range(self.num_input_processors):
            self.send_start_input_proc_cmd(input_proc_idx,input_proc_idx,True,False,0)
        
        # Here we enable the JESD blocks
        self.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,sysrefdelay,bitrev,0)
        self.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,sysrefdelay,bitrev,0)

        # Now we wait for 0.5seconds
        self.waituntiltime(0.5)
        for input_proc_idx in range(self.num_input_processors):
            self.send_start_input_proc_cmd(input_proc_idx,input_proc_idx,False,True,0)        
    
    def check_input_processor(self,input_proc_idx:int):
        a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0_JESD_INPUT_PROCESSOR+(dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_1_JESD_INPUT_PROCESSOR- dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0_JESD_INPUT_PROCESSOR)*input_proc_idx
        #a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+ dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0+(dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_1-dbe_mm.ADDR_DBE_INPUT_PROCESSOR_JESD_INPUT_CHANNELS_0)*input_proc_idx
        d_read=self.read_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_PPS_ERROR,1)
        print(f"check_input_processor: input_proc_idx = {input_proc_idx} PPSError = {d_read[0]}")
        d_read=self.read_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_MULTI_FRAMES_COUNTER,1)
        print(f"check_input_processor: input_proc_idx = {input_proc_idx} Multi Frames Received = {d_read[0]}")

        d_read=self.read_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_J204_ERRORS,1)
        print(f"check_input_processor: input_proc_idx = {input_proc_idx} Arrival Frame = {d_read[0]%256} Error Reg = 0x{d_read[0]:0>8x}")
        error_ack = d_read[0] & 0xFFFF0000
        self.write_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_J204_ERRORS,[error_ack])

        d_read=self.read_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_FRAME_ERROR_CNT,1)
        print(f"check_input_processor: input_proc_idx = {input_proc_idx} Frame Error Cnt = 0x{d_read[0]:0>8x}")

        d_read=self.read_reg32(a_to_write_aximm+dbe_mm.ADDR_JESD_INPUT_PROCESSOR_WITH_AXIMM_AXI_BUFFER_ERRORS,1)
        print(f"check_input_processor: input_proc_idx = {input_proc_idx} AXI Buffer Errors = 0x{d_read[0]:0>8x}")

    def check_resize_process(self,resize_idx:int):
        a_to_write_aximm = dbe_mm.ADDR_DBE_PROTO_TOP_DBE_INPUT_PROCESSOR+dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_0_RESIZEERRORS + ((dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_1_RESIZEERRORS - dbe_mm.ADDR_DBE_INPUT_PROCESSOR_IQ_MESSAGE_RESIZER_0_RESIZEERRORS)*resize_idx)
        d_read=self.read_reg32(a_to_write_aximm,1)
        print(f"check_resize_process: Resize_Idx = {resize_idx} ResizeErrors = 0x{d_read[0]:0>8x}")

    def check_dbe_input_process(self):
        for idx in range(self.num_input_processors//2):
            self.check_resize_process(idx)
        for idx in range(self.num_input_processors):
            self.check_input_processor(idx)
    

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
        #print(f"Reading from 0x{dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK:0>8X}")
        start_status=self.read_reg32(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK,7)
        #print("Read Done")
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
    
    def setsignal_source_freq_amp(self,ipaddress,freq,amp):
        port = "5025" #might be 5025?
        self.amplitude=amp
        # Define an instrument
        # Commands here are based on the Keysign E8267, but these may work on other instruments too.
        inst = scpi.Instrument(read_termination='\n', write_termination='\n', timeout=5000)
        inst.rid=f"TCPIP::{ipaddress}::{port}::SOCKET" # define IP PORT
        inst.connect()
        #print(inst.query("SYSTem:IDN?"))
        #inst.unit.power('DBM')
        inst.output.STATE('0')
        inst.source.freq.cw(f'{freq}MHZ')
        inst.output.modulation('0')
        inst.power(f'{amp}DBM')
        inst.output.STATE('1')


    def iqcalibrate(self,ipaddress,fstart,fend,fstep):
        print(f"iqcalibrate: Starting I/Q Calibration using SCPI device at {ipaddress} from {fstart} MHz to {fend} MHz taking samples every {fstep} MHz")
        for cur_freq in np.arange(fstart,fend,fstep):
            print(f"iqcalibrate: Capturing Data at {cur_freq}MHz")
            # reconfigure the signal source
            self.setsignal_source_freq_amp(ipaddress,cur_freq,self.amplitude)
            # Start the Data collect (this assumes that jesd is already enabled)
            print('iqcalibrate: Signal Source Configured')
            time.sleep(2)
            print('iqcalibrate: Starting Memory capture')
            self.start_AXIS_MM_capture(0,2**22,0)
            time.sleep(2)
            assert self.checkAXIS_MM_status(0,0)==0
            self.read_file_ddr(0,2**22,f'cal_data_{cur_freq}MHz_{self.amplitude}dbm.bin')
            time.sleep(2)
            print(f"iqcalibrate: Data Capture at {cur_freq}MHz Complete")
    def record_adc(self,bytes,init_address):
        if init_address==1:
            address = 0
        else:
            #trust that we've called this before and read back the values from the block so this capture will be after the previous capture
            baseaddr = dbe_mm.ADDR_DBE_PROTO_TOP_DATACOLLECTOR+dbe_mm.ADDR_AXIMM_DATACOLLECTOR_DDR_AXIS_MM_I
            address_tmp = self.read_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_ADDR,2)
            address = address_tmp[0]
            len_tmp = self.read_reg32(baseaddr+dbe_mm.ADDR_AXIS_TO_AXIMM_CMD_LEN,2)
            address = address + len_tmp[0]
        print(f"record_adc: Recording {bytes} to address 0x{address:0>8X}")
        self.start_AXIS_MM_capture(0,bytes,address)

    def channel_change(self,delay_jesd0,delay_jesd1):
        # As per the recipe described in the JESD_input_processor vhd source code, the first step
        # is to set the channel change flags
        print(f"JESD Status prior to channel change")
        self.check_jesd_status(self,dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,0)
        self.check_jesd_status(self,dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,0)
        print(f"Input Processor status prior to channel change")
        self.check_input_processor(0)
        self.check_input_processor(1)

        print(f"Starting Channel Change")
        self.waituntiltime(0.5)
        for input_proc_idx in range(self.num_input_processors):
            if delay_jesd0>0 or delay_jesd1>0:
                delay_offset=16     
            self.send_start_input_proc_cmd(input_proc_idx,input_proc_idx+delay_offset,True,False,0)

        # we don't actually have an external channel mux so at this point we tell both JESD ports to change the delay
        self.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,0,0,delay_jesd0)
        self.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,0,0,delay_jesd1)
        print(f"Channel Delay updated looking for jesdlock")
        for jesd_unit in range(2):
            lanelock = 0
            framelock = 0
            if jesd_unit==0:
                base_address = dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A
            else:
                base_address = dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B
            while lane_lock!=255 or frame_lock!=255:
                print(f"Checking Current JESD Status for JESD addr 0x{dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A:0>8X}")
                jesd_status_reg=self.read_reg32(base_address+dbe_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,8)
                lane_lock = jesd_status_reg[1]
                frame_lock = jesd_status_reg[2]
                print(f"LaneLock = 0x{jesd_status_reg[1]:0>8X}")
                print(f"FrameLock = 0x{jesd_status_reg[2]:0>8X}")
                print(f"JESD Status prior to channel change")
        # Check JESD Status again
        print(f'Verifing JESD Status, with error clear')
        self.check_jesd_status(self,dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,1)
        self.check_jesd_status(self,dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,1)
        print(f'Verifing JESD Status, after error clear')
        self.check_jesd_status(self,dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,0)
        self.check_jesd_status(self,dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,0)

        # Clear the channel change flags
        for input_proc_idx in range(self.num_input_processors):
            if delay_jesd0>0 or delay_jesd1>0:
                delay_offset=16     
            self.send_start_input_proc_cmd(input_proc_idx,input_proc_idx+delay_offset,False,False,0)

        # Check the Input Processor again
        print(f'Final Input Processor Status check after channel Change')
        self.check_input_processor(0)
        self.check_input_processor(1)        


            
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
    #start_input_proc(self,input_mapping,sysrefdelay,bitrev):
    parser.add_argument("-e", "--InputProcess", nargs=3, help = "Start the Input Processor <input_mapping> <sysrefdelay> <bitrev> ")
    parser.add_argument("-f", "--InputStatus", action='store_true', help = "Check Status of Input Processor")
    parser.add_argument("-t", "--EnableTone", nargs=3, help = "Enable Tone on Signal Source <ipaddress> <freq> [MHz] <amp> [dBM]")
    parser.add_argument("-z", "--Calibrate",nargs=4, help = "Runs a I/Q calibration <ipaddress> <startfreq> [MHz] <endfreq> [MHz] <fstep> [MHz]")
    parser.add_argument("-q", "--Record", nargs=2, help = "Records ADC data to memory <length_in_bytes> <init_address>")
    parser.add_argument('-a', "--chanchange", nargs=2, help = "Channel Change <delay_jesd0> <delay_jesd1>")
    #parser.add_argument("-s", "--Status_JesdB", type=int, choices=range(2), help = "Print JESD Status for port B")

    dbe=dbe_intf_class(0xF9100000,2)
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
            dbe.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A,int(args.Enable_Jesd[2]),int(args.Enable_Jesd[1]),0)
        else:
            dbe.enable_jesd(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B,int(args.Enable_Jesd[2]),int(args.Enable_Jesd[1]),0)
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
    if args.InputProcess != None:
        dbe.start_input_proc(int(args.InputProcess[0]),int(args.InputProcess[1]),int(args.InputProcess[2]))
        valid_arg=True
    if args.InputStatus:
        dbe.check_dbe_input_process()
        valid_arg=True
    if args.EnableTone:
        dbe.setsignal_source_freq_amp(args.EnableTone[0],float(args.EnableTone[1]),float(args.EnableTone[2]))
        valid_arg=True
    if args.Calibrate:
        dbe.iqcalibrate(args.Calibrate[0],float(args.Calibrate[1]),float(args.Calibrate[2]),float(args.Calibrate[3]))
        valid_arg=True
    if args.Record:
        dbe.record_adc(int(args.Record[0]),int(args.Record[1]))
        valid_arg=True
    if args.chanchange:
        dbe.channel_change(int(args,chanchange[0]),int(args,chanchange[1]))
    if valid_arg==False:
        parser.print_help(sys.stderr)
                  

