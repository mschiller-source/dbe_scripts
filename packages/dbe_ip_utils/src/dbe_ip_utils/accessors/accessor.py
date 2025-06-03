################################################################################
# NRAO ngVLA
################################################################################
# Abstract Base Class that unifies various access methods for reading/writing
# to an FPGA through certain types of Sessions. Specifically, an Accessor refers
# to a stand-alone executable, command, or subprocess that is callable herein.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.driver_utils.object_logging import UnloggedObject, LoggedObject
from abc import ABC, abstractmethod

class Accessor(UnloggedObject):
  @abstractmethod
  def __init__(self):
    super().__init__()

  ############################
  # Abstract Methods
  ############################
  # Returns a string representing the facility for accessing FPGA memory through a write
  @abstractmethod
  def writeCmd(self, wrAddr:int, wrData:int, wrWidth:int) -> str:
    return ""

  # Returns a string representing the facility for accessing FPGA memory through a read
  @abstractmethod
  def readCmd(self, rdAddr:int, rdWidth:int) -> str:
    return ""

  # Returns the integer representation of the requested read from the raw output of the accessor read method
  @abstractmethod
  def parseReadResult(self, rdResult:str) -> int:
    return 0