################################################################################
# NRAO ngVLA
################################################################################
# AXI-based Soft Reset Controller
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
import dbe_ip_utils.dbe_mmap.aximm_reset_consts as resets_mm
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
import math

class AxiResetController(Core):
  def __init__(self, axiResetControllerAddrOffset, fpgaWrFunction, fpgaRdFunction, numResets):
    if(numResets<1 or numResets>16):
      raise Exception(f"Invalid AXI reset configuration! numResets must be >=1 or <=16 but got numResets={numResets} instead.")
    self.numResets = numResets
    axiResetControllerAddrBits = math.ceil(math.log(resets_mm.AXIMM_RESET_SIZE,2))
    Core.__init__(self, axiResetControllerAddrOffset, axiResetControllerAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

  def _validateResetSelection(self, resetNumber):
    if(resetNumber<0 or resetNumber>(self.numResets-1)):
      raise Exception(f"Invalid AXI reset selection! resetNumber must be >=0 or <={self.numResets-1} but got resetNumber={resetNumber} instead.")

  def getResetControl(self,resetNumber)->int:
    return self.read(resets_mm.ADDR_AXIMM_RESET_RESETCONTROL, resetNumber, 1)

  # Returns an int wherein each bit represents the reset control of one of a reset controlled by this block.
  # This function is different than getAllResetStatus(). This function returns what resets have been requested.
  def getAllResetControls(self)->int:
    return self.read(resets_mm.ADDR_AXIMM_RESET_RESETCONTROL, 0, self.numResets)

  def getResetStatus(self,resetNumber)->int:
    return self.read(resets_mm.ADDR_AXIMM_RESET_RESETSTATUS, resetNumber, 1)

  # Returns an int wherein each bit represents the reset status of one of a reset controlled by this block
  # This function is different than getAllResetControls(). This function returns what resets have been synchronized to the target domain.
  def getAllResetStatus(self)->int:
    return self.read(resets_mm.ADDR_AXIMM_RESET_RESETSTATUS, 0, self.numResets)

  def releaseReset(self, resetNumber):
    self._validateResetSelection(resetNumber)
    # All AXI resets are activate-low resets
    self.readModifyWrite(resets_mm.ADDR_AXIMM_RESET_RESETCONTROL, 1, resetNumber, 1)

  def applyReset(self, resetNumber):
    self._validateResetSelection(resetNumber)
    # All AXI resets are activate-low resets
    self.readModifyWrite(resets_mm.ADDR_AXIMM_RESET_RESETCONTROL, 0, resetNumber, 1)

  def releaseAllResets(self):
    for reset in range(self.numResets):
      self.releaseReset(reset)

  def applyAllResets(self):
    for reset in range(self.numResets):
      self.applyReset(reset)