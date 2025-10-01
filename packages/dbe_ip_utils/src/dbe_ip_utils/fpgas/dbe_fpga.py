################################################################################
# NRAO ngVLA
################################################################################
# Container class for DBE FPGA model
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
import math
from dbe_ip_utils.sessions.session import Session
from dbe_ip_utils.fpgas.fpga import Fpga
import dbe_ip_utils.dbe_mmap.dbe_proto_top_consts as dbe_mm
from dbe_ip_utils.driver_utils.regs_utils import vectorize
# All Cores included in the DBE FPGA
from dbe_ip_utils.cores.version import Version
from dbe_ip_utils.cores.clock_checker import ClockChecker
from dbe_ip_utils.cores.jesd import JesdController
from dbe_ip_utils.cores.ethernet import EthernetManager
from dbe_ip_utils.cores.output_packetizer import *
from dbe_ip_utils.cores.switch import *

class DbeFpga(Fpga):

  C_NUM_ETH_MACS = 2

  def __init__(self, session:Session):
    # Initialize Fpga ABC
    dbeAddrBits = 20
    dbeRegWidth = 32
    Fpga.__init__(self, session, dbeAddrBits, dbeRegWidth)

    # Instantiate Cores
    self.version = Version(dbe_mm.ADDR_DBE_PROTO_TOP_FPGA_VER, self.write, self.read)
    
    # Use Version to inform which blocks are included
    self.buildOptions = [0] * 32
    self.buildOptions = vectorize(self.version.getBuildOptions(),32)

    self.clockChecker = ClockChecker(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK, self.write, self.read)
    self.jesdAController = JesdController(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A, self.write, self.read, 8)
    self.jesdBController = JesdController(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B, self.write, self.read, 8)
    self.eth = EthernetManager(dbe_mm.ADDR_DBE_PROTO_TOP_ETH_IP_IF, self.write, self.read)

    self.outputPacketizer = [None] * 2
    if(self.isOutputPacketizerIncluded(outputPacketizerId=0)):
      self.outputPacketizer[0] = OutputPacketizer(dbe_mm.ADDR_DBE_PROTO_TOP_OUTPUT_PACKETIZER0, self.write, self.read, generatorId=0)
    else:
      # Null version throws an exception when public-facing API are called
      # Can customize behavior at later date
      self.outputPacketizer[0] = NullOutputPacketizer(dbe_mm.ADDR_DBE_PROTO_TOP_OUTPUT_PACKETIZER0, self.write, self.read, generatorId=0)

    if(self.isOutputPacketizerIncluded(outputPacketizerId=1)):
      self.outputPacketizer[1] = OutputPacketizer(dbe_mm.ADDR_DBE_PROTO_TOP_OUTPUT_PACKETIZER1, self.write, self.read, generatorId=1)
    else:
      # Null version throws an exception when public-facing API are called
      # Can customize behavior at later date
      self.outputPacketizer[1] = NullOutputPacketizer(dbe_mm.ADDR_DBE_PROTO_TOP_OUTPUT_PACKETIZER1, self.write, self.read, generatorId=1)

    if(self.isSwitchIncluded()):
      self.switch = Switch(dbe_mm.ADDR_DBE_PROTO_TOP_DBE_SWITCH, self.write, self.read)
    else:
      # Null version throws an exception when public-facing API are called
      # Can customize behavior at later date
      self.switch = NullSwitch(dbe_mm.ADDR_DBE_PROTO_TOP_DBE_SWITCH, self.write, self.read)

  def isJesdIncluded(self, jesdId:int)->bool:
    if(jesdId not in range(2)):
      raise Exception("DBE FPGA supports 2 JESD Ports (jesdId = {0,1})")
    return self.buildOptions[0+jesdId]==1

  def isInputProcessIncluded(self)->bool:
    return (self.buildOptions[0]==1 and
            self.buildOptions[1]==1 and
            self.buildOptions[2]==1)

  def isFFTIncluded(self)->bool:
    return self.buildOptions[3]==1

  def isSpecAnalyzerIncluded(self)->bool:
    return self.buildOptions[3]==1

  def isJesdDataCollectorIncluded(self)->bool:
    return self.buildOptions[4]==1

  def isSubbandGeneratorIncluded(self)->bool:
    return (self.buildOptions[5]==1 and
            self.isInputProcessIncluded())
  
  def isSwitchIncluded(self)->bool:
    return self.buildOptions[6]==1

  def isOutputPacketizerIncluded(self, outputPacketizerId:int)->bool:
    if(outputPacketizerId not in range(len(self.outputPacketizer))):
      raise Exception(f"DBE FPGA currently implements {len(self.outputPacketizer)} Output Packetizers; Output Packetizer with outputPacketizerId={outputPacketizerId} currently unsupported.")
    return self.buildOptions[7+outputPacketizerId]
  