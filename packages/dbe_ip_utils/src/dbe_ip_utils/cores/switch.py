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
    statsAddrBits = math.ceil(math.log(switch_mm.ETH_STATS_SIZE,2))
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
  def __convTodToSeconds(self, todClks:int)->float:
    return todClks * 2.409185018E-9

  def __str__(self):
    stateStr = f"SwitchStats State\n"
    stateStr += f"self.totalPortPkts     =  {self.totalPortPkts    }\n"
    stateStr += f"self.totalPortBytes    =  {self.totalPortBytes   }\n"
    stateStr += f"self.totalPortTodFirst =  {self.totalPortTodFirst}\n"
    stateStr += f"self.totalPortTodLast  =  {self.totalPortTodLast }\n"
    stateStr += f"self.lastPortPkts      =  {self.lastPortPkts     }\n"
    stateStr += f"self.lastPortBytes     =  {self.lastPortBytes    }\n"
    stateStr += f"self.lastPortTodLast   =  {self.lastPortTodLast  }\n"
    return stateStr

  ##################
  # Port Stats
  ##################
  def updatePortPkts(self)->int:
    pktsLo = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_PKTS_LO)
    pktsHi = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_PKTS_HI)
    pkts = (pktsHi<<32) + pktsLo
    return pkts

  def updatePortBytes(self)->int:
    bytesLo = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_BYTES_LO)
    bytesHi = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_BYTES_HI)
    bytes = (bytesHi<<32) + bytesLo
    return bytes

  def updatePortTodFirst(self)->int:
    todLo = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_TOD_FIRST_LO)
    todHi = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_TOD_FIRST_HI)
    tod = (todHi<<32) + todLo
    return tod

  def updatePortTodLast(self)->int:
    todLo = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_TOD_LAST_LO)
    todHi = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_TOD_LAST_HI)
    tod = (todHi<<32) + todLo
    return tod

  def waitPreOpReady(self):
    # Wait for the eth stats block to acknowledge we are about to start a request by setting opDone=0
    opDone = 1
    while opDone:
      opDone = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_STATUS, switch_mm.ETH_STATS_ETH_STATS_STATUS_STATS_REQ_DONE_OFFSET, switch_mm.ETH_STATS_ETH_STATS_STATUS_STATS_REQ_DONE_WIDTH)

  def waitOpDone(self):
    # Wait for the eth stats block to acknowledge we finished the op by setting opDone=1
    opDone = 0
    while not opDone:
      opDone = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_STATUS, switch_mm.ETH_STATS_ETH_STATS_STATUS_STATS_REQ_DONE_OFFSET, switch_mm.ETH_STATS_ETH_STATS_STATUS_STATS_REQ_DONE_WIDTH)

  def clearPortStats(self):
    # Sample stats by creating a rising edge on sample
    eth_stats_ctrl = 0
    self.write(switch_mm.ADDR_ETH_STATS_ETH_STATS_CTRL, eth_stats_ctrl)

    self.waitPreOpReady()

    eth_stats_ctrl = regCompile(eth_stats_ctrl, 1, switch_mm.ETH_STATS_ETH_STATS_CTRL_STATS_REQ_CLEAR_OFFSET, switch_mm.ETH_STATS_ETH_STATS_CTRL_STATS_REQ_CLEAR_WIDTH,self.regWidth)
    self.write(switch_mm.ADDR_ETH_STATS_ETH_STATS_CTRL, eth_stats_ctrl)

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
    self.write(switch_mm.ADDR_ETH_STATS_ETH_STATS_CTRL, eth_stats_ctrl)

    self.waitPreOpReady()

    eth_stats_ctrl = regCompile(eth_stats_ctrl, 1, switch_mm.ETH_STATS_ETH_STATS_CTRL_STATS_REQ_SAMPLE_OFFSET, switch_mm.ETH_STATS_ETH_STATS_CTRL_STATS_REQ_SAMPLE_WIDTH,self.regWidth)
    self.write(switch_mm.ADDR_ETH_STATS_ETH_STATS_CTRL, eth_stats_ctrl)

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

class SwitchIngressPort(Core):
  def __init__(self, ingPortAddrOffset, fpgaWrFunction, fpgaRdFunction, ingPortId:int, numStreams:int):
    ingPortAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_INGRESS_PORT_SIZE,2))
    Core.__init__(self, ingPortAddrOffset, ingPortAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.ingPortId = ingPortId
    self.numStreams = numStreams
    self.portStats = SwitchStats(switch_mm.ADDR_DBE_SWITCH_INGRESS_PORT_ETH_STATS, self.write, self.read)

  ################################
  # Config
  ################################
  def getLuConfigAddrOffset(self, entryId:int)->int:
    return switch_mm.ADDR_DBE_SWITCH_INGRESS_PORT_LU_CONFIG + (switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_SIZE * entryId)

  def configLookupEntry(self, entryId:int, egressPort:int, broadcast:bool, snoop:bool):
    if(entryId>self.numStreams-1):
      raise Exception(f"Ingress Port {self.ingPortId} only contains {self.numStreams} LU Table entries so entryId {entryId} is out of range.")

    self.debugMsg(f"Configuring Ingress Port {self.ingPortId} Classifier with @ entry {entryId} with egrPort={egressPort}, bcast={broadcast}, snoop={snoop}")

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
      self.debugMsg(f"DBE Switch Ingress Port {self.ingPortId} Lookup Entry {entryId} using broadcast instead of egressPort={egressPort} config.")
      luEntry = regCompile(luEntry, 1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_WIDTH, self.regWidth)
    else:
      luEntry = regCompile(luEntry, 0, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_WIDTH, self.regWidth)

    if(snoop):
      self.debugMsg(f"DBE Switch Ingress Port {self.ingPortId} Lookup Entry {entryId} snooping in addition to egressPort={egressPort} config.")
      luEntry = regCompile(luEntry, 1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_WIDTH, self.regWidth)
    else:
      luEntry = regCompile(luEntry, 0, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_OFFSET-1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_WIDTH, self.regWidth)

    self.readModifyWrite(self.getLuConfigAddrOffset(entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, luEntry, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_OFFSET, 10)

  def configLookupEntryValid(self, entryId:int, entryValid:bool):
    self.readModifyWrite(self.getLuConfigAddrOffset(entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, entryValid, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_WIDTH)

  def configLookupMode(self, lookupMode:int):
    self.write(switch_mm.ADDR_DBE_SWITCH_INGRESS_PORT_CLASS_CON, lookupMode)

  def configAll(self, ingPortConfig:SwitchIngressPortConfig):
    self.configLookupMode(ingPortConfig.luMode)

    for luEntry in ingPortConfig.luEntries:
      self.configLookupEntry(luEntry.entryId, luEntry.egrPortId, luEntry.broadcast, luEntry.snoop)
      self.configLookupEntryValid(luEntry.entryId, luEntry.valid)


class SwitchEgressPort(Core):
  def __init__(self, egrPortAddrOffset, fpgaWrFunction, fpgaRdFunction, egrPortId:int):
    egrPortAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_EGRESS_PORT_SIZE,2))
    Core.__init__(self, egrPortAddrOffset, egrPortAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.egrPortId = egrPortId
    self.portStats = SwitchStats(switch_mm.ADDR_DBE_SWITCH_EGRESS_PORT_ETH_STATS, self.write, self.read)

  def anyErrors(self)->bool:
    pbStatus = self.read(switch_mm.ADDR_DBE_SWITCH_EGRESS_PORT_PB_STATUS)
    if(pbStatus!=0):
      return True

    schedStatus = self.read(switch_mm.ADDR_DBE_SWITCH_EGRESS_PORT_SCHED_STATUS)
    if(schedStatus!=0):
      return True

    return False

  def getStatusInfo(self)->str:
    dropStatus = vectorize(self.read(switch_mm.ADDR_DBE_SWITCH_EGRESS_PORT_DROPS), self.regWidth)
    pbStatus = vectorize(self.read(switch_mm.ADDR_DBE_SWITCH_EGRESS_PORT_PB_STATUS), self.regWidth)
    schedStatus = vectorize(self.read(switch_mm.ADDR_DBE_SWITCH_EGRESS_PORT_SCHED_STATUS), self.regWidth)

    errStr =  f"-----------------------------------------\n"
    errStr += f"Egress Port {self.egrPortId} Status\n"
    errStr += f"-----------------------------------------\n"
    errStr += f"---------------------------\n"
    errStr += f"Drop types per Source Interface\n"
    errStr += f"---------------------------\n"
    errStr += f"Source Interface           3 | 2 | 1 | 0\n"
    errStr += f"                           -------------\n"
    errStr += f"pkt_filt_drop_2_sops:      {dropStatus[3]} | {dropStatus[2]} | {dropStatus[1]} | {dropStatus[0]}\n"
    errStr += f"pkt_filt_drop_2_eops:      {dropStatus[7]} | {dropStatus[6]} | {dropStatus[5]} | {dropStatus[4]}\n"
    errStr += f"pkt_filt_drop_cong:        {dropStatus[11]} | {dropStatus[10]} | {dropStatus[9]} | {dropStatus[8]}\n"
    errStr += f"pkt_filt_drop_short:       {dropStatus[15]} | {dropStatus[14]} | {dropStatus[13]} | {dropStatus[12]}\n"
    errStr += f"pkt_filt_drop_prev_pad:    {dropStatus[19]} | {dropStatus[18]} | {dropStatus[17]} | {dropStatus[16]}\n"
    errStr += f"---------------------------\n"
    errStr += f"Errors per Source Interface\n"
    errStr += f"---------------------------\n"
    errStr += f"Source Interface           3 | 2 | 1 | 0\n"
    errStr += f"                           -------------\n"
    errStr += f"pb_sop_err:                {pbStatus[3]} | {pbStatus[2]} | {pbStatus[1]} | {pbStatus[0]}\n"
    errStr += f"pb_eop_err:                {pbStatus[7]} | {pbStatus[6]} | {pbStatus[5]} | {pbStatus[4]}\n"
    errStr += f"pb_pkt_ram_overflow:       {pbStatus[11]} | {pbStatus[10]} | {pbStatus[9]} | {pbStatus[8]}\n"
    errStr += f"pb_meta_fifo_overflow:     {pbStatus[15]} | {pbStatus[14]} | {pbStatus[13]} | {pbStatus[12]}\n"
    errStr += f"pb_rd_req_err:             {pbStatus[19]} | {pbStatus[18]} | {pbStatus[17]} | {pbStatus[16]}\n"
    errStr += f"pb_pkt_ram_underflow:      {pbStatus[23]} | {pbStatus[22]} | {pbStatus[21]} | {pbStatus[20]}\n"
    errStr += f"pb_meta_fifo_underflow:    {pbStatus[27]} | {pbStatus[26]} | {pbStatus[25]} | {pbStatus[24]}\n"
    errStr += f"sched_src_fifo_overflow:   {schedStatus[3]} | {schedStatus[2]} | {schedStatus[1]} | {schedStatus[0]}\n"
    errStr += f"sched_src_fifo_underflow:  {schedStatus[7]} | {schedStatus[6]} | {schedStatus[5]} | {schedStatus[4]}\n"
    errStr += f"---------------------------\n"
    errStr += f"Errors per Egress Port\n"
    errStr += f"---------------------------\n"
    errStr += f"sched_port_fifo_overflow:  {schedStatus[8]}\n"
    errStr += f"sched_port_fifo_underflow: {schedStatus[9]}\n"
    errStr += f"dest_mux_err:              {schedStatus[10]}\n"
    return errStr

class Switch(Core):
  def __init__(self, switchAddrOffset, fpgaWrFunction, fpgaRdFunction, numIngPorts:int, numEgrPorts:int, numStreams:int):
    switchAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_SIZE,2))
    Core.__init__(self, switchAddrOffset, switchAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    self.maxNumPorts = 4

    if(numIngPorts>self.maxNumPorts):
      raise Exception(f"DBE Switch Cheby regs only supports up to {self.maxNumPorts} Ingress Ports.")
    if(numEgrPorts>self.maxNumPorts):
      raise Exception(f"DBE Switch Cheby regs only supports up to {self.maxNumPorts} Egress Ports.")

    self.numIngPorts = min(numIngPorts, self.maxNumPorts)
    self.numEgrPorts = min(numEgrPorts, self.maxNumPorts)
    self.numStreams = numStreams

    self.ingPorts = [None] * self.numIngPorts
    for ip in range(self.numIngPorts):
      self.ingPorts[ip] = SwitchIngressPort(switch_mm.ADDR_DBE_SWITCH_ING_PORTS + (ip * switch_mm.DBE_SWITCH_ING_PORTS_0_ING_PORT_SIZE) , self.write, self.read, ip, self.numStreams)

    self.egrPorts = [None] * self.numEgrPorts
    for ep in range(self.numEgrPorts):
      self.egrPorts[ep] = SwitchEgressPort(switch_mm.ADDR_DBE_SWITCH_EGR_PORTS + (ep * switch_mm.DBE_SWITCH_EGR_PORTS_0_EGR_PORT_SIZE) , self.write, self.read, ep)

  ################################
  # Config of entire Switch
  ################################
  # This function updates all config associated with the switch including ingress ports, LU entries, and egress ports
  def configAll(self, switchConfig:SwitchConfig):
    if(len(switchConfig.ingPortConfigs)>self.numIngPorts):
      raise Exception(f"Provided SwitchConfig contained config for {len(switchConfig.ingPortConfigs)} ingress ports but the DBE Switch only has {self.numIngPorts} ingress ports.")

    if(len(switchConfig.egrPortConfigs)>self.numEgrPorts):
      raise Exception(f"Provided SwitchConfig contained config for {len(switchConfig.egrPortConfigs)} egress ports but the DBE Switch only has {self.numEgrPorts} egress ports.")

    for ingPort in switchConfig.ingPortConfigs:
      if(len(ingPort.luEntries)>self.numStreams):
        raise Exception(f"Provided SwitchIngressPortConfig contained config for {len(ingPort.luEntries)} LU entries but the DBE Switch only allows up to {self.numStreams} LU entries per Ingress Port.")

    # Configure Ingress Ports
    for ingPortConfig in switchConfig.ingPortConfigs:
      self.debugMsg(f"Starting config of Ingress Port {ingPortConfig.ingPortId} with the following config:")
      self.debugMsg(f"{str(ingPortConfig)}")
      self.ingPorts[ingPortConfig.ingPortId].configAll(ingPortConfig)


  # Samples stats for all configured ports
  def updatePortStats(self):
    for ip in range(self.numIngPorts):
      self.ingPorts[ip].portStats.updatePortStats()

    for ep in range(self.numEgrPorts):
      self.egrPorts[ep].portStats.updatePortStats()

  # clears stats for all configured ports
  def clearPortStats(self):
    for ip in range(self.numIngPorts):
      self.ingPorts[ip].portStats.clearPortStats()

    for ep in range(self.numEgrPorts):
      self.egrPorts[ep].portStats.clearPortStats()

  # Returns a string containing the post recently acquired port stats.
  # If ingPortId is left blank, port stats for all ingress ports are provided.
  # Calls updatePortStats() before calling this function to refresh stats
  def getIngPortStatsInfo(self, ingPortId:int=None, refresh:bool=True)->str:
    if refresh: self.updatePortStats()
    portStatsStr = ""
    if(ingPortId==None):
      for ip in range(self.numIngPorts):
        portStatsStr += f"Ingress Port {ip}\n"
        portStatsStr += self.ingPorts[ip].portStats.getPortStatsInfo()
    else:
      portStatsStr += f"Ingress Port {ingPortId}\n"
      portStatsStr += self.ingPorts[ingPortId].portStats.getPortStatsInfo()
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
        portStatsStr += self.egrPorts[ep].portStats.getPortStatsInfo()
    else:
      portStatsStr += f"Egress Port {egrPortId}\n"
      portStatsStr += self.egrPorts[egrPortId].portStats.getPortStatsInfo()
    return portStatsStr