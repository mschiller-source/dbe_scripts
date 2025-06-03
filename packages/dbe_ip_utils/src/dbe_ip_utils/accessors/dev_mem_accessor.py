################################################################################
# NRAO ngVLA
################################################################################
# devmem based accessor for reading/writing to an FPGA
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.accessors.accessor import Accessor
import sys, subprocess

class DevMemAccessor(Accessor):
  def __init__(self):
    super().__init__()
    self.supportedOpWidths = [32]

  # Returns a string representing the facility for accessing FPGA memory through a write
  def writeCmd(self, wrAddr:int, wrData:int, wrWidth:int) -> str:
    assert (wrWidth in self.supportedOpWidths), f"wrWidth={wrWidth} not supported by devmem; devmem only supports wrWidths of {self.supportedOpWidths}"
    for opWidth in self.supportedOpWidths:
      if(wrWidth==opWidth):
        nibbles = int(opWidth/4)
        return f"devmem2 {wrAddr:#010x} w {wrData:#0{nibbles+2}x}"

  # Returns a string representing the facility for accessing FPGA memory through a read
  def readCmd(self, rdAddr:int, rdWidth:int) -> str:
    assert (rdWidth in self.supportedOpWidths), f"rdWidth={rdWidth} not supported by devmem; devmem only supports rdWidths of {self.supportedOpWidths}"
    return f"devmem2 {rdAddr:#010x}"

  # Returns the integer representation of the requested read from the raw output of the accessor read method
  # Nominal devmem output is a hex string representing the value at the requested read address.
  # E.g. 
  #   user@someprompt:/# devmem 0x12345 32
  #   0xDEADBEEF
  def parseReadResult(self, rdResult:str) -> int:
    return int(rdResult,16)