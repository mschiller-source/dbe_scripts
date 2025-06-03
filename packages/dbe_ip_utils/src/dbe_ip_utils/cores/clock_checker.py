################################################################################
# NRAO ngVLA
################################################################################
# Provides information on internal clocks
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.cores.axi_resets import AxiResetController
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile
import dbe_ip_utils.dbe_mmap.clock_checker_consts as cc_mm
import math, time

class ClockChecker(Core):
  def __init__(self, clockCheckerAddrOffset, fpgaWrFunction, fpgaRdFunction):
    clockCheckerAddrBits = math.ceil(math.log(cc_mm.CLOCK_CHECKER_SIZE,2))
    Core.__init__(self, clockCheckerAddrOffset, clockCheckerAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.numClocks = 8
    self.axiResets = AxiResetController(cc_mm.ADDR_CLOCK_CHECKER_CLKCNTRESET, self.write, self.read,self.numClocks-1) # Don't need a reset for the AXI clock domain itself
    self.clkNameMap = [""] * self.numClocks
    self.clkExpectedFrequencyMHzMap = [0.0] * self.numClocks

    # Clock 0 --> AXI CLK
    self.clkNameMap[0] = "AXI Clock"
    self.clkExpectedFrequencyMHzMap[0] = 100.0

    # Clock 1 --> DSP/2 CLK
    self.clkNameMap[1] = "DSP/2 Clock"
    self.clkExpectedFrequencyMHzMap[1] = 266.66

    # Clock 2 --> JESD FRAME CLK
    self.clkNameMap[2] = "JESD Frame Clock"
    self.clkExpectedFrequencyMHzMap[2] = 200.0

    # Clock 3 --> JESD XCVR CLK
    self.clkNameMap[3] = "JESD XCVR Clock"
    self.clkExpectedFrequencyMHzMap[3] = 412.5

    # Clock 4 --> DDR A CLK
    self.clkNameMap[4] = "DDR A Clock"
    self.clkExpectedFrequencyMHzMap[4] = 333.33

    # Clock 5 --> DDR B CLK
    self.clkNameMap[5] = "DDR B Clock"
    self.clkExpectedFrequencyMHzMap[5] = 333.33

    # Clock 6 --> Eth MAC 0 TX CLK
    self.clkNameMap[6] = "ETH MAC 0 TX Clock"
    self.clkExpectedFrequencyMHzMap[6] = 415.078125

    # Clock 7 --> Eth MAC 0 TX CLK
    self.clkNameMap[7] = "ETH MAC 1 TX Clock"
    self.clkExpectedFrequencyMHzMap[7] = 415.078125

  def _estimateFrequency(self,startCnt:int,endCnt:int, sleeptime_in_seconds:int)->tuple[int,float]:
    if endCnt<startCnt:
        #print(f"Wrapping!")
        tend=int(endCnt)+2**32
        tstart=int(startCnt)
    else:
        tend=int(endCnt)
        tstart=int(startCnt)         
    tcycles_elapsed = tend-tstart
    tcycles_per_second = float(tcycles_elapsed)/sleeptime_in_seconds/1E6
    return (tcycles_elapsed, tcycles_per_second)

  # Returns a list containing the PLL Status for each clock
  def getPllStatus(self)->list[int]:
    rdReg=self.read(cc_mm.ADDR_CLOCK_CHECKER_PLLSTATUS)
    pllStatus = [0] * self.numClocks
    for clk in range(self.numClocks):
      pllStatus[clk] = regParse(rdReg,clk,1,self.regWidth)
    return pllStatus 

  # Returns a list of tuples containing the frequency information for each clock
  def getFrequencyEstimates(self, sleeptime_in_seconds)->list[tuple[int,float]]:
    # Need to get start/stop cnts in bulk
    startCnts = [self.read(cc_mm.ADDR_CLOCK_CHECKER_CLOCKCOUNT_AXI+(word*self.regBytes)) for word in range(self.numClocks)]
    time.sleep(sleeptime_in_seconds)
    endCnts = [self.read(cc_mm.ADDR_CLOCK_CHECKER_CLOCKCOUNT_AXI+(word*self.regBytes)) for word in range(self.numClocks)]
    frequencyInfo = [(0, 0.0)] * self.numClocks
    for clk in range(self.numClocks):
      frequencyInfo[clk] = self._estimateFrequency(startCnts[clk],endCnts[clk],sleeptime_in_seconds)
    return frequencyInfo

  # Formats a string containing important clock information
  def getClockInfo(self,sleeptime_in_seconds)->str:
    pllStatus = self.getPllStatus()
    frequencyInfo = self.getFrequencyEstimates(sleeptime_in_seconds)
    status = ""
    for clk in range(self.numClocks):
      clkName = self.clkNameMap[clk]
      clkExpectedFrequencyMHz = self.clkExpectedFrequencyMHzMap[clk]
      clkPllStatus = pllStatus[clk]
      (clkElapsedCycles, clkEstimatedFrequencyMHz) = frequencyInfo[clk]
      # Format Header
      status += "".join(["-"]*(len(clkName)+10)) + "\n" + \
                f"{clkName} Info\n" + \
                "".join(["-"]*(len(clkName)+10)) + "\n"
      # Conditionally add warning message
      if sleeptime_in_seconds>4:
        status+="Possible uncorrected counter overflows!\n"
      # Fill in info
      status += f"PLL Status:          {clkPllStatus}\n" + \
                f"Elapsed Cycles:      {clkElapsedCycles} cycles over {sleeptime_in_seconds} second(s)\n" + \
                f"Estimated Frequency: {clkEstimatedFrequencyMHz} MHz\n" + \
                f"Expected Frequency:  {clkExpectedFrequencyMHz} MHz\n"
    return status

