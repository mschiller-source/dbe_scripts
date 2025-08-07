##################################################################################
# Various classes and functions for managing the DBE switch
##################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
##################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile, vectorize
import dbe_ip_utils.dbe_mmap.dbe_switch_consts as switch_mm
import math

# Container class for the lookup entries used in the DBE Switch Ingress Port Classifier
class SwitchLookupEntry:
  def __init__(self):
    self.entryId   = 0
    self.valid     = False
    self.egrPortId = 0
    self.broadcast = 0
    self.snoop     = 0

  def __str__(self):
    luEntryStr = "LookupEntry instance\n"
    luEntryStr += f"self.entryId   = {self.entryId}\n"
    luEntryStr += f"self.valid     = {self.valid}\n"
    luEntryStr += f"self.egrPortId = {self.egrPortId}\n"
    luEntryStr += f"self.broadcast = {self.broadcast}\n"
    luEntryStr += f"self.snoop     = {self.snoop}\n"
    return luEntryStr
  
# Container class for the DBE Switch Ingress Port Config
class SwitchIngressPortConfig:
  def __init__(self):
    self.ingPortId = 0
    self.luMode    = 0
    self.luEntries = []

  def addLookupEntry(self, lookupEntry:SwitchLookupEntry):
    self.luEntries.append(lookupEntry)

  def __str__(self):
    ingPortConfigStr = "LookupConfig instance\n"
    ingPortConfigStr += f"self.ingPortId = {self.ingPortId}\n"
    ingPortConfigStr += f"self.luMode    = {self.luMode}\n"
    for entry in self.luEntries:
      ingPortConfigStr += str(entry)
    return ingPortConfigStr

# Container class for the DBE Switch Egress Port Config
class SwitchEgressPortConfig:
  def __init__(self):
    pass

class SwitchStats(Core):
  def __init__(self, statsAddrOffset, fpgaWrFunction, fpgaRdFunction):
    # This Core is embedded in the switch reg space so doesn't have it's own AXI bus
    firstIncludedAddr = switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL
    lastIncludedAddr  = switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_TOD_LAST_HI
    statsAddrBits = math.ceil(math.log(lastIncludedAddr-firstIncludedAddr+4,2))
    Core.__init__(self, statsAddrOffset, statsAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    # Raw Port Stats
    self.totalPortPkts     = 0
    self.totalPortBytes    = 0
    self.totalPortTodFirst = 0
    self.totalPortTodLast  = 0
    self.lastPortPkts      = 0
    self.lastPortBytes     = 0
    self.lastPortTodLast   = 0

  ##################
  # Utilities
  ##################
  def __convTodToSeconds(self, todNs:int)->float:
    return todNs * 2.405E-9

  # This function is a little different from others
  # Make this class scalable for all eth_stats blocks by using ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_* addresses.
  # However, this Core has already been given the base address of ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL
  # which means we need to subtract off the base address from each ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_*
  # to make sure it goes to the right location for each eth_stats block. This could mean returning a negative number
  def getPortAddrOffset(self, targetAddr)->int:
    return (targetAddr - switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL)


  ##################
  # Port Stats
  ##################
  # This Core has already been given the base address offset to the stats for the port
  # Use the 
  def updatePortPkts(self)->int:
    pktsLo = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_PKTS_LO))
    pktsHi = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_PKTS_HI))
    pkts = (pktsHi<<32) + pktsLo
    return pkts

  def updatePortBytes(self)->int:
    bytesLo = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_BYTES_LO))
    bytesHi = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_BYTES_HI))
    bytes = (bytesHi<<32) + bytesLo
    return bytes

  def updatePortTodFirst(self)->int:
    todLo = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_TOD_FIRST_LO))
    todHi = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_TOD_FIRST_HI))
    tod = (todHi<<32) + todLo
    return tod

  def updatePortTodLast(self)->int:
    todLo = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_TOD_LAST_LO))
    todHi = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_TOD_LAST_HI))
    tod = (todHi<<32) + todLo
    return tod

  def waitPreOpReady(self):
    # Wait for the eth stats block to acknowledge we are about to start a request by setting opDone=0
    opDone = 1
    while opDone:
      opDone = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_STATUS), switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_STATUS_STATS_REQ_DONE_OFFSET, switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_STATUS_STATS_REQ_DONE_WIDTH)

  def waitOpDone(self):
    # Wait for the eth stats block to acknowledge we finished the op by setting opDone=1
    opDone = 0
    while not opDone:
      opDone = self.read(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_STATUS), switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_STATUS_STATS_REQ_DONE_OFFSET, switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_STATUS_STATS_REQ_DONE_WIDTH)

  def clearPortStats(self):
    # Sample stats by creating a rising edge on sample
    eth_stats_ctrl = 0
    self.write(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL), eth_stats_ctrl)

    self.waitPreOpReady()

    eth_stats_ctrl = regCompile(eth_stats_ctrl, 1, switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL_STATS_REQ_SAMPLE_OFFSET, switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL_STATS_REQ_SAMPLE_WIDTH,self.regWidth)
    self.write(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL), eth_stats_ctrl)

    self.waitOpDone()

    # Reset internal view of stats as well
    self.totalPortPkts     = 0
    self.totalPortBytes    = 0
    self.totalPortTodFirst = 0
    self.totalPortTodLast  = 0
    self.lastPortPkts      = 0
    self.lastPortBytes     = 0
    self.lastPortTodLast   = 0

  def samplePortStats(self):
    # Sample stats by creating a rising edge on sample
    eth_stats_ctrl = 0
    self.write(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL), eth_stats_ctrl)

    self.waitPreOpReady()

    eth_stats_ctrl = regCompile(eth_stats_ctrl, 1, switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL_STATS_REQ_SAMPLE_OFFSET, switch_mm.DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL_STATS_REQ_SAMPLE_WIDTH,self.regWidth)
    self.write(self.getPortAddrOffset(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL), eth_stats_ctrl)

    self.waitOpDone()

  def updatePortStats(self):

    self.samplePortStats()

    # Assign stats and return
    currentPkts     = self.updatePortPkts()
    currentBytes    = self.updatePortBytes()
    currentTodFirst = self.updatePortTodFirst()
    currentTodLast  = self.updatePortTodLast()
    
    # Update Packets
    if(currentPkts>self.lastPortPkts):
      # No roll-over in stats
      deltaPkts = currentPkts-self.lastPortPkts
    else:
      # Roll-over in stats
      deltaPkts = self.lastPortPkts-currentPkts
    self.totalPortPkts += deltaPkts

    # Update Bytes
    if(currentBytes>self.lastPortBytes):
      # No roll-over in stats
      deltaBytes = currentBytes-self.lastPortBytes
    else:
      # Roll-over in stats
      deltaBytes = self.lastPortBytes-currentBytes
    self.totalPortBytes += deltaBytes

    # Update First TOD (this should always be the same)
    self.totalPortTodFirst = currentTodFirst

    # Update Last TOD
    if(currentTodLast>self.lastPortTodLast):
      # No roll-over in stats
      deltaTodLast = currentTodLast-self.lastPortTodLast
    else:
      # Roll-over in stats
      deltaTodLast = self.lastPortTodLast-currentTodLast
    self.totalPortTodLast += deltaTodLast

    # Update the last versions so we can accumulate deltas next time
    self.lastPortPkts = currentPkts
    self.lastPortBytes = currentBytes
    self.lastPortTodLast = currentTodLast

  # Returns to most recently acquired number of packets
  # Call updatePortStats before calling this get the most up-to-date stats
  def getPortPkts(self)->int:
    return self.totalPortPkts

  # Returns to most recently acquired number of bytes
  # Call updatePortStats before calling this get the most up-to-date stats
  def getPortBytes(self)->int:
    return self.totalPortBytes

  # Returns to most recently acquired rate
  # Call updatePortStats before calling this get the most up-to-date stats
  def getPortRateBps(self)->float:
    # Calculate the rate
    if(self.totalPortPkts!=0):
      # Only calculate rate if the packet counter is non-zero
      # If zero, the TODs will read 0 and cause a divide-by-zero error
      todStartSeconds = self.__convTodToSeconds(self.totalPortTodFirst)
      todEndSeconds = self.__convTodToSeconds(self.totalPortTodLast)
      try:
        rateBps = self.totalPortBytes * 8 / (todEndSeconds - todStartSeconds)
      except Exception as e:
        errorStr = f"Error while trying to calculate rate\n"
        errorStr += f"Total Pkts:  {self.totalPortPkts}\n"
        errorStr += f"Total Bytes: {self.totalPortBytes}\n"
        errorStr += f"TOD First:   {todStartSeconds}\n"
        errorStr += f"TOD Last:    {todEndSeconds}\n"
        errorStr += str(e)
        raise Exception(errorStr)

    else:
      rateBps = 0.0

    return rateBps

  def getPortStatsInfo(self)->str:
    portStatsStr = f"Port Stats\n"
    portStatsStr += f"Pkts   = {self.getPortPkts()}\n"
    portStatsStr += f"Bytes  = {self.getPortBytes()}\n"
    portStatsStr += f"Rate   = {self.getPortRateBps()/1E9} Gbps\n"
    return portStatsStr

class SwitchConfig:
  def __init__(self):
    self.ingPortConfigs = []
    self.egrPortConfigs = []

  def addIngressPortConfig(self, ingPortConfig:SwitchIngressPortConfig):
    self.ingPortConfigs.append(ingPortConfig)

  def addEgressPortConfig(self, egrPortConfig:SwitchEgressPortConfig):
    self.egrPortConfigs.append(egrPortConfig)

class Switch(Core):
  def __init__(self, switchAddrOffset, fpgaWrFunction, fpgaRdFunction, numIngPorts:int, numEgrPorts:int, numStreams:int, analyzerPortId:int):
    switchAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_SIZE,2))
    Core.__init__(self, switchAddrOffset, switchAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    self.numIngPorts = numIngPorts
    self.numEgrPorts = numEgrPorts
    self.numStreams = numStreams
    self.analyzerPortId = analyzerPortId
    self.ingPortAddrOffset = switch_mm.ADDR_DBE_SWITCH_ING_PORTS_1 - switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0
    self.egrPortAddrOffset = switch_mm.ADDR_DBE_SWITCH_EGR_PORTS_1 - switch_mm.ADDR_DBE_SWITCH_EGR_PORTS_0
    self.ingPortLuAddrOffset = switch_mm.LU_CONFIG_LU_TBL_ENTRIES_SIZE
    self.luEntryConfigAddrOffset  = switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_1 - switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0

    self.maxNumPorts = 4
    if(self.numIngPorts>self.maxNumPorts):
      raise Exception(f"DBE Switch Cheby regs only supports up to {self.maxNumPorts} Ingress Ports.")
    if(self.numEgrPorts>self.maxNumPorts):
      raise Exception(f"DBE Switch Cheby regs only supports up to {self.maxNumPorts} Egress Ports.")

    self.ingPortStats = [None] * self.numIngPorts
    self.egrPortStats = [None] * self.numEgrPorts

    # Configure the necessary number of stats pseudo-cores
    if(self.numIngPorts>=1):
      self.ingPortStats[0] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_ETH_STATS_CTRL, self.write, self.read)

    if(self.numIngPorts>=2):
      self.ingPortStats[1] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_1_ETH_STATS_CTRL, self.write, self.read)

    if(self.numIngPorts>=3):
      self.ingPortStats[2] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_2_ETH_STATS_CTRL, self.write, self.read)
    
    if(self.numIngPorts==4):
      self.ingPortStats[3] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_ING_PORTS_3_ETH_STATS_CTRL, self.write, self.read)

    # Configure the necessary number of stats pseudo-cores
    if(self.numEgrPorts>=1):
      self.egrPortStats[0] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_EGR_PORTS_0_ETH_STATS_CTRL, self.write, self.read)

    if(self.numEgrPorts>=2):
      self.egrPortStats[1] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_EGR_PORTS_1_ETH_STATS_CTRL, self.write, self.read)

    if(self.numEgrPorts>=3):
      self.egrPortStats[2] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_EGR_PORTS_2_ETH_STATS_CTRL, self.write, self.read)
    
    if(self.numEgrPorts==4):
      self.egrPortStats[3] = SwitchStats(switch_mm.ADDR_DBE_SWITCH_EGR_PORTS_3_ETH_STATS_CTRL, self.write, self.read)

  ################################
  # Config of LU Table Entries
  ################################
  def getLuConfigAddrOffset(self, ingPort:int, entryId:int)->int:
    return switch_mm.ADDR_DBE_SWITCH_LU_TBLS + (self.ingPortLuAddrOffset * ingPort) + (self.luEntryConfigAddrOffset * entryId)

  def configLookupEntry(self, ingPort:int, entryId:int, egressPort:int, broadcast:bool, snoop:bool):
    self.debugMsg(f"Configuring Ingress Port {ingPort} Classifier with @ entry {entryId} with egrPort={egressPort}, bcast={broadcast}, snoop={snoop}")

    # This function is a little goofy because we can read/modify/write multiple fields at the same time.
    # The function to read/modify/write already takes the offset of a single field into account so the 
    # reg data compiled here needs to start without an offset with the first field in the chunk.
    # The read/modify/write function puts the aggregate at the correct offset based on the least significant fields starting point
    # with the understanding that all the fields in the aggregate chunk are contiguous.
    # The LUT valid bit is at bit 0 so shift all of the offsets down by 1 to form an aggregate of field data
    # that is usable by read/modify/write as described above.
    luEntry = 0
    luEntry = regCompile(luEntry, egressPort, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_WIDTH, self.regWidth)

    if(broadcast):
      self.debugMsg(f"DBE Switch Ingress Port {ingPort} Lookup Entry {entryId} using broadcast instead of egressPort={egressPort} config.")
      luEntry = regCompile(luEntry, 1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_WIDTH, self.regWidth)
    else:
      luEntry = regCompile(luEntry, 0, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_WIDTH, self.regWidth)

    if(snoop):
      self.debugMsg(f"DBE Switch Ingress Port {ingPort} Lookup Entry {entryId} snooping in addition to egressPort={egressPort} config.")
      luEntry = regCompile(luEntry, 1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_WIDTH, self.regWidth)
    else:
      luEntry = regCompile(luEntry, 0, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_WIDTH, self.regWidth)

    self.readModifyWrite(self.getLuConfigAddrOffset(ingPort, entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, luEntry, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_OFFSET, 10)

  def configLookupEntryValid(self, ingPort:int, entryId:int, entryValid:bool):
    self.readModifyWrite(self.getLuConfigAddrOffset(ingPort, entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, entryValid, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_WIDTH)

  ################################
  # Config of Ingress Ports
  ################################
  def getIngPortAddrOffset(self, ingPort:int)->int:
    return (self.ingPortAddrOffset * ingPort)

  def getEgrPortAddrOffset(self, egrPort:int)->int:
    return (self.egrPortAddrOffset * egrPort)

  def configLookupMode(self, ingPort:int, lookupMode:int):
    self.write(self.getIngPortAddrOffset(ingPort) + switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_CLASS_CON, lookupMode)

  def configIngressPort(self, ingPortConfig:SwitchIngressPortConfig):
    self.configLookupMode(ingPortConfig.ingPortId, ingPortConfig.luMode)

  ################################
  # Config of entire Switch
  ################################
  # This function updates all config associated with the switch including ingress ports, LU entries, and egress ports
  def configAll(self, config:SwitchConfig):
    if(len(config.ingPortConfigs)>self.numIngPorts):
      raise Exception(f"Provided SwitchConfig contained config for {len(config.ingPortConfigs)} ingress ports but the DBE Switch only has {self.numIngPorts} ingress ports.")

    if(len(config.egrPortConfigs)>self.numEgrPorts):
      raise Exception(f"Provided SwitchConfig contained config for {len(config.egrPortConfigs)} egress ports but the DBE Switch only has {self.numEgrPorts} egress ports.")

    for ingPort in config.ingPortConfigs:
      if(len(ingPort.luEntries)>self.numStreams):
        raise Exception(f"Provided SwitchIngressPortConfig contained config for {len(ingPort.luEntries)} LU entries but the DBE Switch only allows up to {self.numStreams} LU entries per Ingress Port.")

    # Configure Ingress Ports
    for ingPort in config.ingPortConfigs:
      self.debugMsg(f"Starting config of Ingress Port {ingPort.ingPortId} with the following config:")
      self.debugMsg(f"{str(ingPort)}")
      self.configIngressPort(ingPort)

      for luEntry in ingPort.luEntries:
        self.configLookupEntry(ingPort.ingPortId, luEntry.entryId, luEntry.egrPortId, luEntry.broadcast, luEntry.snoop)
        self.configLookupEntryValid(ingPort.ingPortId, luEntry.entryId, luEntry.valid)

  # Samples stats for all configured ports
  def updatePortStats(self):
    for ip in range(self.numIngPorts):
      self.ingPortStats[ip].updatePortStats()

    for ep in range(self.numEgrPorts):
      self.egrPortStats[ep].updatePortStats()

  # clears stats for all configured ports
  def clearPortStats(self):
    for ip in range(self.numIngPorts):
      self.ingPortStats[ip].clearPortStats()

    for ep in range(self.numEgrPorts):
      self.egrPortStats[ep].clearPortStats()

  # Returns a string containing the post recently acquired port stats.
  # If ingPortId is left blank, port stats for all ingress ports are provided.
  # Calls updatePortStats() before calling this function to refresh stats
  def getIngPortStatsInfo(self, ingPortId:int=None, refresh:bool=True)->str:
    if refresh: self.updatePortStats()
    portStatsStr = ""
    if(ingPortId==None):
      for ip in range(self.numIngPorts):
        portStatsStr += f"Ingress Port {ip}\n"
        portStatsStr += self.ingPortStats[ip].getPortStatsInfo()
    else:
      portStatsStr += f"Ingress Port {ingPortId}\n"
      portStatsStr += self.ingPortStats[ingPortId].getPortStatsInfo()
    return portStatsStr

  # Returns a string containing port stats.
  # If egrPortId is left blank, port stats for all egress ports are provided
  # Calls updatePortStats() before calling this function to refresh stats
  def getEgrPortStatsInfo(self, egrPortId:int=None, refresh:bool=True)->str:
    if refresh: self.updatePortStats()
    portStatsStr = ""
    if(egrPortId==None):
      for ep in range(self.numEgrPorts):
        portStatsStr += f"Egress Port {ep}\n"
        portStatsStr += self.egrPortStats[ep].getPortStatsInfo()
    else:
      portStatsStr += f"Egress Port {egrPortId}\n"
      portStatsStr += self.egrPortStats[egrPortId].getPortStatsInfo()
    return portStatsStr