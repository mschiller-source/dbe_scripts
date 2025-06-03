################################################################################
# NRAO ngVLA
################################################################################
# Abstract Base Class for representing FPGAs, the IP contained therein,
# the communication channel through which they are interfaced, and the method
# of accessing their memory.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from abc import abstractmethod
from dbe_ip_utils.driver_utils.object_logging import UnloggedObject, LoggedObject
from dbe_ip_utils.sessions.session import Session
from dbe_ip_utils.driver_utils.regs_utils import regCompile,regParse

class Fpga(UnloggedObject):
  @ abstractmethod
  def __init__(self, session:Session, addrBits:int, regWidth:int):
    self.session = session
    self.addrBits = addrBits
    self.minAddrOffset = 0
    self.maxAddrOffset = (2**self.addrBits) - 1
    self.regWidth = regWidth
    super().__init__()

  def _validateAddrOffset(self,addrOffset):
    if(addrOffset<self.minAddrOffset or addrOffset>self.maxAddrOffset):
      raise Exception(f"addrOffset={addrOffset} outside FPGA {self.addrBits}-bit address space ranging from {self.minAddrOffset:#0X} to {self.maxAddrOffset:#0X}")

  # Executes a write to the FPGA
  def write(self, wrAddrOffset:int, wrData:int, wrWidth:int = None):
    self._validateAddrOffset(wrAddrOffset)
    opWidth = self.regWidth if(wrWidth==None) else wrWidth
    wrAddrNibbles = self.addrBits//4
    wrDataNibbles = opWidth//4
    self.debugRdWr(f"wr @ {wrAddrOffset:#0{wrAddrNibbles+2}X} = {wrData:#0{wrDataNibbles+2}X}")
    self.session.write(wrAddrOffset, wrData, opWidth)

  # Executes a read to the FPGA
  def read(self, rdAddrOffset:int, rdParseOffset:int=None, rdParseWidth:int=None, rdWidth:int = None)->int:
    self._validateAddrOffset(rdAddrOffset)
    opWidth = self.regWidth if(rdWidth==None) else rdWidth
    rdInt = self.session.read(rdAddrOffset, opWidth)
    rdAddrNibbles = self.addrBits//4
    rdDataNibbles = opWidth//4
    self.debugRdWr(f"rd @ {rdAddrOffset:#0{rdAddrNibbles+2}X} = {rdInt:#0{rdDataNibbles+2}X}")
    if(rdParseOffset!=None and rdParseWidth!=None):
      rdInt = regParse(rdInt,rdParseOffset,rdParseWidth,opWidth)
    return rdInt

  # Executes a read/modify/write to the FPGA
  def readModifyWrite(self, addrOffset:int, insertData:int, insertOffset:int=None, insertWidth:int=None, rdWrWidth:int = None):
    opWidth = self.regWidth if(rdWrWidth==None) else rdWrWidth
    rdData = self.read(addrOffset, opWidth)
    wrData = regCompile(rdData, insertData, insertOffset, insertWidth, opWidth)
    self.write(addrOffset, wrData, opWidth)