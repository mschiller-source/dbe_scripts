################################################################################
# NRAO ngVLA
################################################################################
# Executes read/write commands through ai virtual AXI bus provided by cocotb.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.sessions.session import Session
from cocotbext.axi import AxiLiteMaster
import cocotb

class CocotbAxiLiteSession(Session):
  def __init__(self, axiBus:AxiLiteMaster, addrBits:int):
    Session.__init__(self)
    self.addrBits = addrBits
    self.axiBus = axiBus
    self.supportedOpWidths = [32]

  # Function for executing writes to the attached FPGA
  @cocotb.function
  def write(self, wrAddr:int, wrData:int, wrWidth:int):
    if(wrWidth not in self.supportedOpWidths):
      raise Exception(f"wrWidth={wrWidth} not supported by AxiLite session; AxiLite session only supports wrWidths of {self.supportedOpWidths}")
    wrAddrNibbles = self.addrBits//4
    wrDataNibbles = wrWidth//4
    self.debugRdWr(f"wr @ {wrAddr:#0{wrAddrNibbles+2}X} = {wrData:#0{wrDataNibbles+2}X}")
    yield self.axiBus.write(wrAddr, wrData.to_bytes(length=4,byteorder='little',signed=False))

  # Function for executing reads and retrieving data from the attached FPGA
  @cocotb.function
  def read(self, rdAddr:int, rdWidth:int) -> int:
    if (rdWidth not in self.supportedOpWidths):
      raise Exception(f"rdWidth={rdWidth} not supported by AxiLite session; AxiLit session only supports rdWidths of {self.supportedOpWidths}")
    rdAddrNibbles = self.addrBits//4
    rdDataNibbles = rdWidth//4
    rdData = yield self.axiBus.read(rdAddr, length=4)
    rdDataInt:int = int.from_bytes(rdData.data, "little")
    self.debugRdWr(f"rd @ {rdAddr:#0{rdAddrNibbles+2}X} = {rdDataInt:#0{rdDataNibbles+2}X}")
    return rdDataInt