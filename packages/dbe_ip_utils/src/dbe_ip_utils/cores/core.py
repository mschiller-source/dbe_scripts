################################################################################
# NRAO ngVLA
################################################################################
# Abstract Base Class that unifies the interface to specific FPGA functionality:
#   - Generally, a core is anything with it's own address space.
#   - A single logical FPGA function could also be broken up into multiple files
#     by deriving a container base class from this ABC and further inheriting from
#     the new container base class for the remaining core files.
#   - Multiple FPGA functions could be combined into a single core to ease coordination
#     between those functions as long as they share the SAME address space.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from abc import abstractmethod
import inspect
from dbe_ip_utils.driver_utils.object_logging import UnloggedObject, LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regCompile
import dbe_ip_utils.dbe_mmap.aximm_reset_consts as resets_mm

class UnimplementedException(Exception):
  def __init__(self, message:str):
    super().__init__(message)

# Metaclass that wraps methods of a class with exception functionality
# Used to assured that any public-facing API isn't called by a null version of a class
class UnimplementedMeta(type):
  def createPreemptionFunction(unimplementedClassName:str, unimplementedFunctionName:str):
    def preempt(*args, **kwargs):
      raise UnimplementedException(f"Called {unimplementedFunctionName}(...) using {unimplementedClassName}")

    return preempt

  def __new__(mcs, classname, bases, body):
    # For the current class
    for name, value in body.items():
      if(not inspect.isfunction(value) or name=="__init__" or "__" in name):
        pass
      else:
        body[name] = mcs.createPreemptionFunction(classname, name)

    # For the parent class
    for name, value in bases[0].__dict__.items():
      if(not inspect.isfunction(value) or name=="__init__" or "__" in name):
        pass
      else:
        body[name] = mcs.createPreemptionFunction(classname, name)
    return super(UnimplementedMeta, mcs).__new__(mcs, classname, bases, body)

class CorePrototype(UnloggedObject):
  @abstractmethod
  def __init__(self, coreAddressOffset, coreAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32):
    pass

  @abstractmethod
  def _validateAddrOffset(self,addrOffset):
    pass

  @abstractmethod
  def write(self, wrAddrOffset:int, wrData:int, wrWidth:int = None):
    pass

  @abstractmethod
  def read(self, rdAddrOffset:int, rdParseOffset:int=None, rdParseWidth:int=None, rdWidth:int = None)->int:
    pass

  @abstractmethod
  def readModifyWrite(self, addrOffset:int, insertData:int, insertOffset:int, insertWidth:int, rdWrWidth:int = None):
    pass

class NullCore(CorePrototype):
  @abstractmethod
  def __init__(self, coreAddressOffset, coreAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32):
    pass

  def _validateAddrOffset(self,addrOffset):
    pass

  def write(self, wrAddrOffset:int, wrData:int, wrWidth:int = None):
    pass

  def read(self, rdAddrOffset:int, rdParseOffset:int=None, rdParseWidth:int=None, rdWidth:int = None)->int:
    pass

  def readModifyWrite(self, addrOffset:int, insertData:int, insertOffset:int, insertWidth:int, rdWrWidth:int = None):
    pass

class Core(CorePrototype):
  @abstractmethod
  def __init__(self, coreAddressOffset, coreAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32):
    self.coreAddressOffset = coreAddressOffset
    self.coreAddrBits = coreAddrBits
    self.minAddrOffset = 0
    self.maxAddrOffset = (2**self.coreAddrBits) - 1
    self.regWidth = regWidth
    if(self.regWidth%8!=0):
      raise Exception("Core register size must be byte aligned (i.e. a multiple of 8)")
    self.regBytes = self.regWidth//8
    self.regNibbles = self.regWidth//4
    self.fpgaWrFunction = fpgaWrFunction
    self.fpgaRdFunction = fpgaRdFunction
    super().__init__(self.coreAddressOffset, self.coreAddrBits, self.fpgaWrFunction, self.fpgaRdFunction, self.regWidth)

  def _validateAddrOffset(self,addrOffset):
    if(addrOffset<self.minAddrOffset or addrOffset>self.maxAddrOffset):
      raise Exception(f"addrOffset={addrOffset:#0X} outside core {self.coreAddrBits}-bit address space ranging from {self.minAddrOffset:#0X} to {self.maxAddrOffset:#0X}")

  # Executes a write to the core
  def write(self, wrAddrOffset:int, wrData:int, wrWidth:int = None):
    self._validateAddrOffset(wrAddrOffset)
    opWidth = self.regWidth if(wrWidth==None) else wrWidth
    wrAddrNibbles = self.coreAddrBits//4
    wrDataNibbles = opWidth//4
    self.debugRdWr(f"wr @ {wrAddrOffset:#0{wrAddrNibbles+2}X} = {wrData:#0{wrDataNibbles+2}X}")
    self.fpgaWrFunction(self.coreAddressOffset+wrAddrOffset, wrData, opWidth)

  # Executes a read to the core
  def read(self, rdAddrOffset:int, rdParseOffset:int=None, rdParseWidth:int=None, rdWidth:int = None)->int:
    self._validateAddrOffset(rdAddrOffset)
    opWidth = self.regWidth if(rdWidth==None) else rdWidth
    rdInt = self.fpgaRdFunction(self.coreAddressOffset+rdAddrOffset, rdParseOffset, rdParseWidth, opWidth)
    rdAddrNibbles = self.coreAddrBits//4
    rdDataNibbles = opWidth//4
    self.debugRdWr(f"rd @ {rdAddrOffset:#0{rdAddrNibbles+2}X} = {rdInt:#0{rdDataNibbles+2}X}")
    return rdInt

  # Executes a read/modify/write to the core
  def readModifyWrite(self, addrOffset:int, insertData:int, insertOffset:int, insertWidth:int, rdWrWidth:int = None):
    opWidth = self.regWidth if(rdWrWidth==None) else rdWrWidth
    rdData = self.read(addrOffset, opWidth)
    wrData = regCompile(rdData, insertData, insertOffset, insertWidth, opWidth)
    self.write(addrOffset, wrData, opWidth)