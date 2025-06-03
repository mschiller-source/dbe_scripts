################################################################################
# NRAO ngVLA
################################################################################
# Executes read/write commands through a memory mapped interface.
# Unlike other sessions, this class does not rely on underlying subprocesses
# or programs (e.g. devmem). Instead, this class uses memory-mapped file support.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.sessions.session import Session
import os
import mmap

class MMapSession(Session):
  def __init__(self, mmapFilePath:str, addrBits:int, baseAddress:int):
    Session.__init__(self)
    self.addrBits = addrBits
    self.baseAddress = baseAddress
    self.fd = os.open(mmapFilePath, os.O_RDWR | os.O_SYNC)
    self.mapping = mmap.mmap(self.fd, 2**self.addrBits, flags=mmap.MAP_SHARED, prot=(mmap.PROT_READ | mmap.PROT_WRITE), offset=self.baseAddress)
    self.mv = memoryview(self.mapping)
    self.supportedOpWidths = [32]

  # Function for executing writes to the attached FPGA
  def write(self, wrAddr:int, wrData:int, wrWidth:int):
    if(wrWidth not in self.supportedOpWidths):
      raise Exception(f"wrWidth={wrWidth} not supported by mmap session; mmap session only supports wrWidths of {self.supportedOpWidths}")

    # Format the word address
    wordAddr = (wrAddr//4)

    # Execute the write
    v_as_int32 = self.mv.cast('I')  # Note "I" works as intended, "L" still results in duplicate writes; "LL" is not an option
    v_as_int32[wordAddr] = wrData
    wrAddrNibbles = self.addrBits//4
    wrDataNibbles = wrWidth//4
    self.debugRdWr(f"wr @ {wrAddr:#0{wrAddrNibbles+2}X} = {wrData:#0{wrDataNibbles+2}X}")

  # Function for executing reads and retrieving data from the attached FPGA
  def read(self, rdAddr:int, rdWidth:int) -> int:
    if (rdWidth not in self.supportedOpWidths):
      raise Exception(f"rdWidth={rdWidth} not supported by mmap accessor; mmap accessor only supports rdWidths of {self.supportedOpWidths}")

    # Format the word address
    wordAddr = (rdAddr//4)

    # Execute the read
    mv_as_int32 = self.mv.cast('I')
    rdData = mv_as_int32[wordAddr]
    rdAddrNibbles = self.addrBits//4
    rdDataNibbles = rdWidth//4
    self.debugRdWr(f"rd @ {rdAddr:#0{rdAddrNibbles+2}X} = {rdData:#0{rdDataNibbles+2}X}")
    return rdData