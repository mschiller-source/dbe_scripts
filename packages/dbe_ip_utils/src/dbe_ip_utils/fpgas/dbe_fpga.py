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
# All Cores included in the DBE FPGA
from dbe_ip_utils.cores.version import Version
from dbe_ip_utils.cores.clock_checker import ClockChecker
from dbe_ip_utils.cores.jesd import JesdController
from dbe_ip_utils.cores.ethernet import EthernetManager
from dbe_ip_utils.cores.output_packetizer import OutputPacketizer
from dbe_ip_utils.cores.switch import Switch

class DbeFpga(Fpga):
  def __init__(self, session:Session):
    # Initialize Fpga ABC
    dbeAddrBits = 20
    dbeRegWidth = 32
    Fpga.__init__(self, session, dbeAddrBits, dbeRegWidth)

    # Instantiate Cores
    self.version = Version(dbe_mm.ADDR_DBE_PROTO_TOP_FPGA_VER, self.write, self.read)
    self.clockChecker = ClockChecker(dbe_mm.ADDR_DBE_PROTO_TOP_CLOCKCHECK, self.write, self.read)
    self.jesdAController = JesdController(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30A, self.write, self.read, 8)
    self.jesdBController = JesdController(dbe_mm.ADDR_DBE_PROTO_TOP_JESD_MODE30B, self.write, self.read, 8)
    self.eth = EthernetManager(dbe_mm.ADDR_DBE_PROTO_TOP_ETH_IP_IF, self.write, self.read)
    self.outputPacketizer = [None] * 2
    self.outputPacketizer[0] = OutputPacketizer(dbe_mm.ADDR_DBE_PROTO_TOP_OUTPUT_PACKETIZER0, self.write, self.read, 1)
    self.outputPacketizer[1] = OutputPacketizer(dbe_mm.ADDR_DBE_PROTO_TOP_OUTPUT_PACKETIZER1, self.write, self.read, 1)
    self.switch = Switch(dbe_mm.ADDR_DBE_PROTO_TOP_DBE_SWITCH, self.write, self.read)