################################################################################
# NRAO ngVLA
################################################################################
# Ethernet MAC IP Adapter
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.cores.axi_resets import AxiResetController
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile, vectorize
import dbe_ip_utils.dbe_mmap.eth_mac_ip_adapter_consts as eth_mac_ip_adapter_mm
import math, random

class EthernetMacIpAdapter(Core):
  def __init__(self, ethMacAddrOffset, fpgaWrFunction, fpgaRdFunction):
    ethMacAddrBits = math.ceil(math.log(eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_SIZE,2))
    Core.__init__(self, ethMacAddrOffset, ethMacAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.numResets = 4
    self.axiResets = AxiResetController(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_RESETS, self.write, self.read, self.numResets)

  def enableAvalonBusByteEnablePolarityInversion(self):
    self.write(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL, 1)

  def disableAvalonBusByteEnablePolarityInversion(self):
    self.write(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL, 0)

  def getAvalonBusByteEnablePolarityInversion(self):
    return self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL_AVL_BYTE_EN_INV_OFFSET, eth_mac_ip_adapter_mm.ETH_MAC_IP_ADAPTER_AVL_BUS_CTRL_AVL_BYTE_EN_INV_WIDTH)

  # Returns a list of ints; one for each reset ACK monitored by this core
  #   resetAckN[0] --> global reset ack_n
  #   resetAckN[1] --> tx reset ack_n
  #   resetAckN[2] --> rx reset ack_n
  def getIpResetAckNStatus(self)->list[int]:
    rdData = self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_RESET_ACKS)
    resetAckN = vectorize(rdData,3)
    return resetAckN

  # Returns a list of ints; one for each TX init status monitored by this core
  #   txInitStatus[0] --> sys PLL locked
  #   txInitStatus[1] --> TX PLL locked
  #   txInitStatus[2] --> TX Lanes stable
  def getIpTxInitStatus(self)->list[int]:
    rdData = self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_TX_STATS)
    txInitStatus = vectorize(rdData,3)
    return txInitStatus

  # Returns a list of ints; one for each TX init status monitored by this core
  #   rxInitStatus[0] --> RX CDR PLL locked
  #   rxInitStatus[1] --> RX block lock
  #   rxInitStatus[2] --> RX AM lock
  #   rxInitStatus[3] --> RX PCS fully aligned
  #   rxInitStatus[4] --> RX PCS ready
  def getIpRxInitStatus(self)->list[int]:
    rdData = self.read(eth_mac_ip_adapter_mm.ADDR_ETH_MAC_IP_ADAPTER_IP_RX_STATS)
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
