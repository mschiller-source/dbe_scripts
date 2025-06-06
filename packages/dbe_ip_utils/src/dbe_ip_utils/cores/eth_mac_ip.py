################################################################################
# NRAO ngVLA
################################################################################
# Intel F-Tile Ethernet Hard MAC
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile
import dbe_ip_utils.dbe_mmap.eth_mac_ip_regs_consts as eth_mac_mm
import math, random

class EthernetMac(Core):
  def __init__(self, ethMacAddrOffset, fpgaWrFunction, fpgaRdFunction):
    ethMacAddrBits = math.ceil(math.log(eth_mac_mm.ETH_MAC_IP_REGS_SIZE,2))
    Core.__init__(self, ethMacAddrOffset, ethMacAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    
    # Pre-init some attributes during initialization
    # These might be useful in controlling how the driver handles certain code
    self.eth_rate_gbps = 0
    self.xcvr_type = ""
    self.numLanes = 0

  def initFromIpConfig(self):
    rdData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_GUI_OPTIONS_NUM_LANES)
    # Set eth_rate_gbps
    eth_rate_rd = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_ETH_RATE_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_ETH_RATE_WIDTH, self.regWidth)
    if(eth_rate_rd==0):
      self.eth_rate_gbps = 10
    elif(eth_rate_rd==1):
      self.eth_rate_gbps = 25
    elif(eth_rate_rd==2):
      self.eth_rate_gbps = 40
    elif(eth_rate_rd==3):
      self.eth_rate_gbps = 50
    elif(eth_rate_rd==4):
      self.eth_rate_gbps = 100
    elif(eth_rate_rd==5):
      self.eth_rate_gbps = 200
    elif(eth_rate_rd==6):
      self.eth_rate_gbps = 400
    else:
      raise Exception(f"Got an unexpected rate config from Ethernet MAC; got {eth_rate_rd}")
    # Set xcvr_type
    xcvr_type_rd = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_XCVR_TYPE_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_XCVR_TYPE_WIDTH, self.regWidth)
    if(xcvr_type_rd==0):
      self.xcvr_type = "FGT"
    elif(xcvr_type_rd==0):
      self.xcvr_type = "FHT"
    else:
      raise Exception(f"Got an unexpected xcvr_type config from Ethernet MAC; got {xcvr_type_rd}")
    # Set num_lanes
    self.num_lanes = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_NUM_LANES_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_NUM_LANES_WIDTH, self.regWidth)

  def testScratchRegister(self):
    randomWrData = random.randint(0,2**32-1)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_QHIP_SCRATCH, randomWrData)
    scratchReadData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_QHIP_SCRATCH)
    if(scratchReadData!=randomWrData):
      raise Exception(f"Read the incorrect data from the Ethernet MAC's scratch registers; expected {randomWrData:#0{self.regNibbles+2}X} but got {scratchReadData:#0{self.regNibbles+2}X} instead.")

  def getSoftResetStatus(self)->tuple[int,int,int]:
    rdData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL)
    eio_sys_rst = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_EIO_SYS_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_EIO_SYS_RST_WIDTH, self.regWidth)
    tx_rst = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_TX_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_TX_RST_WIDTH, self.regWidth)
    rx_rst = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_RX_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_RX_RST_WIDTH, self.regWidth)
    return (eio_sys_rst, tx_rst, rx_rst)

  def getResetAckNStatus(self)->tuple[int,int,int]:
    rdData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_RESET_STATUS)
    global_reset = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_RESET_STATUS_RST_ACK_N_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_RESET_STATUS_RST_ACK_N_WIDTH, self.regWidth)
    tx_rst = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_RESET_STATUS_TX_RST_ACK_N_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_RESET_STATUS_TX_RST_ACK_N_WIDTH, self.regWidth)
    rx_rst = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_RESET_STATUS_RX_RST_ACK_N_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_RESET_STATUS_RX_RST_ACK_N_WIDTH, self.regWidth)
    return (global_reset, tx_rst, rx_rst)

  # Returns an int wherein each bit represents one lane's TX PLL lock status
  def getTxPllStatus(self)->int:
    return (self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_PHY_TX_PLL_LOCKED, eth_mac_mm.ETH_MAC_IP_REGS_PHY_TX_PLL_LOCKED_TX_PLL_LOCKED_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_PHY_TX_PLL_LOCKED_TX_PLL_LOCKED_WIDTH))

  # Returns an int wherein each bit represents one lane's RX CDR PLL lock status
  def getRxCdrPllStatus(self)->int:
    return (self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_PHY_RX_CDR_PLL_LOCKED, eth_mac_mm.ETH_MAC_IP_REGS_PHY_RX_CDR_PLL_LOCKED_RX_CDR_PLL_LOCKED_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_PHY_RX_CDR_PLL_LOCKED_RX_CDR_PLL_LOCKED_WIDTH))

  def areTxLanesStable(self)->bool:
    txLanesStable = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_PCS_STATUS, eth_mac_mm.ETH_MAC_IP_REGS_PCS_STATUS_TX_LANES_STABLE_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_PCS_STATUS_TX_LANES_STABLE_WIDTH)
    if(txLanesStable==1):
      return True
    else:
      return False

  def isRxPcsReady(self)->bool:
    rxPcsReady = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_PCS_STATUS, eth_mac_mm.ETH_MAC_IP_REGS_PCS_STATUS_RX_PCS_READY_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_PCS_STATUS_RX_PCS_READY_WIDTH)
    if(rxPcsReady==1):
      return True
    else:
      return False

  def getStatusInfo(self)->str:
    config = ""
    # Config a build-time
    config += f"--------------------------\n" + \
              f"IP Settings\n" + \
              f"--------------------------\n" + \
              f"Ethernet MAC Rate:  {self.eth_rate_gbps}G\n" + \
              f"XCVR Type           {self.xcvr_type}\n" + \
              f"Number of Lanes:    {self.num_lanes}\n"
    # Soft reset state
    softResetStatus = self.getSoftResetStatus()
    config += f"--------------------------\n" + \
              f"Soft Reset Status\n" + \
              f"--------------------------\n" + \
              f"EIO Sys Soft Reset: {softResetStatus[0]}\n" + \
              f"TX Soft Reset:      {softResetStatus[1]}\n" + \
              f"RX Soft Reset:      {softResetStatus[2]}\n"
    # Reset ACK_N state
    resetAckStatus = self.getResetAckNStatus()
    config += f"--------------------------\n" + \
              f"Reset ACK_N Status\n" + \
              f"--------------------------\n" + \
              f"Global Reset ACK_N: {resetAckStatus[0]}\n" + \
              f"TX Reset ACK_N:     {resetAckStatus[1]}\n" + \
              f"RX Reset ACK_N:     {resetAckStatus[2]}\n"
    # PCS status
    txLanesStable = self.areTxLanesStable()
    rxPcsReady = self.isRxPcsReady()
    config += f"--------------------------\n" + \
              f"PCS Status\n" + \
              f"--------------------------\n" + \
              f"TX Lanes Stable:   {txLanesStable}\n" + \
              f"RX PCS Ready:      {rxPcsReady}\n"
    return config