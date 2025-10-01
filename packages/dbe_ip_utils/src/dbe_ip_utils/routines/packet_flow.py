################################################################################
# NRAO ngVLA
################################################################################
# High-level functions that coordinate DBE blocks to enable packet flow
# functionality above the hardware abstraction layer.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
import math
from dbe_ip_utils.fpgas.dbe_fpga import DbeFpga
from dbe_ip_utils.cores.output_packetizer import *
from dbe_ip_utils.cores.switch import *

# Pre-defined output packetizer internal client config for fine-tuning packet generation parameters.
# This function returns 2 configurations for each of the internal clients (same config for each).
# Only discrete rates are achievable by each stream; an arbitrary stream rate or aggregrate rate
# will notebe achievable. Instead, this function provides options for how a suitable config can be
# achieved via roundMode. Reports actual stream/agg rate for the respective modes of requesting a config.
def getAdvancedOutputPacketizerInternalClientConfig(numStreams:int,
                                                    pktSize:int,
                                                    roundMode:str, # floor, ceil, round
                                                    streamRateGbps:float=None,
                                                    aggRateGbps:float=None)->tuple[list[OutputPacketizerInternalClientConfig,OutputPacketizerInternalClientConfig],float]:
  if(streamRateGbps==None and aggRateGbps==None):
    raise Exception("To use advanced configuration, specify either the rate each stream should achieve OR the aggregate rate of all streams")
  elif(streamRateGbps!=None and aggRateGbps!=None):
    raise Exception("To use advanced configuration, specify either the rate each stream should achieve OR the aggregate rate of all streams")
  
  if(roundMode.lower()!="floor" and
     roundMode.lower()!="ceil" and
     roundMode.lower()!="round"):
    raise Exception("To use advanced configuration, specify the rounding mode as \"floor\", \"ceil\", or \"round\"")

  # Find max achievable stream rate for error checking
  clkRate = 415.078125E6 # clocks per second
  maxStreamRateGbps = pktSize*8/32*clkRate/1E9

  # Find max achievable bus rate for error checking
  segSizeBytes = 64
  busRateGbps = clkRate * 1024
  segsUsed = math.ceil(pktSize / segSizeBytes)
  efficiency = float(pktSize / (segsUsed*segSizeBytes))
  maxBusRateForPktSize = busRateGbps * efficiency

  # Initialize the internal client configs
  internalClientConfigs = []
  internalClientConfigs.append(OutputPacketizerInternalClientConfig(clientId=0))
  internalClientConfigs.append(OutputPacketizerInternalClientConfig(clientId=1))
  
  if(streamRateGbps!=None):
    internalStreamRateGbps = streamRateGbps
  else: # aggRateGbps!=None
    internalStreamRateGbps = aggRateGbps/numStreams

  if(internalStreamRateGbps>maxStreamRateGbps):
    raise Exception(f"Requested each stream produce {internalStreamRateGbps} Gbps but maximum possible stream rate for {pktSize}-byte packets is {maxStreamRateGbps} Gbps")

  if(numStreams*internalStreamRateGbps>maxBusRateForPktSize):
    raise Exception(f"Requested an aggregate of {numStreams*internalStreamRateGbps} Gbps but maximum possible rate for {pktSize}-byte packets on bus is {maxBusRateForPktSize} Gbps")

  pktsPerSecondTarget = internalStreamRateGbps*1E9/pktSize/8

  # Need to find length of queue update cycle to allow for target pps
  # Each stream generates one packet per round of 32 streams * length of each queue update cycles
  pktsPerClockTarget = pktsPerSecondTarget / clkRate
  clocksPerPktTarget = 1/pktsPerClockTarget

  # Make the queue update length an integer
  if(roundMode.lower=="floor"):
    queueUpdateCycles = math.floor(clocksPerPktTarget / 32)
  elif(roundMode.lower=="ceil"):
    queueUpdateCycles = math.ceil(clocksPerPktTarget / 32)
  else:
    queueUpdateCycles = round(clocksPerPktTarget / 32)

  if(queueUpdateCycles<1):
    raise Exception("Requested config requires a queue update length less than 1 clock.")

  internalClientConfigs[0].genMode = 0
  internalClientConfigs[0].genNumStreams = 32
  internalClientConfigs[0].genStartStreamId = 0
  internalClientConfigs[0].genLimit = 0
  internalClientConfigs[0].queueUpdateCycles = queueUpdateCycles
  internalClientConfigs[0].queueUpdateBytes = pktSize
  
  internalClientConfigs[1].genMode = 0
  internalClientConfigs[1].genNumStreams = 32
  internalClientConfigs[1].genStartStreamId = 32
  internalClientConfigs[1].genLimit = 0
  internalClientConfigs[1].queueUpdateCycles = queueUpdateCycles
  internalClientConfigs[1].queueUpdateBytes = pktSize

  genStreamRateGbps = pktSize * 8 / (queueUpdateCycles * 32) * clkRate / 1E9

  if(streamRateGbps!=None):
    return (internalClientConfigs, genStreamRateGbps)
  else: # aggRateGbps!=None
    return (internalClientConfigs, numStreams * genStreamRateGbps)

# Pre-defined output packetizer generator config that matches the real DBE application
# Each output packetizer attempts to forward traffic to the Ethernet MAC port with matching port ID
# I.e. Output Packetizer 0 --> Eth MAC 0
#      Output Packetizer 1 --> Eth MAC 1
def getDbeOutputPacketizerConfig(dbe:DbeFpga, outputPacketizerId:int, numGenStreams:int, packetSize:int)->OutputPacketizerConfig:
    if(outputPacketizerId not in range(len(dbe.outputPacketizer))):
        raise Exception(f"DBE FPGA currently implements {len(dbe.outputPacketizer)} Output Packetizers; Output Packetizer with outputPacketizerId={outputPacketizerId} currently unsupported.")

    basicGenConfig = OutputPacketizerConfig()
    ###########################################
    # Basic Output Packetizer 0 Config
    ###########################################

    # Initialize the config structure
    for egressPort in range(DbeFpga.C_NUM_ETH_MACS):
        basicGenConfig.addEgressPortConfig(OutputPacketizerEgressPortConfig())

        # Populate egress port config
        basicGenConfig.egressPortConfigs[egressPort].portId           = egressPort
        basicGenConfig.egressPortConfigs[egressPort].macDa            = int(f"0x7E012345678{egressPort}",16)
        basicGenConfig.egressPortConfigs[egressPort].macSa            = int(f"0x7E9ABCDEF10{egressPort}",16)
        basicGenConfig.egressPortConfigs[egressPort].numVlans         = egressPort
        basicGenConfig.egressPortConfigs[egressPort].vlan1.tpid       = 0x8100
        basicGenConfig.egressPortConfigs[egressPort].vlan1.pbit       = 7
        basicGenConfig.egressPortConfigs[egressPort].vlan1.dei        = 0
        basicGenConfig.egressPortConfigs[egressPort].vlan1.vid        = int(f"0x10{egressPort}",16)
        basicGenConfig.egressPortConfigs[egressPort].vlan2.tpid       = 0x0
        basicGenConfig.egressPortConfigs[egressPort].vlan2.pbit       = 0
        basicGenConfig.egressPortConfigs[egressPort].vlan2.dei        = 0
        basicGenConfig.egressPortConfigs[egressPort].vlan2.vid        = 0x0
        basicGenConfig.egressPortConfigs[egressPort].etype            = 0x0800 # IPv4
        basicGenConfig.egressPortConfigs[egressPort].dscp             = 0
        basicGenConfig.egressPortConfigs[egressPort].ipv4Sa.ipAddrStr = f"192.168.1.{outputPacketizerId}"
        basicGenConfig.egressPortConfigs[egressPort].udpDp            = 0
        basicGenConfig.egressPortConfigs[egressPort].udpSp            = 0
        basicGenConfig.egressPortConfigs[egressPort].txRate           = 0

    # Initialize the config structure
    for stream in range(dbe.outputPacketizer[outputPacketizerId].numStreams):
        basicGenConfig.addStreamConfig(OutputPacketizerStreamConfig())
        # Populate stream config
        if(stream<numGenStreams):
            # Part of the requested number of streams
            basicGenConfig.streamConfigs[stream].streamValid          = 1
            basicGenConfig.streamConfigs[stream].streamId             = stream
            basicGenConfig.streamConfigs[stream].ipv4Da.ipAddrStr     = f"192.168.1.{(outputPacketizerId + 1) % DbeFpga.C_NUM_ETH_MACS}"
            basicGenConfig.streamConfigs[stream].udpDp                = 0
            basicGenConfig.streamConfigs[stream].udpSp                = 0
            basicGenConfig.streamConfigs[stream].pktSize              = packetSize
            basicGenConfig.streamConfigs[stream].txRate               = 0
            basicGenConfig.streamConfigs[stream].egrPortId            = (outputPacketizerId + 1) % DbeFpga.C_NUM_ETH_MACS
            basicGenConfig.streamConfigs[stream].broadcast            = 0
            basicGenConfig.streamConfigs[stream].snoop                = 0
        else:
            # Zero out the stream config
            basicGenConfig.streamConfigs[stream].streamValid          = 0
            basicGenConfig.streamConfigs[stream].streamId             = stream
            basicGenConfig.streamConfigs[stream].ipv4Da.ipAddrStr     = f"0.0.0.0"
            basicGenConfig.streamConfigs[stream].udpDp                = 0
            basicGenConfig.streamConfigs[stream].udpSp                = 0
            basicGenConfig.streamConfigs[stream].pktSize              = 0
            basicGenConfig.streamConfigs[stream].txRate               = 0
            basicGenConfig.streamConfigs[stream].egrPortId            = 0
            basicGenConfig.streamConfigs[stream].broadcast            = 0
            basicGenConfig.streamConfigs[stream].snoop                = 0

    # Initialize the scheduler config
    basicGenConfig.addSchedConfig(OutputPacketizerSchedConfig())
    basicGenConfig.schedConfig.schedGenMode = 0 # Packet-based Limits
    basicGenConfig.schedConfig.schedGenLimit = 0 # Number of packets to generate

    # Initialize the internal client configs
    basicGenConfig.addInternalClientConfig(OutputPacketizerInternalClientConfig(clientId=0))
    basicGenConfig.internalClientConfigs[0].genMode = 0
    basicGenConfig.internalClientConfigs[0].genNumStreams = 32
    basicGenConfig.internalClientConfigs[0].genStartStreamId = 0
    basicGenConfig.internalClientConfigs[0].genLimit = 0
    basicGenConfig.internalClientConfigs[0].queueUpdateCycles = 17
    basicGenConfig.internalClientConfigs[0].queueUpdateBytes = 1008
    
    basicGenConfig.addInternalClientConfig(OutputPacketizerInternalClientConfig(clientId=1))
    basicGenConfig.internalClientConfigs[1].genMode = 0
    basicGenConfig.internalClientConfigs[1].genNumStreams = 32
    basicGenConfig.internalClientConfigs[1].genStartStreamId = 32
    basicGenConfig.internalClientConfigs[1].genLimit = 0
    basicGenConfig.internalClientConfigs[1].queueUpdateCycles = 17
    basicGenConfig.internalClientConfigs[1].queueUpdateBytes = 1008

    return basicGenConfig

# Pre-defined switch config that matches the real DBE application
# Port 0 (Eth MAC 0)           --> X Not Configured (to prevent amplication of traffic via external connection to Eth MAC 1)
# Port 1 (Eth MAC 1)           --> X Not Configured (to prevent amplication of traffic via external connection to Eth MAC 0)
# Port 2 (Output Packetizer 0) --> Port 0 (Eth MAC 0)
# Port 3 (Output Packetizer 1) --> Port 1 (Eth MAC 1)
def getDbeSwitchConfig(dbe:DbeFpga, numSwitchStreams:int)->OutputPacketizerConfig:
    ###########################################
    # Basic Switch Config
    ###########################################
    basicSwitchConfig = SwitchConfig()
  
    ###################################
    # Port 0 (Eth MAC 0)
    ###################################
    ingPortIndex = 0
    ingPortId = 0
    basicSwitchConfig.addIngressPortConfig(SwitchIngressPortConfig())
    # Populate the Ingress Port config
    basicSwitchConfig.ingPortConfigs[ingPortIndex].ingPortId = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luMode = 0 # 0 = Ingress Port-based lookups
  
    # Populate an entry for the corresponding Ingress Port (only 1 entry needed)
    basicSwitchConfig.ingPortConfigs[ingPortIndex].addLookupEntry(SwitchLookupEntry())
    # Mirror generator config for now
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].valid     = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].entryId   = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].egrPortId = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].broadcast = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].snoop     = 0

    ###################################
    # Port 1 (Eth MAC 1)
    ###################################
    ingPortIndex += 1
    ingPortId = 1
    basicSwitchConfig.addIngressPortConfig(SwitchIngressPortConfig())
    # Populate the Ingress Port config
    basicSwitchConfig.ingPortConfigs[ingPortIndex].ingPortId = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luMode = 0 # 0 = Ingress Port-based lookups
  
    # Populate an entry for the corresponding Ingress Port (only 1 entry needed)
    basicSwitchConfig.ingPortConfigs[ingPortIndex].addLookupEntry(SwitchLookupEntry())
    # Mirror generator config for now
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].valid     = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].entryId   = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].egrPortId = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].broadcast = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].snoop     = 0

    ###################################
    # Port 2 (Output Packetizer 0)
    ###################################
    ingPortIndex +=1 
    ingPortId = 2
    basicSwitchConfig.addIngressPortConfig(SwitchIngressPortConfig())
    # Populate the Ingress Port config
    basicSwitchConfig.ingPortConfigs[ingPortIndex].ingPortId = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luMode = 1 # 1 = StreamID-based lookups
  
    # Populate an entry for each stream configured in the basic generator config
    for index in range(dbe.switch.numStreams):
        basicSwitchConfig.ingPortConfigs[ingPortIndex].addLookupEntry(SwitchLookupEntry())
        if(index<numSwitchStreams):
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].valid     = 1
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].entryId   = index
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].egrPortId = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].broadcast = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].snoop     = 0
        else:
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].valid     = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].entryId   = index
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].egrPortId = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].broadcast = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].snoop     = 0

    ###################################
    # Port 3 (Output Packetizer 1)
    ###################################
    ingPortIndex +=1 
    ingPortId = 3
    basicSwitchConfig.addIngressPortConfig(SwitchIngressPortConfig())
    # Populate the Ingress Port config
    basicSwitchConfig.ingPortConfigs[ingPortIndex].ingPortId = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luMode = 1 # 1 = StreamID-based lookups
  
    # Populate an entry for each stream configured in the basic generator config
    for index in range(dbe.switch.numStreams):
        basicSwitchConfig.ingPortConfigs[ingPortIndex].addLookupEntry(SwitchLookupEntry())
        if(index<numSwitchStreams):
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].valid     = 1
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].entryId   = index
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].egrPortId = 1
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].broadcast = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].snoop     = 0
        else:
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].valid     = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].entryId   = index
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].egrPortId = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].broadcast = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].snoop     = 0

    return basicSwitchConfig

def enablePacketFlow(dbe:DbeFpga, numStreams:int, packetSize:int):
  # Configure the output packetizers
  for pktizerId in range(len(dbe.outputPacketizer)):
    dbeOutputPacketizerConfig = getDbeOutputPacketizerConfig(dbe, pktizerId, numStreams, packetSize)
    dbe.outputPacketizer[pktizerId].configAll(dbeOutputPacketizerConfig)

  # Configure the switch
  dbeSwitchConfig = getDbeSwitchConfig(dbe, numStreams)
  dbe.switch.configAll(dbeSwitchConfig)
  
  # Clear all stats counters before starting the generators
  dbe.switch.clearPortStats()

  # Start each output packetizer
  failedPktizerStarts = []
  for pktizerId in range(len(dbe.outputPacketizer)):
    dbe.outputPacketizer[pktizerId].enableAll()
    pktizerRunning = dbe.outputPacketizer[pktizerId].areAllRunning()
    if(not pktizerRunning):
      failedPktizerStarts.append(pktizerId)

  if(len(failedPktizerStarts)>0):
    raise Exception(f"DBE Output Packtizer(s) {failedPktizerStarts} failed to start.")

def disablePacketFlow(dbe:DbeFpga):
  # Stop each output packetizer
  failedPktizerStops = []
  for pktizerId in range(len(dbe.outputPacketizer)):
    dbe.outputPacketizer[pktizerId].disableAll()
    pktizerRunning = dbe.outputPacketizer[pktizerId].areAnyRunning()
    if(pktizerRunning):
      failedPktizerStops.append(pktizerId)

  if(len(failedPktizerStops)>0):
    raise Exception(f"DBE Output Packtizer(s) {failedPktizerStops} failed to stop.")

  # Reconfigure the output packetizers to revoke the stream configurations
  for pktizerId in range(len(dbe.outputPacketizer)):
    dbeOutputPacketizerConfig = getDbeOutputPacketizerConfig(dbe, pktizerId, numStreams=0, packetSize=0)
    dbe.outputPacketizer[pktizerId].configAll(dbeOutputPacketizerConfig)

  # Reconfigure the switch to revoke the stream configurations
  dbeSwitchConfig = getDbeSwitchConfig(dbe, numStreams=0)
  dbe.switch.configAll(dbeSwitchConfig)