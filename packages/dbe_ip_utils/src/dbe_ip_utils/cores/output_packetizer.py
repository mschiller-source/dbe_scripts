##################################################################################
# Various classes and functions for managing the DBE Output Packetizer
##################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
##################################################################################
from dbe_ip_utils.cores.core import Core, NullCore, UnimplementedMeta
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile, vectorize
import dbe_ip_utils.dbe_mmap.dbe_output_packetizer_consts as gen_mm
import math, time

# Container class for the IEEE 802.1Q VLAN structure
class VlanConfig:
  def __init__(self):
    self.tpid = 0
    self.pbit = 0
    self.dei  = 0
    self.vid  = 0

  def asInt(self):
    # It doesn't matter if we use egress port 0/1 here because they are formatted exactly the same way via cheby repeats
    vlanInt = 0
    vlanInt += (self.tpid<<16) # vlan[31:16]
    vlanInt += (self.pbit<<13) # vlan[15:13]
    vlanInt += (self.dei<<12)  # vlan[12]
    vlanInt += (self.vid<<0)   # vlan[11:0]
    return vlanInt

  def __str__(self):
    return f"{self.asInt():#010X}"

  def __int__(self):
    return self.asInt()

# Container class for IPv4 Address
class Ipv4AddrConfig:
  def __init__(self,ipAddrStr:str):
    self.ipAddrStr = ipAddrStr

  def asOctets(self)->list[int]:
    return [int(octetStr) for octetStr in self.ipAddrStr.split(".")]

  def asInt(self):
    ipAddrOctets = self.asOctets()
    ipAddrInt = 0
    ipAddrInt += (ipAddrOctets[0]<<24) # ipv4Addr[31:24]
    ipAddrInt += (ipAddrOctets[1]<<16) # ipv4Addr[23:16]
    ipAddrInt += (ipAddrOctets[2]<<8)  # ipv4Addr[15:8]
    ipAddrInt += (ipAddrOctets[3]<<0)  # ipv4Addr[7:0]
    return ipAddrInt

  def __str__(self):
    return self.ipAddrStr

  def __int__(self):
    return self.asInt()

# Container class for the DBE Output Packetizer Egress Port Config
class OutputPacketizerEgressPortConfig:
  def __init__(self):
    self.portId   = 0
    self.macDa    = 0
    self.macSa    = 0
    self.numVlans = 0
    self.vlan1    = VlanConfig()
    self.vlan2    = VlanConfig()
    self.etype    = 0
    self.dscp     = 0
    self.ipv4Sa   = Ipv4AddrConfig("0.0.0.0")
    self.udpDp    = 0
    self.udpSp    = 0
    self.txRate   = 0

  def __str__(self):
    egrPortConfigStr = "OutputPacketizerEgressPortConfig instance\n"
    egrPortConfigStr += f"self.portId    = {self.portId}\n"
    egrPortConfigStr += f"self.macDa     = {self.macDa:#014X}\n"
    egrPortConfigStr += f"self.macSa     = {self.macSa:#014X}\n"
    egrPortConfigStr += f"self.numVlans  = {self.numVlans}\n"
    egrPortConfigStr += f"self.vlan1     = {self.vlan1}\n"
    egrPortConfigStr += f"self.vlan2     = {self.vlan2}\n"
    egrPortConfigStr += f"self.etype     = {self.etype:#06X}\n"
    egrPortConfigStr += f"self.dscp      = {self.dscp}\n"
    egrPortConfigStr += f"self.ipv4Sa    = {self.ipv4Sa}\n"
    egrPortConfigStr += f"self.udpDp     = {self.udpDp}\n"
    egrPortConfigStr += f"self.udpSp     = {self.udpSp}\n"
    egrPortConfigStr += f"self.txRate    = {self.txRate}\n"
    return egrPortConfigStr

# Container class for the DBE Output Packetizer Stream Config
class OutputPacketizerStreamConfig:
  def __init__(self):
    self.streamValid = False
    self.streamId    = 0
    self.ipv4Da      = Ipv4AddrConfig("0.0.0.0")
    self.udpDp       = 0
    self.udpSp       = 0
    self.pktSize     = 0
    self.txRate      = 0
    self.egrPortId   = 0
    self.broadcast   = 0
    self.snoop       = 0

  def isStreamValid(self)->bool:
    return self.streamValid

  def __str__(self):
    streamConfigStr = "OutputPacketizerStreamConfig instance\n"
    streamConfigStr += f"self.streamValid = {self.streamValid}\n"
    streamConfigStr += f"self.streamId    = {self.streamId}\n"
    streamConfigStr += f"self.ipv4Da      = {self.ipv4Da}\n"
    streamConfigStr += f"self.udpDp       = {self.udpDp}\n"
    streamConfigStr += f"self.udpSp       = {self.udpSp}\n"
    streamConfigStr += f"self.pktSize     = {self.pktSize}\n"
    streamConfigStr += f"self.txRate      = {self.txRate}\n"
    streamConfigStr += f"self.egrPortId   = {self.egrPortId}\n"
    streamConfigStr += f"self.broadcast   = {self.broadcast}\n"
    streamConfigStr += f"self.snoop       = {self.snoop}\n"
    return streamConfigStr

# Container class for DBE Output Packetizer Internal Client parameters
class OutputPacketizerInternalClientConfig:
  def __init__(self, clientId:int):
    self.clientId = clientId
    self.genMode = 0
    self.genNumStreams = 0
    self.genStartStreamId = 0
    self.genLimit = 0
    self.queueUpdateCycles = 0
    self.queueUpdateBytes = 0

  def __str__(self):
    print("Trying to make Internal Client Gen Config string")
    clientConfigStr = f"Internal Client {self.clientId} Generation Config\n"
    clientConfigStr += f"self.genMode           = {self.genMode}\n"
    clientConfigStr += f"self.genNumStreams     = {self.genNumStreams}\n"
    clientConfigStr += f"self.genStartStreamId  = {self.genStartStreamId}\n"
    clientConfigStr += f"self.genLimit          = {self.genLimit}\n"
    clientConfigStr += f"self.queueUpdateCycles = {self.queueUpdateCycles}\n"
    clientConfigStr += f"self.queueuPdateBytes  = {self.queueUpdateBytes}\n"
    return clientConfigStr

# Container class for DBE Output Packetizer Scheduler parameters
class OutputPacketizerSchedConfig:
  def __init__(self):
    self.schedGenMode = 0
    self.schedGenLimit = 0

  def __str__(self):
    print("Trying to make Gen Config string")
    schedConfigStr += f"Sched Generation Config\n"
    schedConfigStr += f"self.schedGenMode = {self.schedGenMode}\n"
    schedConfigStr += f"self.schedGenLimit = {self.schedGenLimit}\n"
    return schedConfigStr

# Container class for all DBE Output Packetizer Config
class OutputPacketizerConfig:
  def __init__(self):
    self.internalClientConfigs = []
    self.schedConfig = None
    self.egressPortConfigs = []
    self.streamConfigs = []
    
  def addInternalClientConfig(self, internalClientConfig:OutputPacketizerInternalClientConfig):
    self.internalClientConfigs.append(internalClientConfig)

  def addSchedConfig(self, genConfig:OutputPacketizerSchedConfig):
    self.schedConfig = genConfig

  def addEgressPortConfig(self, egressPortConfig:OutputPacketizerEgressPortConfig):
    self.egressPortConfigs.append(egressPortConfig)

  def addStreamConfig(self, streamConfig:OutputPacketizerStreamConfig):
    self.streamConfigs.append(streamConfig)

  def __str__(self):
    configStr = "OutputPacketizerConfig instance\n"
    for clientId in range(len(self.internalClientConfigs)):
      configStr += f"self.internalClientConfigs[{clientId}] = \n"
      clientConfig = self.internalClientConfigs[clientId]
      configStr += str(clientConfig)

    for egrPortId in range(len(self.egressPortConfigs)):
      configStr += f"self.egressPortConfigs[{egrPortId}]= \n"
      egrPortConfig = self.egressPortConfigs[egrPortId]
      configStr += str(egrPortConfig)

    for streamId in range(len(self.streamConfigs)):
      configStr += f"self.streamConfigs[{streamId}] = \n"
      streamConfig = self.streamConfigs[streamId]
      configStr += str(streamConfig)

    configStr += str(self.schedConfig)

    return configStr

class OutputPacketizer(Core):
  def __init__(self, outputPacketizerAddrOffset, fpgaWrFunction, fpgaRdFunction, generatorId:int):
    outputPacketizerAddrBits = math.ceil(math.log(gen_mm.DBE_OUTPUT_PACKETIZER_SIZE,2))
    Core.__init__(self, outputPacketizerAddrOffset, outputPacketizerAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    self.numEgressPorts = 2
    self.numStreams = 64
    self.generatorId = generatorId
    self.egressPortConfigAddrOffset = gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_1_MAC_DA_LO - gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_MAC_DA_LO
    self.streamConfigAddrOffset = gen_mm.ADDR_STREAM_CONFIG_STREAMS_1 - gen_mm.ADDR_STREAM_CONFIG_STREAMS_0

  ########################################
  # Internal Help Functions
  ########################################
  def _getEgressPortConfigAddrOffset(self, egressPortId:int)->int:
    return (self.egressPortConfigAddrOffset * egressPortId)

  ########################################
  # Enable/Disable/Running Functions
  ########################################
  def isInternalClient0Running(self)->bool:
    return self.read(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_INTERNAL_CLIENT_0_RUNNING_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_INTERNAL_CLIENT_0_RUNNING_WIDTH)

  def internalClient0Enable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 1, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_0_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_0_ENABLE_WIDTH, self.regWidth)

  def internalClient0Disable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 0, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_0_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_0_ENABLE_WIDTH, self.regWidth)

  def isInternalClient1Running(self)->bool:
    return self.read(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_INTERNAL_CLIENT_1_RUNNING_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_INTERNAL_CLIENT_1_RUNNING_WIDTH)

  def internalClient1Enable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 1, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_1_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_1_ENABLE_WIDTH, self.regWidth)

  def internalClient1Disable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 0, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_1_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_INTERNAL_CLIENT_1_ENABLE_WIDTH, self.regWidth)

  def isSchedRunning(self)->bool:
    return self.read(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_SCHED_RUNNING_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_SCHED_RUNNING_WIDTH)

  def schedEnable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 1, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_SCHED_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_SCHED_ENABLE_WIDTH, self.regWidth)

  def schedDisable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 0, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_SCHED_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_SCHED_ENABLE_WIDTH, self.regWidth)

  def isGenRunning(self)->bool:
    return self.read(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_GEN_RUNNING_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_STATUS_GEN_RUNNING_WIDTH)

  def genEnable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 1, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_GEN_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_GEN_ENABLE_WIDTH, self.regWidth)

  def genDisable(self):
    self.readModifyWrite(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL, 0, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_GEN_ENABLE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_PACKETIZER_CTRL_GEN_ENABLE_WIDTH, self.regWidth)

  ########################################
  # Generation Config
  ########################################
  def configClients(self, clientGenConfigs:list[OutputPacketizerInternalClientConfig]):
    for clientId in range(len(clientGenConfigs)):
      configWrData = 0
      configWrData = regCompile(configWrData, clientGenConfigs[clientId].genNumStreams, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG0_GEN_NUM_STREAMS_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG0_GEN_NUM_STREAMS_WIDTH, self.regWidth)
      configWrData = regCompile(configWrData, clientGenConfigs[clientId].genStartStreamId, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG0_STARTING_STREAM_ID_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG0_STARTING_STREAM_ID_WIDTH, self.regWidth)
      configWrData = regCompile(configWrData, clientGenConfigs[clientId].genMode, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG0_GEN_MODE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG0_STARTING_STREAM_ID_WIDTH, self.regWidth)
      self.write(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG0 + clientId*gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_SIZE, configWrData)

      configWrData = 0
      configWrData = regCompile(configWrData, clientGenConfigs[clientId].queueUpdateCycles, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG1_QUEUE_UPDATE_CYCLES_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG1_QUEUE_UPDATE_CYCLES_WIDTH, self.regWidth)
      configWrData = regCompile(configWrData, clientGenConfigs[clientId].queueUpdateBytes, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG1_QUEUE_UPDATE_BYTES_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG1_QUEUE_UPDATE_BYTES_WIDTH, self.regWidth)
      self.write(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG1 + clientId*gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_SIZE, configWrData)

      self.write(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_INTERNAL_CLIENT_CONFIG2 + clientId*gen_mm.DBE_OUTPUT_PACKETIZER_INTERNAL_CLIENTS_0_SIZE, clientGenConfigs[clientId].genLimit)

  def configSched(self,schedGenMode:int, schedGenLimit:int):
    configWrData = 0
    configWrData = regCompile(configWrData, schedGenMode, gen_mm.DBE_OUTPUT_PACKETIZER_SCHED_CONFIG0_GEN_MODE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_SCHED_CONFIG0_GEN_MODE_WIDTH, self.regWidth)
    self.write(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_SCHED_CONFIG0, configWrData)
    self.write(gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_SCHED_CONFIG1, schedGenLimit)

  ########################################
  # Egress Port Config
  ########################################
  def configEgressPortMacDa(self, egressPortId:int, macDa:int):
    macDaLo = regParse(macDa, 0, 32, 48)
    macDaHi = regParse(macDa, 32, 16, 48)
    self.debugMsg(f"Egress Port Config Addr Offset: {self._getEgressPortConfigAddrOffset(egressPortId)}")
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_MAC_DA_LO, macDaLo)
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_MAC_DA_HI, macDaHi)

  def configEgressPortMacSa(self, egressPortId:int, macSa:int):
    macSaLo = regParse(macSa, 0, 32, 48)
    macSaHi = regParse(macSa, 32, 16, 48)
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_MAC_SA_LO, macSaLo)
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_MAC_SA_HI, macSaHi)

  def configEgressPortVlans(self, egressPortId:int, vlanTagCnt:int, vlan1:VlanConfig, vlan2:VlanConfig):
    # It doesn't matter if we use egress port 0/1 here because they are formatted exactly the same way via cheby repeats
    vlan1Reg = 0
    vlan1Reg = regCompile(vlan1Reg, vlan1.tpid, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_TAG_TYPE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_TAG_TYPE_WIDTH, self.regWidth)
    vlan1Reg = regCompile(vlan1Reg, vlan1.pbit, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_PBITS_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_PBITS_WIDTH, self.regWidth)
    vlan1Reg = regCompile(vlan1Reg, vlan1.dei, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_DEI_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_DEI_WIDTH, self.regWidth)
    vlan1Reg = regCompile(vlan1Reg, vlan1.vid, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_VID_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG_VLAN1_VID_WIDTH, self.regWidth)

    # It doesn't matter if we use egress port 0/1 here because they are formatted exactly the same way via cheby repeats
    vlan2Reg = 0
    vlan2Reg = regCompile(vlan2Reg, vlan2.tpid, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_TAG_TYPE_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_TAG_TYPE_WIDTH, self.regWidth)
    vlan2Reg = regCompile(vlan2Reg, vlan2.pbit, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_PBITS_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_PBITS_WIDTH, self.regWidth)
    vlan2Reg = regCompile(vlan2Reg, vlan2.dei, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_DEI_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_DEI_WIDTH, self.regWidth)
    vlan2Reg = regCompile(vlan2Reg, vlan2.vid, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_VID_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG_VLAN2_VID_WIDTH, self.regWidth)

    # Now use the correct egress port 0/1
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN_TAG_STACK, vlanTagCnt)
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN1_TAG, vlan1Reg)
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_VLAN2_TAG, vlan2Reg)

  def configEgressPortEthertype(self, egressPortId:int, ethertype:int):
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_ETHERTYPE, ethertype)

  def configEgressPortIpv4Dscp(self, egressPortId:int, dscp:int):
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_IPV4_DSCP, dscp)

  def configEgressPortIpSa(self, egressPortId:int, ipSa:Ipv4AddrConfig):
    # When using asOctets, the most significant octet is element 0 and the least significant is element 3
    ipv4SaInt = int(ipSa)
    # Generator address ...IP_SA_0 is in reference to the least significant octet so start with ipSaOctets[3]
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_IP_SA_0, ipv4SaInt)
    # Addrs IP_SA_1 - IP_SA_3 only need for IPv6
    #self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_IP_SA_1, ipSaOctets[2])
    #self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_IP_SA_2, ipSaOctets[1])
    #self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_IP_SA_3, ipSaOctets[0])

  def configEgressPortUdpPorts(self, egressPortId:int, udpDp:int, udpSp:int):
    udpPortsReg = 0
    udpPortsReg = regCompile(udpPortsReg, udpDp, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_UDP_PORTS_UDP_DST_PORT_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_UDP_PORTS_UDP_DST_PORT_WIDTH, self.regWidth)
    udpPortsReg = regCompile(udpPortsReg, udpSp, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_UDP_PORTS_UDP_SRC_PORT_OFFSET, gen_mm.DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_UDP_PORTS_UDP_SRC_PORT_WIDTH, self.regWidth)
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_UDP_PORTS, udpPortsReg)

  def configEgressPortTxRate(self, egressPortId:int, txRate:int):
    self.write(self._getEgressPortConfigAddrOffset(egressPortId) + gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_EGRESS_PORTS_0_PORT_MAX_L2_RATE, txRate)

  def configEgressPort(self, egressPortConfig:OutputPacketizerEgressPortConfig):
    self.configEgressPortMacDa(egressPortConfig.portId, egressPortConfig.macDa)
    self.configEgressPortMacSa(egressPortConfig.portId, egressPortConfig.macSa)
    self.configEgressPortVlans(egressPortConfig.portId, egressPortConfig.numVlans, egressPortConfig.vlan1, egressPortConfig.vlan2)
    self.configEgressPortEthertype(egressPortConfig.portId, egressPortConfig.etype)
    self.configEgressPortIpv4Dscp(egressPortConfig.portId, egressPortConfig.dscp)
    self.configEgressPortIpSa(egressPortConfig.portId, egressPortConfig.ipv4Sa) # Only supporting IPv4 right now
    self.configEgressPortUdpPorts(egressPortConfig.portId, egressPortConfig.udpDp, egressPortConfig.udpSp)
    self.configEgressPortTxRate(egressPortConfig.portId, egressPortConfig.txRate)

  ########################################
  # Stream Config
  ########################################
  def getStreamConfigAddrOffset(self, streamId:int)->int:
    return gen_mm.ADDR_DBE_OUTPUT_PACKETIZER_STREAM_CONFIG + (self.streamConfigAddrOffset * streamId)

  def configStreamIpDa(self, streamId:int, ipDa:Ipv4AddrConfig):
    # When using asOctets, the most significant octet is element 0 and the least significant is element 3
    ipv4DaInt = int(ipDa)
    # Generator address ...IP_DA_0 is in reference to the least significant octet so start with ipDaOctets[3]
    self.write(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_0_IP_DA_0, ipv4DaInt)
    # Addrs IP_DA_1 - IP_DA_3 only need for IPv6
    #self.write(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_1_IP_DA_1, ipDaOctets[1])
    #self.write(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_2_IP_DA_2, ipDaOctets[2])
    #self.write(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_3_IP_DA_3, ipDaOctets[3])

  def configStreamPacketSize(self, streamId:int, pktSizeBytes:int):
    pktSize = 0
    pktSize = regCompile(pktSize, pktSizeBytes, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_4_PKT_SIZE_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_4_PKT_SIZE_WIDTH, self.regWidth)
    self.write(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_4_PKT_SIZE, pktSize)

  def configStreamTxRate(self, streamId:int, txRate:int):
    self.write(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_5_TX_RATE, txRate)

  def configStreamEgress(self, streamId:int, egressPort:int, broadcast:bool, snoop:bool):
    egressConfig = 0
    egressConfig = regCompile(egressConfig, egressPort, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_EGR_PORT_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_EGR_PORT_WIDTH, self.regWidth)

    if(broadcast):
      self.debugMsg(f"DBE Output Packetizer {self.generatorId} stream {streamId} using broadcast instead of egressPort={egressPort} config.")
      egressConfig = regCompile(egressConfig, 1, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_BROADCAST_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_BROADCAST_WIDTH, self.regWidth)
    else:
      egressConfig = regCompile(egressConfig, 0, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_BROADCAST_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_BROADCAST_WIDTH, self.regWidth)

    if(snoop):
      self.debugMsg(f"DBE Output Packetizer {self.generatorId} stream {streamId} snooping in addition to egressPort={egressPort} config.")
      egressConfig = regCompile(egressConfig, 1, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_SNOOP_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_SNOOP_WIDTH, self.regWidth)
    else:
      egressConfig = regCompile(egressConfig, 0, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_SNOOP_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_SNOOP_WIDTH, self.regWidth)

    self.readModifyWrite(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_6, egressConfig, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_EGR_PORT_OFFSET, 3)

  def configStreamValid(self, streamId:int, streamValid:bool):
    self.readModifyWrite(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_6, streamValid, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_STREAM_VALID_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_STREAM_VALID_WIDTH)

  def enableStream(self, streamId:int):
    self.readModifyWrite(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_6, 1, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_STREAM_VALID_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_STREAM_VALID_WIDTH)

  def disableStream(self, streamId:int):
    self.readModifyWrite(self.getStreamConfigAddrOffset(streamId) + gen_mm.ADDR_STREAM_CONFIG_STREAMS_0_STREAM_CON_6, 0, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_STREAM_VALID_OFFSET, gen_mm.STREAM_CONFIG_STREAMS_0_STREAM_CON_6_STREAM_VALID_WIDTH)

  def configStream(self, streamConfig:OutputPacketizerStreamConfig):
    self.configStreamIpDa(streamConfig.streamId, streamConfig.ipv4Da)
    self.configStreamPacketSize(streamConfig.streamId, streamConfig.pktSize)
    self.configStreamTxRate(streamConfig.streamId, streamConfig.txRate)
    self.configStreamEgress(streamConfig.streamId, streamConfig.egrPortId, streamConfig.broadcast, streamConfig.snoop)
    self.configStreamValid(streamConfig.streamId, streamConfig.streamValid)

  ########################################
  # Top Config
  ########################################
  # This function updates all config associated with the packet generator including egress port and stream info.
  # To do this safely, this funciton disables generation of packets first. This prevents packets with a mix of
  # headers or potentially incompatible config from being accidentally transmitted.
  def configAll(self, config:OutputPacketizerConfig):
    # Disable generation first
    self.debugMsg(f"Disabling DBE Output Packetizer {self.generatorId} to change configuration; Must be manually re-enabled")
    self.disableAll()
    while self.areAnyRunning():
      pass

    if(len(config.egressPortConfigs)>self.numEgressPorts):
      raise Exception(f"Provided OutputPacketizerConfig contained config for {len(config.egressPortConfigs)} egress ports but the OutputPacketizer only has {self.numEgressPorts} egress ports.")

    if(len(config.streamConfigs)>self.numStreams):
      raise Exception(f"Provided OutputPacketizerConfig contained config for {len(config.streamConfigs)} streams but the OutputPacketizer only allows up to {self.numStreams} streamas.")

    self.debugMsg("Configuring Egress Ports and Streams with the following config:")
    self.debugMsg(str(config))

    # Configure Egress Ports
    for egressPortConfig in config.egressPortConfigs:
      self.debugMsg(f"Starting config of Egress Port {egressPortConfig.portId}")
      self.configEgressPort(egressPortConfig)

    # Configure Streams
    for streamConfig in config.streamConfigs:
      self.debugMsg(f"Starting config of Stream {streamConfig.streamId}")
      self.configStream(streamConfig)

    # Configure Internal Clients
    self.configClients(config.internalClientConfigs)

    # Configure Scheduler
    self.configSched(config.schedConfig.schedGenMode, config.schedConfig.schedGenLimit)

  def areAnyRunning(self)->bool:
    client0Running = self.isInternalClient0Running()
    client1Running = self.isInternalClient1Running()
    schedRunning = self.isSchedRunning()
    genRunning = self.isGenRunning()
    return any((client0Running, client1Running, schedRunning, genRunning))

  def areAllRunning(self)->bool:
    client0Running = self.isInternalClient0Running()
    client1Running = self.isInternalClient1Running()
    schedRunning = self.isSchedRunning()
    genRunning = self.isGenRunning()
    return all((client0Running, client1Running, schedRunning, genRunning))

  def enableAll(self):
    self.genEnable()
    self.schedEnable()
    self.internalClient0Enable()
    self.internalClient1Enable()

  def disableAll(self):
    self.internalClient0Disable()
    self.internalClient1Disable()
    self.schedDisable()
    self.genDisable()

class NullOutputPacketizer(OutputPacketizer, metaclass=UnimplementedMeta):
  def __init__(self, outputPacketizerAddrOffset, fpgaWrFunction, fpgaRdFunction, generatorId:int):
    outputPacketizerAddrBits = math.ceil(math.log(gen_mm.DBE_OUTPUT_PACKETIZER_SIZE,2))
    NullCore.__init__(self, outputPacketizerAddrOffset, outputPacketizerAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)