################################################################################
# NRAO ngVLA
################################################################################
# JESD Controller
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile
import dbe_ip_utils.dbe_mmap.jesd_ti_jmode30_consts as jesd_mm
import math

class JesdController(Core):
  def __init__(self, jesdControllerAddrOffset, fpgaWrFunction, fpgaRdFunction, numLanes):
    if(numLanes!=8):
      raise Exception(f"Invalid JESD Controller configuration! numLanes must be 8 but got numLanes={numLanes} instead.")
    self.numLanes = numLanes
    jesdControllerAddrBits = math.ceil(math.log(jesd_mm.JESD_TI_JMODE30_SIZE,2))
    Core.__init__(self, jesdControllerAddrOffset, jesdControllerAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

  def _validateLaneSelection(self, laneNumber):
    if(laneNumber<0 or laneNumber>(self.numLanes-1)):
      raise Exception(f"Invalid JESD lane selection! laneNumber must be >= 0 and <={self.numLanes-1} but got laneNumber={laneNumber} instead.")

  # Sets all config (disables JESD first to update config and returns JESD enable to the initial state)
  def updateConfig(self, sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl):
    alreadyEnabled = self.isEnabled()
    # Ensure that jesd is disabled.
    wrData = 0
    wrData = regCompile(wrData, sysRefDelay, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_SYSREFDELAY_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_SYSREFDELAY_WIDTH, self.regWidth)
    wrData = regCompile(wrData, dataDelayFlag, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_DATADELAYFLAG_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_DATADELAYFLAG_WIDTH, self.regWidth)
    wrData = regCompile(wrData, bitRevCrc, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCRC_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCRC_WIDTH, self.regWidth)
    wrData = regCompile(wrData, bitRevCtrl, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCTRL_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCTRL_WIDTH, self.regWidth)
    self.write(jesd_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL, wrData)
    # Turn JESD back on if it was already enabled
    if(alreadyEnabled):
      self.enable()

  # Returns a tuple containing (sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl, enable)
  def getConfig(self)->tuple[int,int,int,int,int]:
    rdData = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL)
    sysRefDelay = regParse(rdData, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_SYSREFDELAY_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_SYSREFDELAY_WIDTH, self.regWidth)
    dataDelayFlag = regParse(rdData, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_DATADELAYFLAG_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_DATADELAYFLAG_WIDTH, self.regWidth)
    bitRevCrc = regParse(rdData, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCRC_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCRC_WIDTH, self.regWidth)
    bitRevCtrl = regParse(rdData, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCTRL_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_BITREVCTRL_WIDTH, self.regWidth)
    enable = regParse(rdData, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_WIDTH, self.regWidth)
    return (sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl, enable)

  def getConfigInfo(self)->str:
    (sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl, enable) = self.getConfig()
    sysRefDelayNibbles = math.ceil(jesd_mm.JESD_TI_JMODE30_JESDCONTROL_SYSREFDELAY_WIDTH/4)
    config = f"-----------------------------\n" + \
             f"JESD Config\n" + \
             f"-----------------------------\n" + \
             f"System Reference Delay: {sysRefDelay:#0{sysRefDelayNibbles+2}X}\n" + \
             f"Data Delay Flag:        {dataDelayFlag}\n" + \
             f"Bit Reverse CRC:        {bitRevCrc}\n" + \
             f"Bit Reverse PHY:        {bitRevCtrl}\n" + \
             f"Enable:                 {enable}\n"
    return config

  def isEnabled(self)->bool:
    return bool(self.read(jesd_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL,jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_WIDTH, self.regWidth))

  def enable(self):
    self.readModifyWrite(jesd_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL, 1, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_WIDTH)

  def disable(self):
    self.readModifyWrite(jesd_mm.ADDR_JESD_TI_JMODE30_JESDCONTROL, 0, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDCONTROL_JESDENABLE_WIDTH)

  def getLaneLockStatus(self,laneNumber:int, clearOnRead:bool=False)->int:
    self._validateLaneSelection(laneNumber)
    laneLock = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_LANELOCK, laneNumber, 1)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,laneLock,laneNumber,1,self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_LANELOCK,wrData)
    return laneLock

  def getFrameLockStatus(self,laneNumber:int, clearOnRead:bool=False)->int:
    self._validateFrameSelection(laneNumber)
    frameLock = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_FRAMELOCK, laneNumber, 1)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,frameLock,laneNumber,1,self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_FRAMELOCK,wrData)
    return frameLock

  def getFrameCrcErrorStatus(self,laneNumber:int, clearOnRead:bool=False)->int:
    self._validateFrameSelection(laneNumber)
    frameCrcError = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_FRAMECRCERROR, laneNumber, 1)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,frameCrcError,laneNumber,1,self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_FRAMECRCERROR,wrData)
    return frameCrcError

  def getFrameBitErrorStatus(self,laneNumber:int, clearOnRead:bool=False)->int:
    self._validateFrameSelection(laneNumber)
    frameBitError = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_FRAMEBITERROR, laneNumber, 1)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,frameBitError,laneNumber,1,self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_FRAMEBITERROR,wrData)
    return frameBitError

  def getLaneFifoOverflowStatus(self,laneNumber:int, clearOnRead:bool=False)->int:
    self._validateFrameSelection(laneNumber)
    laneFifoOverflow = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_LANEFIFOOVF, laneNumber, 1)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,laneFifoOverflow,laneNumber,1,self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_LANEFIFOOVF,wrData)
    return laneFifoOverflow

  def getLaneFifoUnderflowStatus(self,laneNumber:int, clearOnRead:bool=False)->int:
    self._validateFrameSelection(laneNumber)
    laneFifoUnderflow = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_LANEFIFOUF, laneNumber, 1)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,laneFifoUnderflow,laneNumber,1,self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_LANEFIFOOVF,wrData)
    return laneFifoUnderflow

  def getLaneFifoCount(self,laneNumber)->int:
    self._validateLaneSelection(laneNumber)
    # Assumes that the size of each Lane FIFO FIFO Count takes up the full reg width
    return self.read(jesd_mm.ADDR_JESD_TI_JMODE30_LANEFIFO_0+(self.regBytes*laneNumber),jesd_mm.ADDR_JESD_TI_JMODE30_LANEFIFO_0_FIFOCOUNT, self.regWidth)

  def getLaneStatusInfo(self,laneNumber:int, clearOnRead:bool=False)->str:
    laneLock = self.getLaneLockStatus(laneNumber, clearOnRead)
    frameLock = self.getLaneLockStatus(laneNumber, clearOnRead)
    frameCrcError = self.getFrameCrcErrorStatus(laneNumber, clearOnRead)
    frameBitError = self.getFrameBitErrorStatus(laneNumber, clearOnRead)
    laneFifoOverflow = self.getLaneFifoOverflowStatus(laneNumber, clearOnRead)
    laneFifoUnderflow = self.getLaneFifoUnderflowStatus(laneNumber, clearOnRead)
    laneFifoCount = self.getLaneFifoCount(laneNumber, clearOnRead)

    jesdLaneStatus = f"-----------------------------\n" + \
                     f"JESD LANE {laneNumber} Status\n" + \
                     f"-----------------------------\n" + \
                     f"Lane Lock:           {laneLock}\n" + \
                     f"Frame Lock:          {frameLock}\n" + \
                     f"Frame CRC Error:     {frameCrcError}\n" + \
                     f"Frame Bit Error:     {frameBitError}\n" + \
                     f"Lane FIFO Overflow:  {laneFifoOverflow}\n" + \
                     f"Lane FIFO Underflow: {laneFifoUnderflow}\n" + \
                     f"Lane FIFO Count:     {laneFifoCount}\n"

    return jesdLaneStatus

  def getAllLaneStatusInfo(self, clearnOnRead:bool=False):
    jesdLaneStatus = ""
    for lane in self.numLanes:
      jesdLaneStatus += self.getLaneStatusInfo(lane, clearnOnRead)
    return jesdLaneStatus

  def getJesdParseLaneAlignmentStatus(self,clearOnRead:bool=False)->int:
    laneAlignment = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_JESDPARSEERRORS, jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEALIGNMENT_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEALIGNMENT_WIDTH)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,laneAlignment,jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEALIGNMENT_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEALIGNMENT_WIDTH, self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_JESDPARSEERRORS,wrData)
    return laneAlignment

  def getJesdParseLaneFifoErrorStatus(self,clearOnRead:bool=False)->int:
    laneFifoError = self.read(jesd_mm.ADDR_JESD_TI_JMODE30_JESDPARSEERRORS, jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEFIFOERR_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEFIFOERR_WIDTH)
    if(clearOnRead):
      wrData = 0
      wrData = regCompile(wrData,laneFifoError,jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEFIFOERR_OFFSET, jesd_mm.JESD_TI_JMODE30_JESDPARSEERRORS_LANEFIFOERR_WIDTH, self.regWidth)
      self.write(jesd_mm.ADDR_JESD_TI_JMODE30_JESDPARSEERRORS,wrData)
    return laneFifoError

  def getAllJesdParseStatusInfo(self,clearOnRead:bool=False)->str:
    jesdParseLaneAlignment = self.getJesdParseLaneAlignmentStatus(clearOnRead)
    jesdParseLaneFifoError = self.getJesdParseLaneFifoErrorStatus(clearOnRead)
    jesdParseStatus = f"-----------------------------\n" + \
                      f"JESD Parse Status\n" + \
                      f"-----------------------------\n" + \
                      f"Parse Lane Alignment:  {jesdParseLaneAlignment}\n" + \
                      f"Parse Lane FIFO Error: {jesdParseLaneFifoError}\n"
    return jesdParseStatus                  

  def getAllStatusInfo(self,clearOnRead:bool=False)->str:
    jesdStatus = ""
    jesdStatus += self.getConfigInfo()
    jesdStatus += self.getAllLaneStatusInfo(clearOnRead)
    jesdStatus += self.getAllJesdParseStatusInfo(clearOnRead)
    return jesdStatus