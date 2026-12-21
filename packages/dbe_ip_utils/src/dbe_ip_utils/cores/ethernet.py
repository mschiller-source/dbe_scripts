################################################################################
# NRAO ngVLA
################################################################################
# Intel F-Tile Ethernet Hard MAC
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.cores.axi_resets import AxiResetController
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile, vectorize
import dbe_ip_utils.dbe_mmap.eth_mac_ip_adapter_consts as eth_mac_ip_adapter_mm
import dbe_ip_utils.dbe_mmap.eth_mac_ip_regs_consts as eth_mac_mm
import dbe_ip_utils.dbe_mmap.eth_xcvr_ip_regs_consts as eth_xcvr_mm
from dbe_ip_utils.dbe_mmap.dbe_proto_top_consts import DBE_PROTO_TOP_ETH_IP_IF_SIZE
import math, random

class EthernetXcvrUpperAddressMap:
  # Class variable
  upperAddrMap = {}
  upperAddrMap[eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_XCVR_LINK_TEST_CTRL] = 0x9
  upperAddrMap[eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_XCVR_PHY_TEST_CTRL]  = 0x9
  upperAddrMap[eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_CFG_LANE_NUMBER]     = 0xF
  
  @classmethod
  def map(cls, targetAddr:int)->int:
    try:
      return cls.upperAddrMap[targetAddr]
    except Exception as e:
      raise e

class EthernetXcvr(Core):
  def __init__(self, ethXcvrAddrOffset, fpgaWrFunction, fpgaRdFunction, xcvrId, xcvrSelectFunction, xcvrAddrExtFunction):
    ethXcvrAddrBits = math.ceil(math.log(eth_mac_mm.ETH_MAC_IP_REGS_SIZE,2))
    Core.__init__(self, ethXcvrAddrOffset, ethXcvrAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.xcvrId = xcvrId
    self.xcvrSelectFunction = xcvrSelectFunction
    self.xcvrAddrExtFunction = xcvrAddrExtFunction
    self.__initFromIpConfig()

  def __initFromIpConfig(self):
    rdData = self.read(eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_CFG_LANE_NUMBER)
    self.landId = regParse(rdData, eth_xcvr_mm.ETH_XCVR_IP_REGS_CFG_LANE_NUMBER_LANE_ID_OFFSET, eth_xcvr_mm.ETH_XCVR_IP_REGS_CFG_LANE_NUMBER_LANE_ID_WIDTH, self.regWidth)
    self.quadId = regParse(rdData, eth_xcvr_mm.ETH_XCVR_IP_REGS_CFG_LANE_NUMBER_QUAD_ID_OFFSET, eth_xcvr_mm.ETH_XCVR_IP_REGS_CFG_LANE_NUMBER_QUAD_ID_WIDTH, self.regWidth)

  def __preReadWrite(self, addrOffset:int):
    self.xcvrSelectFunction(self.xcvrId)
    self.xcvrAddrExtFunction(EthernetXcvrUpperAddressMap.map(addrOffset))

  # Need to override the read function to handle XCVR selection and address extension
  def read(self, rdAddrOffset:int, rdParseOffset:int=None, rdParseWidth:int=None, rdWidth:int = None)->int:
    self.__preReadWrite(rdAddrOffset)
    return super().read(rdAddrOffset, rdParseOffset, rdParseWidth, rdWidth)

  # Need to override the write function to handle XCVR selection and address extension
  def write(self, wrAddrOffset:int, wrData:int, wrWidth:int = None):
    self.__preReadWrite(wrAddrOffset)
    super().write(wrAddrOffset, wrData, wrWidth)

  # Also must override the readModifyWrite function to make sure the correct read/write functions are called (the overridden copies)
  def readModifyWrite(self, addrOffset:int, insertData:int, insertOffset:int, insertWidth:int, rdWrWidth:int = None):
    opWidth = self.regWidth if(rdWrWidth==None) else rdWrWidth
    rdData = self.read(addrOffset, opWidth)
    wrData = regCompile(rdData, insertData, insertOffset, insertWidth, opWidth)
    self.write(addrOffset, wrData, opWidth)

  def enableLoopback(self):
    # Per a TCL file included in the Intel F-Tile 400G example design, the correct command/data to write seems to depend on the laneId (?)
    if(self.landId==0):
      wrData0 = 0x6A040
      wrData1 = 0x62040
    elif(self.landId==1):
      wrData0 = 0x6A140
      wrData1 = 0x62140
    elif(self.landId==2):
      wrData0 = 0x6A240
      wrData1 = 0x62240
    elif(self.landId==3):
      wrData0 = 0x6A340
      wrData1 = 0x62340

    self.write(eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_XCVR_LINK_TEST_CTRL, wrData0)
    self.write(eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_XCVR_LINK_TEST_CTRL, wrData1)

  def disableLoopback(self):
    # Per a TCL file included in the Intel F-Tile 400G example design, the correct command/data to write seems to depend on the laneId (?)
    if(self.landId==0):
      wrData0 = 0x0A040
      wrData1 = 0x62040 
    elif(self.landId==1):
      wrData0 = 0x0A140
      wrData1 = 0x62140 
    elif(self.landId==2):
      wrData0 = 0x0A240
      wrData1 = 0x62240 
    elif(self.landId==3):
      wrData0 = 0x0A340
      wrData1 = 0x62340

    self.write(eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_XCVR_LINK_TEST_CTRL, wrData0)
    self.write(eth_xcvr_mm.ADDR_ETH_XCVR_IP_REGS_XCVR_LINK_TEST_CTRL, wrData1)

class EthernetMacIpAdapter(Core):
  def __init__(self, ethMacAddrOffset, fpgaWrFunction, fpgaRdFunction):
    ethMacAddrBits = math.ceil(math.log(eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_SIZE,2))
    Core.__init__(self, ethMacAddrOffset, ethMacAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.numResets = 5
    self.axiResets = AxiResetController(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_RESETS, self.write, self.read, self.numResets)

  def enableAvalonBusByteEnablePolarityInversion(self):
    self.write(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL, 1)

  def disableAvalonBusByteEnablePolarityInversion(self):
    self.write(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL, 0)

  def getAvalonBusByteEnablePolarityInversion(self):
    return self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL_AVL_BYTE_EN_INV_OFFSET, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL_AVL_BYTE_EN_INV_WIDTH)

  def selectXcvrRegs(self,xcvrId:int):
    self.readModifyWrite(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_XCVR_SELECT, xcvrId, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_XCVR_SELECT_OFFSET, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_XCVR_SELECT_WIDTH)

  def extendXcvrRegsAddr(self,upperAddr:int):
    if(upperAddr>2**eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_AVL_ADDR_EXT_WIDTH-1):
      raise Exception(f"Upper address {upperAddr:#0X} is out of the range supported by {eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_AVL_ADDR_EXT_WIDTH} bits for address extension")
    self.readModifyWrite(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_AVL_ADDR_EXT, upperAddr, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_AVL_ADDR_EXT_OFFSET, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_XCVR_REGS_CTRL_AVL_ADDR_EXT_WIDTH)

  def applyEthernetMacIpReconfigReset(self):
    # Reset 0 = MAC IP reconfig_reset
    self.axiResets.applyReset(0)

  def releaseEthernetMacIpReconfigReset(self):
    # Reset 0 = MAC IP reconfig_reset
    self.axiResets.releaseReset(0)

  def applyEthernetMacIpGlobalReset(self):
    # Reset 1 = MAC IP arst_n
    self.axiResets.applyReset(1)

  def releaseEthernetMacIpGlobalReset(self):
    # Reset 1 = MAC IP arst_n
    self.axiResets.releaseReset(1)

  def applyEthernetMacIpTxReset(self):
    # Reset 2 = MAC IP tx_arst_n
    self.axiResets.applyReset(2)

  def releaseEthernetMacIpTxReset(self):
    # Reset 2 = MAC IP tx_arst_n
    self.axiResets.releaseReset(2)

  def applyEthernetMacIpRxReset(self):
    # Reset 3 = MAC IP rx_arst_n
    self.axiResets.applyReset(3)

  def releaseEthernetMacIpRxReset(self):
    # Reset 3 = MAC IP rx_arst_n
    self.axiResets.releaseReset(3)

  def applyMacTxClkReset(self):
    # Reset 4 = the adapter's own logic in the MAC TX clock domain (o_mac_tx_clk_srst)
    self.axiResets.applyReset(4)

  def releaseMacTxClkReset(self):
    # Reset 4 = the adapter's own logic in the MAC TX clock domain (o_mac_tx_clk_srst)
    # It must be released for the adapter to pass any traffic
    self.axiResets.releaseReset(4)

  # Enables both the TX and RX function to attached Ethernet MAC IP
  # Not currently possible to disable the port since the logic doesn't disable
  # on a packet boundary. Doing so could corrupt the MAC.
  def enableMacPort(self):
    self.write(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_DATA_PATH_CTRL,3)
  
  # Returns a list of ints; one for each reset ACK monitored by this core
  #   resetAckN[0] --> global reset ack_n
  #   resetAckN[1] --> tx reset ack_n
  #   resetAckN[2] --> rx reset ack_n
  def getIpResetAckNStatus(self)->list[int]:
    rdData = self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_RESET_ACKS, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_IP_RESET_ACKS_RST_ACK_N_OFFSET, 3)
    resetAckN = vectorize(rdData,3)
    return resetAckN

  # Returns a list of ints; one for each TX init status monitored by this core
  #   txInitStatus[0] --> sys PLL locked
  #   txInitStatus[1] --> TX PLL locked
  #   txInitStatus[2] --> TX Lanes stable
  def getIpTxInitStatus(self)->list[int]:
    rdData = self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_TX_STATS, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_IP_TX_STATS_SYS_PLL_LOCKED_OFFSET, 3)
    txInitStatus = vectorize(rdData,3)
    return txInitStatus

  # Returns a list of ints; one for each TX init status monitored by this core
  #   rxInitStatus[0] --> RX CDR PLL locked
  #   rxInitStatus[1] --> RX block lock
  #   rxInitStatus[2] --> RX AM lock
  #   rxInitStatus[3] --> RX PCS fully aligned
  #   rxInitStatus[4] --> RX PCS ready
  def getIpRxInitStatus(self)->list[int]:
    rdData = self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_RX_STATS, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_IP_RX_STATS_RX_CDR_PLL_LOCKED_OFFSET, 5)
    rxInitStatus = vectorize(rdData,5)
    return rxInitStatus

  def getIpAdapterStatusInfo(self)->str:
    status = ""
    # Reset States
    resetState = vectorize(self.axiResets.getAllResetStatus(), self.regWidth)
    status += f"--------------------------\n" + \
              f"Eth MAC IP Adapter Resets\n" + \
              f"--------------------------\n" + \
              f"Reconfig Reset:       {resetState[0]}\n" + \
              f"Global IP Reset:      {resetState[1]}\n" + \
              f"TX Reset:             {resetState[2]}\n" + \
              f"RX Reset:             {resetState[3]}\n"
    # Reset AckNs 
    resetAckN = self.getIpResetAckNStatus()
    status += f"--------------------------\n" + \
              f"Resets AckNs\n" + \
              f"--------------------------\n" + \
              f"Global IP Reset:      {resetAckN[0]}\n" + \
              f"TX Reset:             {resetAckN[1]}\n" + \
              f"RX Reset:             {resetAckN[2]}\n"
    # Tx Init Status
    txInitStatus = self.getIpTxInitStatus()
    status += f"--------------------------\n" + \
              f"TX Init Status\n" + \
              f"--------------------------\n" + \
              f"Sys PLL Locked:       {txInitStatus[0]}\n" + \
              f"TX PLL Locked:        {txInitStatus[1]}\n" + \
              f"TX Lanes Stable:      {txInitStatus[2]}\n"
    # Rx Init Status
    rxInitStatus = self.getIpRxInitStatus()
    status += f"--------------------------\n" + \
              f"RX Init Status\n" + \
              f"--------------------------\n" + \
              f"RX CDR PLL Locked:    {rxInitStatus[0]}\n" + \
              f"RX block lock:        {rxInitStatus[1]}\n" + \
              f"RX AM lock:           {rxInitStatus[2]}\n" + \
              f"RX PCS fully aligned: {rxInitStatus[3]}\n" + \
              f"RX PCS ready:         {rxInitStatus[4]}\n"
    # Avalon Bus Status
    avlBusStatus = self.getAvalonBusByteEnablePolarityInversion()
    status += f"--------------------------\n" + \
              f"Avalon Bus Status\n" + \
              f"--------------------------\n" + \
              f"Polarity Inversion:   {avlBusStatus}\n"
    return status


class EthernetMac(Core):
  def __init__(self, ethMacAddrOffset, fpgaWrFunction, fpgaRdFunction, ethMacId):
    ethMacAddrBits = math.ceil(math.log(eth_mac_mm.ETH_MAC_IP_REGS_SIZE,2))
    Core.__init__(self, ethMacAddrOffset, ethMacAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    self.ethMacId = ethMacId

    # Within the MAC IP, certain registers are indirectly addressed.
    # The 10G/25G version of those registers are what reside in the cheby definitions.
    # The translation needs to happen based on the speed of the MAC
    self.ehipBaseAddr10g=0x1000
    self.ehipBaseAddr25g=0x1000
    self.ehipBaseAddr50g=0x2000
    self.ehipBaseAddr40g=0x3000
    self.ehipBaseAddr100g=0x3000
    self.ehipBaseAddr200g=0x4000
    self.ehipBaseAddr400g=0x5000
    self.xcvrBaseAddr25g=0x6000
    self.xcvrBaseAddr50g=0x6200
    self.xcvrBaseAddr100g=0x6600
    self.xcvrBaseAddr200g=0x6E00
    self.xcvrBaseAddr400g=0x7E00
    self.xcvrRegSize=0x200

    # Pre-init some attributes during initialization
    # These might be useful in controlling how the driver handles certain code
    self.initDone = False
    self.eth_rate_gbps = 0
    self.xcvr_type = ""
    self.numLanes = 0
    self.ehipOffsetFrom10gBase=0
    self.xcvrOffsetFrom25gBase=0
    self.__initFromIpConfig() # Notably does not access regs requiring self.ehipOffsetFrom10gBase

  # Need to override the read function to handle the combo of direct/indirect addressing present within the MAC based on the speed
  def read(self, rdAddrOffset:int, rdParseOffset:int=None, rdParseWidth:int=None, rdWidth:int = None)->int:
    if(rdAddrOffset>=0x0 and rdAddrOffset<self.ehipBaseAddr10g):
      # Direct read
      return super().read(rdAddrOffset, rdParseOffset, rdParseWidth, rdWidth)
    elif(rdAddrOffset>=self.ehipBaseAddr10g and rdAddrOffset<self.xcvrBaseAddr25g):
      # Indirect read of EHIP regs
      if(not self.initDone):
        raise Exception("Cannot use indirect reads prior to initialization on the MAC.")
      return super().read(self.ehipOffsetFrom10gBase + rdAddrOffset, rdParseOffset, rdParseWidth, rdWidth)
    else:
      # Indirect read of XCVR regs
      if(not self.initDone):
        raise Exception("Cannot use indirect reads prior to initialization on the MAC.")
      return super().read(self.xcvrOffsetFrom25gBase + rdAddrOffset, rdParseOffset, rdParseWidth, rdWidth)

  # Need to override the write function to handle the combo of direct/indirect addressing present within the MAC based on the speed
  def write(self, wrAddrOffset:int, wrData:int, wrWidth:int = None):
    if(wrAddrOffset>=0x0 and wrAddrOffset<self.ehipBaseAddr10g):
      # Direct write
      super().write(wrAddrOffset, wrData, wrWidth)
    elif(wrAddrOffset>=self.ehipBaseAddr10g and wrAddrOffset<self.xcvrBaseAddr25g):
      # Indirect write to EHIP regs
      if(not self.initDone):
        raise Exception("Cannot use indirect writes prior to initialization on the MAC.")
      super().write(self.ehipOffsetFrom10gBase + wrAddrOffset, wrData, wrWidth)
    else:
      # Indirect write to XCVR regs
      if(not self.initDone):
        raise Exception("Cannot use indirect writes prior to initialization on the MAC.")
      super().write(self.xcvrOffsetFrom25gBase + wrAddrOffset, wrData, wrWidth)

  # Also must override the readModifyWrite function to make sure the correct read/write functions are called (the overridden copies)
  def readModifyWrite(self, addrOffset:int, insertData:int, insertOffset:int, insertWidth:int, rdWrWidth:int = None):
    opWidth = self.regWidth if(rdWrWidth==None) else rdWrWidth
    rdData = self.read(addrOffset, opWidth)
    wrData = regCompile(rdData, insertData, insertOffset, insertWidth, opWidth)
    self.write(addrOffset, wrData, opWidth)

  # This function can only access registers reachable from direct addressing (i.e. those between byte address 0 and self.ehipBaseAddr10g)
  # Any attempt to access a register requiring indirect addressing will generate an assert from self.read(...) and self.write(...)
  def __initFromIpConfig(self):
    rdData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_GUI_OPTIONS)
    # Set eth_rate_gbps
    eth_rate_rd = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_ETH_RATE_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_ETH_RATE_WIDTH, self.regWidth)
    if(eth_rate_rd==0):
      self.eth_rate_gbps = 10
      self.ehipOffsetFrom10gBase = 0 # 10G/25G use the base address
      self.xcvrOffsetFrom25gBase = 0 # 10G/25G use the base address
    elif(eth_rate_rd==1):
      self.eth_rate_gbps = 25
      self.ehipOffsetFrom10gBase = 0 # 10G/25G use the base address
      self.xcvrOffsetFrom25gBase = 0 # 10G/25G use the base address
    elif(eth_rate_rd==2):
      self.eth_rate_gbps = 40
      self.ehipOffsetFrom10gBase = self.ehipBaseAddr40g-self.ehipBaseAddr10g
      self.xcvrOffsetFrom25gBase = self.xcvrBaseAddr100g-self.xcvrBaseAddr25g # 40G uses 100G XCVR space?
    elif(eth_rate_rd==3):
      self.eth_rate_gbps = 50
      self.ehipOffsetFrom10gBase = self.ehipBaseAddr50g-self.ehipBaseAddr10g
      self.xcvrOffsetFrom25gBase = self.xcvrBaseAddr50g-self.xcvrBaseAddr25g
    elif(eth_rate_rd==4):
      self.eth_rate_gbps = 100
      self.ehipOffsetFrom10gBase = self.ehipBaseAddr100g-self.ehipBaseAddr10g
      self.xcvrOffsetFrom25gBase = self.xcvrBaseAddr100g-self.xcvrBaseAddr25g
    elif(eth_rate_rd==5):
      self.eth_rate_gbps = 200
      self.ehipOffsetFrom10gBase = self.ehipBaseAddr200g-self.ehipBaseAddr10g
      self.xcvrOffsetFrom25gBase = self.xcvrBaseAddr200g-self.xcvrBaseAddr25g
    elif(eth_rate_rd==6):
      self.eth_rate_gbps = 400
      self.ehipOffsetFrom10gBase = self.ehipBaseAddr400g-self.ehipBaseAddr10g
      self.xcvrOffsetFrom25gBase = self.xcvrBaseAddr400g-self.xcvrBaseAddr25g
    else:
      raise Exception(f"Got an unexpected rate config from Ethernet MAC {self.ethMacId}; got {eth_rate_rd}")
    # Set xcvr_type
    xcvr_type_rd = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_XCVR_TYPE_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_XCVR_TYPE_WIDTH, self.regWidth)
    if(xcvr_type_rd==0):
      self.xcvr_type = "FGT"
    elif(xcvr_type_rd==1):
      self.xcvr_type = "FHT"
    else:
      raise Exception(f"Got an unexpected xcvr_type config from Ethernet MAC {self.ethMacId}; got {xcvr_type_rd}")
    # Set numLanes
    self.numLanes = regParse(rdData, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_NUM_LANES_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_GUI_OPTIONS_NUM_LANES_WIDTH, self.regWidth)
    self.initDone = True

  def testScratchRegister(self):
    randomWrData = random.randint(0,2**32-1)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_QHIP_SCRATCH, randomWrData)
    scratchReadData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_QHIP_SCRATCH)
    if(scratchReadData!=randomWrData):
      raise Exception(f"Read the incorrect data from the Ethernet MAC {self.ethMacId}'s scratch registers; expected {randomWrData:#0{self.regNibbles+2}X} but got {scratchReadData:#0{self.regNibbles+2}X} instead.")

  def getSoftResetStatus(self)->list[int]:
    rdData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL)
    return vectorize(rdData,self.regWidth)

  def getResetAckNStatus(self)->list[int]:
    rdData = self.read(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_RESET_STATUS)
    return vectorize(rdData,self.regWidth)

  def applyCsrSoftReset(self):
    self.debugMsg(f"Applying CSR soft reset to Eth MAC {self.ethMacId}.")
    wrData = 0
    wrData = regCompile(wrData,1,eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_EIO_SYS_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_EIO_SYS_RST_WIDTH, self.regWidth)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL,wrData)

  def applyTxSoftReset(self):
    self.debugMsg(f"Applying Tx soft reset to Eth MAC {self.ethMacId}.")
    wrData = 0
    wrData = regCompile(wrData,1,eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_TX_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_TX_RST_WIDTH, self.regWidth)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL,wrData)

  def applyRxSoftReset(self):
    self.debugMsg(f"Applying Rx soft reset to Eth MAC {self.ethMacId}.")
    wrData = 0
    wrData = regCompile(wrData,1,eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_RX_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_RX_RST_WIDTH, self.regWidth)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL,wrData)

  def releaseCsrSoftReset(self):
    self.debugMsg(f"Releaseing CSR soft reset to Eth MAC {self.ethMacId}.")
    wrData = 0
    wrData = regCompile(wrData,0,eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_EIO_SYS_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_EIO_SYS_RST_WIDTH, self.regWidth)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL,wrData)

  def releaseTxSoftReset(self):
    self.debugMsg(f"Releaseing Tx soft reset to Eth MAC {self.ethMacId}.")
    wrData = 0
    wrData = regCompile(wrData,0,eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_TX_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_TX_RST_WIDTH, self.regWidth)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL,wrData)

  def releaseRxSoftReset(self):
    self.debugMsg(f"Releaseing Rx soft reset to Eth MAC {self.ethMacId}.")
    wrData = 0
    wrData = regCompile(wrData,0,eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_RX_RST_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_SOFT_RESET_CTRL_RX_RST_WIDTH, self.regWidth)
    self.write(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_SOFT_RESET_CTRL,wrData)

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

  def enableMacLoopback(self):
    # Per the Eth MAC IP reg map, resets (i_rst_n is what it calls for) should be applied before the loopback config is changed
    # Hopefully soft resets are sufficient so this class doesn't need to cooperate with the Eth MAC IP Adapter
    # mac_lb_mode 0 --> Normal operations
    # mac_lb_mode 1 --> MAC TX to MAC RX
    self.applyRxSoftReset()
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_RXMAC_EHIP_CFG, 1, eth_mac_mm.ETH_MAC_IP_REGS_RXMAC_EHIP_CFG_MAC_LB_MODE_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_RXMAC_EHIP_CFG_MAC_LB_MODE_WIDTH, self.regWidth)
    self.releaseRxSoftReset()

  def disableMacLoopback(self):
    # Per the Eth MAC IP reg map, resets (i_rst_n is what it calls for) should be applied before the loopback config is changed
    # Hopefully soft resets are sufficient so this class doesn't need to cooperate with the Eth MAC IP Adapter
    # mac_lb_mode 0 --> Normal operations
    # mac_lb_mode 1 --> MAC TX to MAC RX
    self.applyRxSoftReset()
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_RXMAC_EHIP_CFG, 0, eth_mac_mm.ETH_MAC_IP_REGS_RXMAC_EHIP_CFG_MAC_LB_MODE_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_RXMAC_EHIP_CFG_MAC_LB_MODE_WIDTH, self.regWidth)
    self.releaseRxSoftReset()

  def enableAllXcvrLoopbacks(self):
    # Per the Eth MAC IP reg map, resets (i_rst_n is what it calls for) should be applied before the loopback config is changed
    # Hopefully soft resets are sufficient so this class doesn't need to cooperate with the Eth MAC IP Adapter
    self.applyRxSoftReset()
    for xcvr in range(self.numLanes):
      self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_XCVR_LBPK+xcvr*self.xcvrRegSize, 1, eth_mac_mm.ETH_MAC_IP_REGS_XCVR_LBPK_LPBK_EN_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_XCVR_LBPK_LPBK_EN_WIDTH, self.regWidth)
    self.releaseRxSoftReset()

  def disableAllXcvrLoopbacks(self):
    # Per the Eth MAC IP reg map, resets (i_rst_n is what it calls for) should be applied before the loopback config is changed
    # Hopefully soft resets are sufficient so this class doesn't need to cooperate with the Eth MAC IP Adapter
    self.applyRxSoftReset()
    for xcvr in range(self.numLanes):
      self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_XCVR_LBPK+xcvr*self.xcvrRegSize, 0, eth_mac_mm.ETH_MAC_IP_REGS_XCVR_LBPK_LPBK_EN_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_XCVR_LBPK_LPBK_EN_WIDTH, self.regWidth)
    self.releaseRxSoftReset()

  def getStatusInfo(self)->str:
    config = ""
    # Config at build-time
    config += f"--------------------------\n" + \
              f"Eth MAC {self.ethMacId} IP Settings\n" + \
              f"--------------------------\n" + \
              f"Ethernet MAC Rate:  {self.eth_rate_gbps}G\n" + \
              f"XCVR Type           {self.xcvr_type}\n" + \
              f"Number of Lanes:    {self.numLanes}\n"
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

  # Help function to read 64-bit counters prevalent in the Ethernet MAC IP.
  # Assumes that addrHi and addrLo are registers with 32-bit width representing
  # that most/least significant bits of a counter resepctively.
  def _read64bitCounter(self, addrHi:int, addrLo:int)->int:
    cntLo = self.read(addrLo)
    cntHi = self.read(addrHi)
    return ((cntHi<<32) + cntLo)

  def freezeTxStats(self):
    self.debugMsg(f"Freezing the TX stats for Eth MAC {self.ethMacId} which internally clears them.")
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CONFIG_CTRL, 1, eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_TX_SHADOW_REQ_OFFSET,  eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_TX_SHADOW_REQ_WIDTH) 

  def unfreezeTxStats(self):
    self.debugMsg(f"Unfreezing the TX stats for Eth MAC {self.ethMacId}")
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CONFIG_CTRL, 0, eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_TX_SHADOW_REQ_OFFSET,  eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_TX_SHADOW_REQ_WIDTH) 

  def clearTxStats(self):
    self.debugMsg(f"Resetting TX stats for Eth MAC {self.ethMacId}")
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_CONFIG, 1, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_TX_CONFIG_RST_TX_STATS_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_TX_CONFIG_RST_TX_STATS_WIDTH)
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_CONFIG, 0, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_TX_CONFIG_RST_TX_STATS_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_TX_CONFIG_RST_TX_STATS_WIDTH)

  def freezeRxStats(self):
    self.debugMsg(f"Freezing the RX stats for Eth MAC {self.ethMacId} which internally clears them.")
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CONFIG_CTRL, 1, eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_RX_SHADOW_REQ_OFFSET,  eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_RX_SHADOW_REQ_WIDTH) 

  def unfreezeRxStats(self):
    self.debugMsg(f"Unfreezing the RX stats for Eth MAC {self.ethMacId}")
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CONFIG_CTRL, 0, eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_RX_SHADOW_REQ_OFFSET,  eth_mac_mm.ETH_MAC_IP_REGS_CONFIG_CTRL_RX_SHADOW_REQ_WIDTH) 

  def clearRxStats(self):
    self.debugMsg(f"Resetting RX stats for Eth MAC {self.ethMacId}")
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_CONFIG, 1, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_RX_CONFIG_RST_RX_STATS_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_RX_CONFIG_RST_RX_STATS_WIDTH)
    self.readModifyWrite(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_CONFIG, 0, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_RX_CONFIG_RST_RX_STATS_OFFSET, eth_mac_mm.ETH_MAC_IP_REGS_CNTR_RX_CONFIG_RST_RX_STATS_WIDTH)

  def clearAllStats(self):
    self.clearTxStats()
    self.clearRxStats()

  def getTxFragmentsCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_FRAGMENTS_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_FRAGMENTS_LO)

  def getTxJabbersCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_JABBERS_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_JABBERS_LO)

  def getTxFcsErrsCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_FCS_ERRS_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_FCS_ERRS_LO)

  def getTxCount64Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_64B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_64B_LO)

  def getTxCount65BytesTo127Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_65B_TO_127B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_65B_TO_127B_LO)

  def getTxCount128BytesTo255Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_128B_TO_255B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_128B_TO_255B_LO)

  def getTxCount256BytesTo511Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_256B_TO_511B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_256B_TO_511B_LO)

  def getTxCount512BytesTo1023Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_512B_TO_1023B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_512B_TO_1023B_LO)

  def getTxCount1024BytesTo1518Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_1024B_TO_1518B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_1024B_TO_1518B_LO)

  def getTxCount1519BytesToMtuBytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_1519B_TO_MAXB_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_1519B_TO_MAXB_LO)

  def getTxDroppedCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_DROPPED_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_TX_DROPPED_LO)

  def getTxStatsInfo(self)->str:
    self.freezeTxStats()
    txStatsStr =  f"---------------------------------\n"
    txStatsStr += f"Eth MAC {self.ethMacId} TX Stats\n"
    txStatsStr += f"---------------------------------\n"
    txStatsStr += f"TX Fragments (Less than 64 Bytes):   {self.getTxFragmentsCount()}\n"
    txStatsStr += f"TX Pkts (64 Byes):                   {self.getTxCount64Bytes()}\n"
    txStatsStr += f"TX PKts (65 Bytes to 127 Bytes):     {self.getTxCount65BytesTo127Bytes()}\n"
    txStatsStr += f"TX PKts (128 Bytes to 255 Bytes):    {self.getTxCount128BytesTo255Bytes()}\n"
    txStatsStr += f"TX PKts (256 Bytes to 511 Bytes):    {self.getTxCount256BytesTo511Bytes()}\n"
    txStatsStr += f"TX PKts (512 Bytes to 1023 Bytes):   {self.getTxCount512BytesTo1023Bytes()}\n"
    txStatsStr += f"TX PKts (1024 Bytes to 1518 Bytes):  {self.getTxCount1024BytesTo1518Bytes()}\n"
    txStatsStr += f"TX PKts (1519 Bytes to MTU):         {self.getTxCount1519BytesToMtuBytes()}\n"
    txStatsStr += f"TX Jabbers (Greater than MTU):       {self.getTxJabbersCount()}\n"
    txStatsStr += f"TX Dropped:                          {self.getTxDroppedCount()}\n"
    self.unfreezeTxStats()
    return txStatsStr

  def getRxFragmentsCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_FRAGMENTS_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_FRAGMENTS_LO)

  def getRxJabbersCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_JABBERS_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_JABBERS_LO)

  def getRxFcsErrsCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_FCS_ERRS_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_FCS_ERRS_LO)

  def getRxCount64Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_64B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_64B_LO)

  def getRxCount65BytesTo127Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_65B_TO_127B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_65B_TO_127B_LO)

  def getRxCount128BytesTo255Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_128B_TO_255B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_128B_TO_255B_LO)

  def getRxCount256BytesTo511Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_256B_TO_511B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_256B_TO_511B_LO)

  def getRxCount512BytesTo1023Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_512B_TO_1023B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_512B_TO_1023B_LO)

  def getRxCount1024BytesTo1518Bytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_1024B_TO_1518B_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_1024B_TO_1518B_LO)

  def getRxCount1519BytesToMtuBytes(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_1519B_TO_MAXB_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_1519B_TO_MAXB_LO)

  def getRxFcsErrCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_FCS_ERRS_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_FCS_ERRS_LO)

  def getRxDroppedCount(self)->int:
    return self._read64bitCounter(eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_DROPPED_HI, eth_mac_mm.ADDR_ETH_MAC_IP_REGS_CNTR_RX_DROPPED_LO)

  def getRxStatsInfo(self)->str:
    self.freezeRxStats()
    rxStatsStr =  f"---------------------------------\n"
    rxStatsStr += f"Eth MAC {self.ethMacId} RX Stats\n"
    rxStatsStr += f"---------------------------------\n"
    rxStatsStr += f"RX Fragments (Less than 64 Bytes):   {self.getRxFragmentsCount()}\n"
    rxStatsStr += f"RX Pkts (64 Byes):                   {self.getRxCount64Bytes()}\n"
    rxStatsStr += f"RX PKts (65 Bytes to 127 Bytes):     {self.getRxCount65BytesTo127Bytes()}\n"
    rxStatsStr += f"RX PKts (128 Bytes to 255 Bytes):    {self.getRxCount128BytesTo255Bytes()}\n"
    rxStatsStr += f"RX PKts (256 Bytes to 511 Bytes):    {self.getRxCount256BytesTo511Bytes()}\n"
    rxStatsStr += f"RX PKts (512 Bytes to 1023 Bytes):   {self.getRxCount512BytesTo1023Bytes()}\n"
    rxStatsStr += f"RX PKts (1024 Bytes to 1518 Bytes):  {self.getRxCount1024BytesTo1518Bytes()}\n"
    rxStatsStr += f"RX PKts (1519 Bytes to MTU):         {self.getRxCount1519BytesToMtuBytes()}\n"
    rxStatsStr += f"RX Jabbers (Greater than MTU):       {self.getRxJabbersCount()}\n"
    rxStatsStr += f"RX FCS Errors:                       {self.getRxFcsErrCount()}\n"
    rxStatsStr += f"RX Dropped:                          {self.getRxDroppedCount()}\n"
    self.unfreezeRxStats()
    return rxStatsStr

# Mostly a container class
# Stages inits to make sure everything is ready in the right order
class EthernetManager(Core):
  def __init__(self, ethAddrOffset, fpgaWrFunction, fpgaRdFunction):
    ethAddrBits = math.ceil(math.log(DBE_PROTO_TOP_ETH_IP_IF_SIZE,2))
    Core.__init__(self,ethAddrOffset, ethAddrBits, fpgaWrFunction, fpgaRdFunction)
    # Cheby doesn't produce a unique offset for blocks in the MAC IP submap -- calculate the offset based on block size
    self.num_external_eth_macs = 2
    ethMacOffset = [None] * self.num_external_eth_macs
    ethMacOffset[0] = ethAddrOffset
    ethMacOffset[1] = ethMacOffset[0] + 2**(math.ceil(math.log(eth_mac_mm.ETH_MAC_IP_REGS_SIZE,2)))

    ethXcvrIfOffset = ethMacOffset[1] + 2**(math.ceil(math.log(eth_mac_mm.ETH_MAC_IP_REGS_SIZE,2)))

    ethMacIpAdapterOffset = [None] * self.num_external_eth_macs
    ethMacIpAdapterOffset[0] = ethXcvrIfOffset + 2**(math.ceil(math.log(eth_xcvr_mm.ETH_XCVR_IP_REGS_SIZE,2)))
    ethMacIpAdapterOffset[1] = ethMacIpAdapterOffset[0] + 2**(math.ceil(math.log(eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_SIZE,2)))
    
    # Need to instantiate the IP Adapters first to take the Ethernet MACs out of reset FIRST
    # Otherwise, when the MAC code is initialized via the constructor, the reads to the config reg will fail and reboot the board
    self.ethMacIpAdapter = [None] * self.num_external_eth_macs
    self.ethMac = [None] * self.num_external_eth_macs
    self.numAttachedXcvrs = [None] * self.num_external_eth_macs
    self.ethXcvrs = [None] * self.num_external_eth_macs
    for macId in range(self.num_external_eth_macs):
      self.ethMacIpAdapter[macId] = EthernetMacIpAdapter(ethMacIpAdapterOffset[macId], fpgaWrFunction, fpgaRdFunction)
      self.ethMacIpAdapter[macId].axiResets.releaseAllResets()
      self.ethMacIpAdapter[macId].enableMacPort()
      # Now it is safe to instantiate the Ethernet MACs
      self.ethMac[macId] = EthernetMac(ethMacOffset[macId], fpgaWrFunction, fpgaRdFunction, macId)
      self.numAttachedXcvrs[macId] = self.ethMac[macId].numLanes
      self.ethXcvrs[macId] = [None] * self.numAttachedXcvrs[macId]
      # Now that we know how many lanes are used by the MAC, we can instantiate xcvrs
      for xcvrId in range(self.numAttachedXcvrs[macId]):
        self.ethXcvrs[macId][xcvrId] = EthernetXcvr(ethXcvrIfOffset, fpgaWrFunction, fpgaRdFunction, xcvrId, self.ethMacIpAdapter[macId].selectXcvrRegs, self.ethMacIpAdapter[macId].extendXcvrRegsAddr)