################################################################################
# NRAO ngVLA
################################################################################
# FPGA Version Info
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse
import dbe_ip_utils.dbe_mmap.aximm_fpga_version_consts as ver_mm
import math

class Version(Core):
  def __init__(self, versionAddrOffset, fpgaWrFunction, fpgaRdFunction):
    versionAddrBits = math.ceil(math.log(ver_mm.AXIMM_FPGA_VERSION_SIZE,2))
    Core.__init__(self, versionAddrOffset, versionAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

  # Reads the Version ROM
  def getBuildTimeMDY(self)->str:
    # Read and parse build year/month/day reg
    rdReg = self.read(ver_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR)
    vyear = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR_BUILD_YEAR_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR_BUILD_YEAR_WIDTH, self.regWidth)
    vday = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR_BUILD_DAY_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR_BUILD_DAY_WIDTH, self.regWidth)
    vmonth = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR_BUILD_MONTH_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_DAY_MONTH_YEAR_BUILD_MONTH_WIDTH, self.regWidth)
    return f"{vmonth}-{vday}-{vyear}"

  def getBuildTimeHMS(self)->str:
    # Read and parse build hour/minute/second reg
    rdReg = self.read(ver_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_HH_MM_SS)
    vhour = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_BUILD_HOUR_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_BUILD_HOUR_WIDTH, self.regWidth)
    vminute = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_BUILD_MINUTE_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_BUILD_MINUTE_WIDTH, self.regWidth)
    vsecond = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_BUILD_SECOND_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_BUILD_SECOND_WIDTH, self.regWidth)
    return f"{vhour}:{vminute}:{vsecond}"

  # Returns a tuple containing ints (autobuild, releasebuild, devbranch, mainbranch)
  def getBuildFlags(self)->tuple[int, int, int, int]:
    # Parse build flags (from build hour/minute/second reg)
    rdReg = self.read(ver_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_HH_MM_SS)
    autobuild = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_AUTOBUILD_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_AUTOBUILD_WIDTH, self.regWidth)
    releasebuild = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_RELEASE_BUILD_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_RELEASE_BUILD_WIDTH, self.regWidth)
    devbuild = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_DEV_BRANCH_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_DEV_BRANCH_WIDTH, self.regWidth)
    mainbuild = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_MAIN_BRANCH_OFFSET, ver_mm.AXIMM_FPGA_VERSION_BUILD_HH_MM_SS_MAIN_BRANCH_WIDTH, self.regWidth)
    return (autobuild, releasebuild, devbuild, mainbuild)

  def getBuildOptions(self)->int:
    return self.read(ver_mm.ADDR_AXIMM_FPGA_VERSION_BUILD_OPTIONS)

  def getSemanticVersion(self)->str:
    # Read and parse build version reg
    rdReg = self.read(ver_mm.ADDR_AXIMM_FPGA_VERSION_SEMANTIC_VERSION)
    vmajor = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_SEMANTIC_VERSION_MAJOR_VERSION_OFFSET, ver_mm.AXIMM_FPGA_VERSION_SEMANTIC_VERSION_MAJOR_VERSION_WIDTH, self.regWidth)
    vminor = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_SEMANTIC_VERSION_MINOR_VERSION_OFFSET, ver_mm.AXIMM_FPGA_VERSION_SEMANTIC_VERSION_MINOR_VERSION_WIDTH, self.regWidth)
    vpatch = regParse(rdReg, ver_mm.AXIMM_FPGA_VERSION_SEMANTIC_VERSION_PATCH_VERSION_OFFSET, ver_mm.AXIMM_FPGA_VERSION_SEMANTIC_VERSION_PATCH_VERSION_WIDTH, self.regWidth)
    return f"{vmajor}.{vminor}.{vpatch}"

  def getGitCommitSHA(self)->str:
    # Read and parse build version reg
    sha = self.read(ver_mm.ADDR_AXIMM_FPGA_VERSION_GIT_HASH)
    return f"{sha:#010X}"

  def getGitCommitMessage(self)->str:
    string_to_build = ''
    for word in range(256):
      rdReg = self.read(ver_mm.ADDR_AXIMM_FPGA_VERSION_GITDESCRIBESTRING+(word*self.regBytes)) # Convert to byte address
      for byte in range(self.regBytes):
        temp_char = chr(regParse(rdReg,byte*8,8,self.regWidth))
        if temp_char==0:
          # Don't add null characters to string
          return string_to_build
        else:
          string_to_build += temp_char
    # Shouldn't reach here since the message should be terminated by a null character
    return string_to_build

  def getAllInfo(self)->str:
    buildTimeMDY = self.getBuildTimeMDY()
    buildTimeHMS = self.getBuildTimeHMS()
    semanticVersion = self.getSemanticVersion()
    gitSHA = self.getGitCommitSHA()

    allInfo = f"FPGA Version:\n" + \
              f"dmy:       {buildTimeMDY}\n" + \
              f"hhmmss:    {buildTimeHMS}\n" + \
              f"semanticv: {semanticVersion}\n" + \
              f"githash:   {gitSHA}\n"

    (autobuild, releasebuild, devbuild, mainbuild) = self.getBuildFlags()
    if autobuild==1:
        allInfo +="Automatic Build Detected\n"
    if releasebuild==1:
        allInfo +="Release build detected\n"
    if devbuild==1:
        allInfo +="Dev build detected\n"
    if mainbuild==1:
        allInfo +="Main build detected\n"

    allInfo +="----- ROM Content -----\n"
    allInfo += self.getGitCommitMessage()
    return allInfo