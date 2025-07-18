##################################################################################
# Various classes and functions for managing Ethernet in cocotb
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
class LookupEntry:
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
class IngressPortConfig:
  def __init__(self):
    self.ingPortId = 0
    self.luMode    = 0
    self.luEntries = []

  def addLookupEntry(self, lookupEntry:LookupEntry):
    self.luEntries.append(lookupEntry)

  def __str__(self):
    ingPortConfigStr = "LookupConfig instance\n"
    ingPortConfigStr += f"self.ingPortId = {self.ingPortId}\n"
    ingPortConfigStr += f"self.luMode    = {self.luMode}\n"
    for entry in self.luEntries:
      ingPortConfigStr += str(entry)
    return ingPortConfigStr

# Container class for the DBE Switch Egress Port Config
class EgressPortConfig:
  def __init__(self):
    pass

class SwitchConfig:
  def __init__(self):
    self.ingPortConfigs = []
    self.egrPortConfigs = []

  def addIngressPortConfig(self, ingPortConfig:IngressPortConfig):
    self.ingPortConfigs.append(ingPortConfig)

  def addEngressPortConfig(self, egrPortConfig:EgressPortConfig):
    self.egrPortConfigs.append(egrPortConfig)

class Switch(Core):
  def __init__(self, switchAddrOffset, fpgaWrFunction, fpgaRdFunction, numIngPorts:int, numEgrPorts:int, numStreams:int, analyzerPortId:int):
    switchAddrBits = math.ceil(math.log(switch_mm.DBE_OUTPUT_PACKETIZER_SIZE,2))
    Core.__init__(self, switchAddrOffset, switchAddrBits, fpgaWrFunction, fpgaRdFunction, regWidth=32)

    self.numIngPorts = numIngPorts
    self.numEgrPorts = numEgrPorts
    self.numStreams = numStreams
    self.analyzerPortId = analyzerPortId
    self.ingPortAddrOffset = switch_mm.ADDR_DBE_SWITCH_ING_PORTS_1 - switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0
    self.ingPortLuAddrOffset = switch_mm.LU_CONFIG_LU_TBL_ENTRIES_SIZE
    self.luEntryConfigAddrOffset  = switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_1 - switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0

  ################################
  # Config of LU Table Entries
  ################################
  def getLuConfigAddrOffset(self, ingPort:int, entryId:int)->int:
    return (self.ingPortLuAddrOffset * ingPort) + (self.luEntryConfigAddrOffset * entryId)

  def configLookupEntry(self, ingPort:int, entryId:int, egressPort:int, broadcast:bool, snoop:bool):
    luEntry = 0
    luEntry = regCompile(luEntry, egressPort, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_WIDTH, self.regWidth)

    if(broadcast):
      self.debugMsg(f"DBE Switch Ingress Port {ingPort} Lookup Entry {entryId} using broadcast instead of egressPort={egressPort} config.")
      luEntry = regCompile(luEntry, 1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_WIDTH, self.regWidth)
    else:
      luEntry = regCompile(luEntry, 0, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_BROADCAST_WIDTH, self.regWidth)

    if(snoop):
      self.debugMsg(f"DBE Switch Ingress Port {ingPort} Lookup Entry {entryId} snooping in addition to egressPort={egressPort} config.")
      luEntry = regCompile(luEntry, 1, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_WIDTH, self.regWidth)
    else:
      luEntry = regCompile(luEntry, 0, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_SNOOP_WIDTH, self.regWidth)

    self.readModifyWrite(self.getLuConfigAddrOffset(ingPort, entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, luEntry, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_EGR_PORT_OFFSET, 10)

  def configLookupEntryValid(self, ingPort:int, entryId:int, entryValid:bool):
    self.readModifyWrite(self.getLuConfigAddrOffset(ingPort, entryId) + switch_mm.ADDR_LU_CONFIG_LU_TBL_ENTRIES_0, entryValid, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_OFFSET, switch_mm.LU_CONFIG_LU_TBL_ENTRIES_0_LU_VALID_WIDTH)

  ################################
  # Config of Ingress Ports
  ################################
  def getIngPortAddrOffset(self, ingPort:int)->int:
    return (self.ingPortAddrOffset * ingPort)

  def configLookupMode(self, ingPort:int, lookupMode:int):
    self.write(self.getIngPortAddrOffset(ingPort) + switch_mm.ADDR_DBE_SWITCH_ING_PORTS_0_CLASS_CON, lookupMode)

  def configIngressPort(self, ingPortConfig:IngressPortConfig):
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
        raise Exception(f"Provided IngressPortConfig contained config for {len(ingPort.luEntries)} LU entries but the DBE Switch only allows up to {self.numStreams} LU entries per Ingress Port.")

    # Configure Ingress Ports
    for ingPort in config.ingPortConfigs:
      self.debugMsg(f"Starting config of Ingress Port {ingPort.ingPortId} with the following config:")
      self.debugMsg(f"{str(ingPort)}")
      self.configIngressPort(ingPort)

      for luEntry in ingPort.luEntries:
        self.configLookupEntry(ingPort.ingPortId, luEntry.entryId, luEntry.egrPortId, luEntry.broadcast, luEntry.snoop)
        self.configLookupEntryValid(ingPort.ingPortId, luEntry.entryId, luEntry.valid)