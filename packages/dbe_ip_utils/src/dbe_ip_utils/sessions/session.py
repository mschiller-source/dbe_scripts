################################################################################
# NRAO ngVLA
################################################################################
# Abstract Base Class that unifies the entry point for accessing FPGA registers.
# A Session is the sole mechanism through which the FPGA ABC and its derived concrete
# classes attempt to performan register reads and writes to the FPGA.
# The underlying means through which this is achieved falls on the Session to implement.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.driver_utils.object_logging import UnloggedObject, LoggedObject
from abc import abstractmethod

class Session(UnloggedObject):
  @abstractmethod
  def __init__(self):
    super().__init__()

  ############################
  # Abstract Methods
  ############################
  # Function for executing writes to the attached FPGA
  @abstractmethod
  def write(self, wrAddr:int, wrData:int, wrWidth:int):
    pass

  # Function for executing reads and retrieving data from the attached FPGA
  @abstractmethod
  def read(self, rdAddr:int, rdWidth:int) -> int:
    return 0