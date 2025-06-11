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
from dbe_ip_utils.cores.eth_mac_ip import EthernetMac
from dbe_ip_utils.cores.eth_mac_ip_adapter import EthernetMacIpAdapter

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
    # Cheby doesn't produce a unique offset for blocks in the MAC IP submap -- calculate the offset based on block size
    ethMac0Offset = dbe_mm.ADDR_DBE_PROTO_TOP_ETH_MAC_IP
    self.ethMac0 = EthernetMac(ethMac0Offset, self.write, self.read)
    ethMac1Offset = ethMac0Offset + 2**(math.ceil(math.log(dbe_mm.DBE_PROTO_TOP_ETH_ETH_MAC_0_REGS_SIZE,2)))
    self.ethMac1 = EthernetMac(ethMac1Offset, self.write, self.read)
    ethMacIpAdapter0Offset = ethMac1Offset + 2**(math.ceil(math.log(dbe_mm.DBE_PROTO_TOP_ETH_ETH_MAC_1_REGS_SIZE,2)))
    self.ethMacIpAdapter0 = EthernetMacIpAdapter(ethMacIpAdapter0Offset, self.write, self.read)
    ethMacIpAdapter1Offset = ethMacIpAdapter0Offset + 2**(math.ceil(math.log(dbe_mm.ETH_MAC_IP_ADAPTER_SIZE,2)))
    self.ethMacIpAdapter1 = EthernetMacIpAdapter(ethMacIpAdapter1Offset, self.write, self.read)