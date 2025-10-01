##################################################################################
# Various classes and functions for managing the DBE switch
##################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
##################################################################################
from dbe_ip_utils.cores.core import Core, NullCore, preempted_by_exception
from dbe_ip_utils.driver_utils.object_logging import LoggedObject
from dbe_ip_utils.driver_utils.regs_utils import regParse, regCompile, vectorize
import dbe_ip_utils.dbe_mmap.dbe_switch_consts as switch_mm
import math

#######################################################################
#######################################################################
# Config Related Classes
# No interactions with FPGA
#######################################################################
#######################################################################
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

class SwitchConfig:
  def __init__(self):
    self.ingPortConfigs = []
    self.egrPortConfigs = []

  def addIngressPortConfig(self, ingPortConfig:SwitchIngressPortConfig):
    self.ingPortConfigs.append(ingPortConfig)

  def addEgressPortConfig(self, egrPortConfig:SwitchEgressPortConfig):
    self.egrPortConfigs.append(egrPortConfig)

#######################################################################
#######################################################################
# Classes for interacting with eth_stats.vhd
#######################################################################
#######################################################################
# Class that specs the interactions with the eth_stats.vhd block in the FPGA but doesn't interact with the FPGA at all.
# Used by the EmptySwitchIngressPort and EmptySwitchEgressPort classes when the corresponding Ingress/Egress Ports aren't included in the FPGA .
# The other implementation of this class inherits some utility/status functions but mostly overrides the functions defined here.
class EmptySwitchStats(Core):
  def __init__(self, statsAddrOffset, fpgaWrFunction, fpgaRdFunction):
    statsAddrBits = math.ceil(math.log(switch_mm.ETH_STATS_SIZE,2))
    Core.__init__(self, statsAddrOffset, statsAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    # Raw Port Stats
    self.totalPortPkts     = 0
    self.totalPortBytes    = 0
    self.totalPortDrops    = 0
    self.totalPortTodFirst = 0
    self.totalPortTodLast  = 0
    self.lastPortPkts      = 0
    self.lastPortBytes     = 0
    self.lastPortDrops     = 0
    self.lastPortTodLast   = 0

  ##################
  # Utilities
  ##################
  def _convTodToSeconds(self, todClks:int)->float:
    return todClks * 2.409185018E-9

  def __str__(self):
    stateStr = f"SwitchStats State\n"
    stateStr += f"self.totalPortPkts     =  {self.totalPortPkts    }\n"
    stateStr += f"self.totalPortBytes    =  {self.totalPortBytes   }\n"
    stateStr += f"self.totalPortDrops    =  {self.totalPortDrops   }\n"
    stateStr += f"self.totalPortTodFirst =  {self.totalPortTodFirst}\n"
    stateStr += f"self.totalPortTodLast  =  {self.totalPortTodLast }\n"
    stateStr += f"self.lastPortPkts      =  {self.lastPortPkts     }\n"
    stateStr += f"self.lastPortBytes     =  {self.lastPortBytes    }\n"
    stateStr += f"self.lastPortDrops     =  {self.lastPortDrops    }\n"
    stateStr += f"self.lastPortTodLast   =  {self.lastPortTodLast  }\n"
    return stateStr

  ##################
  # Port Stats
  ##################
  def updatePortPkts(self)->int:
    return 0

  def updatePortBytes(self)->int:
    return 0

  def updatePortDrops(self)->int:
    return 0

  def updatePortTodFirst(self)->int:
    return 0

  def updatePortTodLast(self)->int:
    return 0

  def waitPreOpReady(self):
    pass

  def waitOpDone(self):
    pass

  def clearPortStats(self):
    pass

  def samplePortStats(self):
    pass

  def updatePortStats(self):
    pass

  def getPortPkts(self)->int:
    return 0

  def getPortBytes(self)->int:
    return 0

  def getPortDrops(self)->int:
    return 0

  def getPortRateBps(self)->float:
    return 0.0

  ##################
  # Status
  ##################
  def getPortStatsInfo(self)->str:
    portStatsStr = f"Port Stats\n"
    portStatsStr += f"Pkts   = {self.getPortPkts()}\n"
    portStatsStr += f"Bytes  = {self.getPortBytes()}\n"
    portStatsStr += f"Rate   = {self.getPortRateBps()/1E9} Gbps\n"
    portStatsStr += f"Drops  = {self.getPortDrops()}\n"
    return portStatsStr

# Class that follows the interface established by EmptySwitchStatus and interacts with the FPGA.
# Used by the SwitchIngressPort and SwitchEgressPort classes when they ARE included in the FPGA.
# Inherits some utility/status functions but mostly overrides the functions defined in EmptySwitchStats.
class SwitchStats(EmptySwitchStats):
  def __init__(self, statsAddrOffset, fpgaWrFunction, fpgaRdFunction):
    EmptySwitchStats.__init__(self, statsAddrOffset, fpgaWrFunction, fpgaRdFunction)

  ##################
  # Utilities
  ##################
  # Inherited from EmptySwitchStats

  ##################
  # Port Stats
  ##################
  # Override all other methods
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

  def updatePortDrops(self)->int:
    dropsLo = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_DROPS_LO)
    dropsHi = self.read(switch_mm.ADDR_ETH_STATS_ETH_STATS_DROPS_HI)
    drops = (dropsHi<<32) + dropsLo
    return drops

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
    self.totalPortsDrops   = 0
    self.totalPortTodFirst = 0
    self.totalPortTodLast  = 0
    self.lastPortPkts      = 0
    self.lastPortBytes     = 0
    self.lastPortDrops     = 0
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
    currentDrops    = self.updatePortDrops()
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

    # Update Drops
    if(currentDrops>self.lastPortDrops):
      # No roll-over in stats
      deltaDrops = currentDrops-self.lastPortDrops
    else:
      # Roll-over in stats
      deltaDrops = self.lastPortDrops-currentDrops
    self.totalPortDrops += deltaDrops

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
    self.lastPortDrops = currentDrops
    self.lastPortTodLast = currentTodLast

  # Returns to most recently acquired number of packets
  # Call updatePortStats before calling this get the most up-to-date stats
  def getPortPkts(self)->int:
    return self.totalPortPkts

  # Returns to most recently acquired number of bytes
  # Call updatePortStats before calling this get the most up-to-date stats
  def getPortBytes(self)->int:
    return self.totalPortBytes

  # Returns to most recently acquired number of drops
  # Call updatePortStats before calling this get the most up-to-date stats
  def getPortDrops(self)->int:
    return self.totalPortDrops

  # Returns to most recently acquired rate
  # Call updatePortStats before calling this get the most up-to-date stats
  def getPortRateBps(self)->float:
    # Calculate the rate
    if(self.totalPortPkts>1):
      # Only calculate rate if the packet counter has at least 2 packets
      # If zero or one, the TOD delta will read 0 and cause a divide-by-zero error
      todStartSeconds = self._convTodToSeconds(self.totalPortTodFirst)
      todEndSeconds = self._convTodToSeconds(self.totalPortTodLast)
      try:
        rateBps = self.totalPortBytes * 8 / (todEndSeconds - todStartSeconds)
      except Exception as e:
        errorStr = f"Error while trying to calculate rate\n"
        errorStr += f"Total Pkts:  {self.totalPortPkts}\n"
        errorStr += f"Total Bytes: {self.totalPortBytes}\n"
        errorStr += f"Total Drops: {self.totalPortDrops}\n"
        errorStr += f"TOD First:   {todStartSeconds}\n"
        errorStr += f"TOD Last:    {todEndSeconds}\n"
        errorStr += str(e)
        raise Exception(errorStr)

    else:
      rateBps = 0.0

    return rateBps

  ##################
  # Status
  ##################
  # Inherited from EmptySwitchStats

#######################################################################
#######################################################################
# Classes for interactinng with ingress_port.vhd
#######################################################################
#######################################################################
# Class that specs the interactions with the ingress_port.vhd block in the FPGA but doesn't interact with the FPGA at all.
# Used by the Switch class when the corresponding Ingress Ports aren't included in the FPGA.
# The other implementation of this class inherits some utility/status functions but mostly overrides the functions defined here.
class EmptySwitchIngressPort(Core):
  def __init__(self, ingPortAddrOffset, fpgaWrFunction, fpgaRdFunction, ingPortId:int, numStreams:int):
    ingPortAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_INGRESS_PORT_SIZE,2))
    Core.__init__(self, ingPortAddrOffset, ingPortAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.ingPortId = ingPortId
    self.numStreams = numStreams
    self.portStats = EmptySwitchStats(switch_mm.ADDR_DBE_SWITCH_INGRESS_PORT_ETH_STATS, self.write, self.read)

  ################################
  # Utilities
  ################################
  def _getLuConfigAddrOffset(self, entryId:int)->int:
    return switch_mm.ADDR_DBE_SWITCH_INGRESS_PORT_LU_CONFIG + (switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_SIZE * entryId)

  ################################
  # Config
  ################################
  def configLookupEntry(self, entryId:int, egressPort:int, broadcast:bool, snoop:bool):
    pass

  def configLookupEntryValid(self, entryId:int, entryValid:bool):
    pass

  def configLookupMode(self, lookupMode:int):
    pass

  def configAll(self, ingPortConfig:SwitchIngressPortConfig):
    pass

# Class that follows the interface established by EmptySwitchIngressPort and interacts with the FPGA.
# Used by the Switch class when the corresponding Ingress Ports ARE included in the FPGA.
# Inherits some utility/status functions but mostly overrides the functions defined in EmptySwitchIngressPort.
class SwitchIngressPort(EmptySwitchIngressPort):
  def __init__(self, ingPortAddrOffset, fpgaWrFunction, fpgaRdFunction, ingPortId:int, numStreams:int):
    EmptySwitchIngressPort.__init__(self, ingPortAddrOffset, fpgaWrFunction, fpgaRdFunction, ingPortId, numStreams)
    # Need override self.portStats with the version of SwitchStats that interacts with the FPGA
    self.portStats = SwitchStats(switch_mm.ADDR_DBE_SWITCH_INGRESS_PORT_ETH_STATS, self.write, self.read)

  ################################
  # Utilities
  ################################
  # Inherit from EmptySwitchIngressPort

  ################################
  # Config
  ################################
  # Reimplement to interact with the FPGA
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

    self.readModifyWrite(self._getLuConfigAddrOffset(entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, luEntry, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_OFFSET, 10)

  def configLookupEntryValid(self, entryId:int, entryValid:bool):
    self.readModifyWrite(self._getLuConfigAddrOffset(entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, entryValid, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_WIDTH)

  def configLookupMode(self, lookupMode:int):
    self.write(switch_mm.ADDR_DBE_SWITCH_INGRESS_PORT_CLASS_CON, lookupMode)

  def configAll(self, ingPortConfig:SwitchIngressPortConfig):
    self.configLookupMode(ingPortConfig.luMode)

    for luEntry in ingPortConfig.luEntries:
      self.configLookupEntry(luEntry.entryId, luEntry.egrPortId, luEntry.broadcast, luEntry.snoop)
      self.configLookupEntryValid(luEntry.entryId, luEntry.valid)


#######################################################################
#######################################################################
# Classes for interactinng with egress_port.vhd
#######################################################################
#######################################################################
# Class that specs the interactions with the egress_port.vhd block in the FPGA but doesn't interact with the FPGA at all.
# Used by the Switch class when the corresponding Egress Ports aren't included in the FPGA.
# The other implementation of this class inherits some utility/status functions but mostly overrides the functions defined here.
class EmptySwitchEgressPort(Core):
  def __init__(self, egrPortAddrOffset, fpgaWrFunction, fpgaRdFunction, egrPortId:int):
    egrPortAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_EGRESS_PORT_SIZE,2))
    Core.__init__(self, egrPortAddrOffset, egrPortAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)
    self.egrPortId = egrPortId
    self.portStats = EmptySwitchStats(switch_mm.ADDR_DBE_SWITCH_EGRESS_PORT_ETH_STATS, self.write, self.read)

  def anyErrors(self)->bool:
    return False

  def getStatusInfo(self)->str:
    errStr =  f"-----------------------------------------\n"
    errStr += f"Egress Port {self.egrPortId} Status\n"
    errStr += f"-----------------------------------------\n"
    errStr += f"N/A\n"
    return errStr

# Class that follows the interface established by EmptySwitchEgressPort and interacts with the FPGA.
# Used by the Switch class when the corresponding Ingress Ports ARE included in the FPGA.
# Inherits some utility/status functions but mostly overrides the functions defined in EmptySwitchEgressPort.
class SwitchEgressPort(Core):
  def __init__(self, egrPortAddrOffset, fpgaWrFunction, fpgaRdFunction, egrPortId:int):
    EmptySwitchEgressPort.__init__(self, egrPortAddrOffset, fpgaWrFunction, fpgaRdFunction, egrPortId)
    # Need override self.portStats with the version of SwitchStats that interacts with the FPGA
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

#######################################################################
#######################################################################
#######################################################################
#######################################################################
class Switch(Core):
  def __init__(self, switchAddrOffset, fpgaWrFunction, fpgaRdFunction):
    switchAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_SIZE,2))
    Core.__init__(self, switchAddrOffset, switchAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    self.maxNumPorts = 4

    # Create some default to establish the variable but init them from reg reads
    # This this after Core.__init__(...) to inherit read/write functions
    self.configuredPorts = 0
    self.numPorts = 0
    self.ingAllowed = []
    self.egrAllowed = []
    self.hairpinAllowed = []
    self.numStreams = 0

    self.ingPorts = [None] * self.maxNumPorts
    self.egrPorts = [None] * self.maxNumPorts
    self.__initFromConfig()

  def __initFromConfig(self):
    # Read and parse the config
    configRdData = self.read(switch_mm.ADDR_DBE_SWITCH_SWITCH_CONFIG)
    self.configuredPorts = regParse(configRdData, switch_mm.DBE_SWITCH_SWITCH_CONFIG_NUM_PORTS_OFFSET, switch_mm.DBE_SWITCH_SWITCH_CONFIG_NUM_PORTS_WIDTH, self.regWidth)
    self.ingAllowed = vectorize(regParse(configRdData, switch_mm.DBE_SWITCH_SWITCH_CONFIG_ING_ALLOWED_OFFSET, switch_mm.DBE_SWITCH_SWITCH_CONFIG_ING_ALLOWED_WIDTH, self.regWidth), self.regWidth)
    self.egrAllowed = vectorize(regParse(configRdData, switch_mm.DBE_SWITCH_SWITCH_CONFIG_EGR_ALLOWED_OFFSET, switch_mm.DBE_SWITCH_SWITCH_CONFIG_EGR_ALLOWED_WIDTH, self.regWidth), self.regWidth)
    self.hairpinAllowed = vectorize(regParse(configRdData, switch_mm.DBE_SWITCH_SWITCH_CONFIG_HAIRPIN_ALLOWED_OFFSET, switch_mm.DBE_SWITCH_SWITCH_CONFIG_HAIRPIN_ALLOWED_WIDTH, self.regWidth), self.regWidth)
    self.numStreams = regParse(configRdData, switch_mm.DBE_SWITCH_SWITCH_CONFIG_NUM_STREAMS_OFFSET, switch_mm.DBE_SWITCH_SWITCH_CONFIG_NUM_STREAMS_WIDTH, self.regWidth)
    self.numPorts = min(self.maxNumPorts, self.configuredPorts)

    # Resize the list now that the real number of ports is known
    self.ingPorts = [None] * self.numPorts
    self.egrPorts = [None] * self.numPorts

    # Establish complex data types now that we know which types to use
    for ip in range(self.numPorts):
      if(self.ingAllowed[ip]==1):
        self.ingPorts[ip] = SwitchIngressPort(switch_mm.ADDR_DBE_SWITCH_ING_PORTS + (ip * switch_mm.DBE_SWITCH_ING_PORTS_0_ING_PORT_SIZE) , self.write, self.read, ip, self.numStreams)
      else:
        # Replace the port with a copy of the class that doesn't interact with hardware
        self.debugMsg(f"Ingress from {ip} is disabled in the FPGA; replacing DBE Switch Ingress Port {ip} with null version that doesn't interact with the FPGA")
        self.ingPorts[ip] = EmptySwitchIngressPort(switch_mm.ADDR_DBE_SWITCH_ING_PORTS + (ip * switch_mm.DBE_SWITCH_ING_PORTS_0_ING_PORT_SIZE) , self.write, self.read, ip, self.numStreams)

    for ep in range(self.numPorts):
      if(self.egrAllowed[ep]==1):
        self.egrPorts[ep] = SwitchEgressPort(switch_mm.ADDR_DBE_SWITCH_EGR_PORTS + (ep * switch_mm.DBE_SWITCH_EGR_PORTS_0_EGR_PORT_SIZE) , self.write, self.read, ep)
      else:
        # Replace the port with a copy of the class that doesn't interact with hardware
        self.debugMsg(f"Egress from {ep} is disabled in the FPGA; replacing DBE Switch Egress Port {ep} with null version that doesn't interact with the FPGA")
        self.egrPorts[ep] = EmptySwitchEgressPort(switch_mm.ADDR_DBE_SWITCH_EGR_PORTS + (ep * switch_mm.DBE_SWITCH_EGR_PORTS_0_EGR_PORT_SIZE) , self.write, self.read, ep)

  ################################
  # Config of entire Switch
  ################################
  # This function updates all config associated with the switch including ingress ports, LU entries, and egress ports
  def configAll(self, switchConfig:SwitchConfig):
    if(len(switchConfig.ingPortConfigs)>self.numPorts):
      raise Exception(f"Provided SwitchConfig contained config for {len(switchConfig.ingPortConfigs)} ingress ports but the DBE Switch only has {self.numPorts} ingress ports.")

    if(len(switchConfig.egrPortConfigs)>self.numPorts):
      raise Exception(f"Provided SwitchConfig contained config for {len(switchConfig.egrPortConfigs)} egress ports but the DBE Switch only has {self.numPorts} egress ports.")

    for ingPort in switchConfig.ingPortConfigs:
      if(len(ingPort.luEntries)>self.numStreams):
        raise Exception(f"Provided SwitchIngressPortConfig contained config for {len(ingPort.luEntries)} LU entries but the DBE Switch only allows up to {self.numStreams} LU entries per Ingress Port.")

    # Configure Ingress Ports
    for ingPortConfig in switchConfig.ingPortConfigs:
      if(self.ingAllowed[ingPortConfig.ingPortId]==1):
        self.debugMsg(f"Starting config of Ingress Port {ingPortConfig.ingPortId} with the following config:")
        self.debugMsg(f"{str(ingPortConfig)}")
        self.ingPorts[ingPortConfig.ingPortId].configAll(ingPortConfig)
      else:
        self.debugMsg(f"Skipping config of Ingress Port {ingPortConfig.ingPortId} which has ingress disabled in HW.")

  # Samples stats for all configured ports
  def updatePortStats(self):
    for ip in range(self.numPorts):
      self.ingPorts[ip].portStats.updatePortStats()

    for ep in range(self.numPorts):
      self.egrPorts[ep].portStats.updatePortStats()

  # clears stats for all configured ports
  def clearPortStats(self):
    for ip in range(self.numPorts):
      self.ingPorts[ip].portStats.clearPortStats()

    for ep in range(self.numPorts):
      self.egrPorts[ep].portStats.clearPortStats()

  # Returns a string containing the post recently acquired port stats.
  # If ingPortId is left blank, port stats for all ingress ports are provided.
  # Calls updatePortStats() before calling this function to refresh stats
  def getIngPortStatsInfo(self, ingPortId:int=None, refresh:bool=True)->str:
    if refresh: self.updatePortStats()
    portStatsStr = ""
    if(ingPortId==None):
      for ip in range(self.numPorts):
        portStatsStr += f"Ingress Port {ip}\n"
        # Filter out Simplified version which return None for all functions
        if(self.ingAllowed[ip]==0):
          portStatsStr += "(Ingress disabled in HW)\n"
        portStatsStr += self.ingPorts[ip].portStats.getPortStatsInfo()
    else:
      portStatsStr += f"Ingress Port {ingPortId}\n"
        # Filter out Simplified version which return None for all functions
      if(self.ingAllowed[ingPortId]==0):
        portStatsStr += "(Ingress disabled in HW)\n"
      portStatsStr += self.ingPorts[ingPortId].portStats.getPortStatsInfo()

    return portStatsStr

  # Returns a string containing port stats.
  # If egrPortId is left blank, port stats for all egress ports are provided
  # Calls updatePortStats() before calling this function to refresh stats
  def getEgrPortStatsInfo(self, egrPortId:int=None, refresh:bool=True)->str:
    if refresh: self.updatePortStats()
    portStatsStr = ""
    if(egrPortId==None):
      for ep in range(self.numPorts):
        portStatsStr += f"Egress Port {ep}\n"
        if(self.egrAllowed[ep]==0):
          portStatsStr += "(Egress disabled in HW)\n"
        portStatsStr += self.egrPorts[ep].portStats.getPortStatsInfo()
    else:
      portStatsStr += f"Egress Port {egrPortId}\n"
      # Filter out Simplified version which return None for all functions
      if(self.egrAllowed[egrPortId]==0):
        portStatsStr += "(Egress disabled in HW)\n"
      portStatsStr += self.egrPorts[egrPortId].portStats.getPortStatsInfo()

    return portStatsStr

# Unimplemented version of Switch which throws an exception when attempting to use any public-facing API of the Switch class
@preempted_by_exception
class NullSwitch(Switch):
  def __init__(self, switchAddrOffset, fpgaWrFunction, fpgaRdFunction):
    switchAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_SIZE,2))
    # Override functions inherited by Core via Switch with those of NullCore
    NullCore.__init__(self, switchAddrOffset, switchAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    self.maxNumPorts = 4

    # Create some default to establish the variable but init them from reg reads
    # This this after Core.__init__(...) to inherit read/write functions
    self.configuredPorts = 0
    self.numPorts = 0
    self.ingAllowed = []
    self.egrAllowed = []
    self.hairpinAllowed = []
    self.numStreams = 0

    self.ingPorts = [None] * self.maxNumPorts
    self.egrPorts = [None] * self.maxNumPorts