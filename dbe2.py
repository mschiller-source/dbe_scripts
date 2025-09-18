################################################################################
# NRAO ngVLA
################################################################################
# DBE Interface Utility
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
#!/usr/bin/env python
import sys, argparse
from dbe_ip_utils.driver_utils.object_logging import LoggedObjectManager, LoggedObject
from dbe_ip_utils.driver_utils.console_formatting import ConsoleFormatter
from dbe_ip_utils.sessions.mmap_session import MMapSession
from dbe_ip_utils.fpgas.dbe_fpga import DbeFpga
from dbe_ip_utils.cores.output_packetizer import *
from dbe_ip_utils.cores.switch import *
import logging

C_NUM_ETH_MACS = 2
C_MAX_NUM_STREAMS = 64
C_NUM_GENS = 1
C_NUM_SWITCH_PORTS = 4

# Most information about the generator is fixed and doesn't need to change
# iteration by iteration when testing. Keep that information static for the time being.
# However, it IS convenient to control the number of streams to generate
# since this controls the source rate of packet generation.
# Also, multiple DBE commands need to reference the output packetizer configuration.
def getBasicGenConfig(genId:int, numGenStreams:int)->OutputPacketizerConfig:
    basicGenConfig = OutputPacketizerConfig()
    if(genId==0):
        ###########################################
        # Basic Output Packetizer 0 Config
        ###########################################

        # Initialize the config structure
        for egressPort in range(C_NUM_ETH_MACS):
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
            basicGenConfig.egressPortConfigs[egressPort].ipv4Sa.ipAddrStr = f"192.168.1.{egressPort}"
            basicGenConfig.egressPortConfigs[egressPort].udpDp            = 0
            basicGenConfig.egressPortConfigs[egressPort].udpSp            = 0
            basicGenConfig.egressPortConfigs[egressPort].txRate           = 0

        # Initialize the config structure
        for stream in range(C_MAX_NUM_STREAMS):
            basicGenConfig.addStreamConfig(OutputPacketizerStreamConfig())
            # Populate stream config
            if(stream<numGenStreams):
                # Part of the requested number of streams
                basicGenConfig.streamConfigs[stream].streamValid          = 1
                basicGenConfig.streamConfigs[stream].streamId             = stream
                basicGenConfig.streamConfigs[stream].ipv4Da.ipAddrStr     = f"192.168.2.{stream}"
                basicGenConfig.streamConfigs[stream].udpDp                = 0
                basicGenConfig.streamConfigs[stream].udpSp                = 0
                basicGenConfig.streamConfigs[stream].pktSize              = 2000 + 10 * stream
                basicGenConfig.streamConfigs[stream].txRate               = 0
                basicGenConfig.streamConfigs[stream].egrPortId            = stream % C_NUM_ETH_MACS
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

        # Initialize the generation config
        basicGenConfig.addGenConfig(OutputPacketizerGenConfig(numInternalClients=2))
        basicGenConfig.genConfig.internalClientConfigs[0].genMode = 0
        basicGenConfig.genConfig.internalClientConfigs[0].genNumStreams = 32
        basicGenConfig.genConfig.internalClientConfigs[0].genStartStreamId = 0
        basicGenConfig.genConfig.internalClientConfigs[0].genLimit = 0
        basicGenConfig.genConfig.internalClientConfigs[0].queueUpdateCycles = 17
        basicGenConfig.genConfig.internalClientConfigs[0].queueUpdateBytes = 1008
        
        basicGenConfig.genConfig.internalClientConfigs[1].genMode = 0
        basicGenConfig.genConfig.internalClientConfigs[1].genNumStreams = 32
        basicGenConfig.genConfig.internalClientConfigs[1].genStartStreamId = 32
        basicGenConfig.genConfig.internalClientConfigs[1].genLimit = 0
        basicGenConfig.genConfig.internalClientConfigs[1].queueUpdateCycles = 17
        basicGenConfig.genConfig.internalClientConfigs[1].queueUpdateBytes = 1008
        
        basicGenConfig.genConfig.schedGenMode = 0 # Packet-based Limits
        basicGenConfig.genConfig.schedGenLimit = 0 # Number of packets to generate
    else:
        raise Exception(f"DBE FPGA currently only implements {len(dbe.outputPacketizer)} Output packetizer; Output Packetizer with genId={genId} currently unsupported.")

    return basicGenConfig

# Most information about is fixed and doesn't need to change iteration by iteration when testing.
# Keep that information static for the time being. However, it IS convenient to control the
# number of streams to generate since the output packetizers dynamically generate their streams.
# Also, multiple DBE commands need to reference the switch configuration.
def getBasicSwitchConfig(numSwitchStreams:int)->OutputPacketizerConfig:
    ###########################################
    # Basic Switch Config
    ###########################################
    # All streams of Ingress Port 2 (Generator)              --> Egress  Port 3 (internal loopback port) ---|
    #                                                                                                       | (physically looped-back in dbe_proto_top)
    #           |--- Egress  Port 0 (Eth Mac 0 transmission) <-- Ingress Port 3 (internal loopback port) <--|
    # (MAC LB)  |
    #           |--> Ingress Port 0 (Eth MAC 0 reception)    --> Ingress Port 1 (Eth MAC 0 transmission) --> (TX's on physical port)

    basicSwitchConfig = SwitchConfig()
  
    #############################
    # Ing Port 2 (Generator)
    # All streams of Ingress Port 2 (Generator) --> Egress Port 3 (internal loopback port)
    #############################
    ingPortIndex = 0
    ingPortId = 2
    basicSwitchConfig.addIngressPortConfig(SwitchIngressPortConfig())
    # Populate the Ingress Port config
    basicSwitchConfig.ingPortConfigs[ingPortIndex].ingPortId = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luMode = 1 # 1 = StreamID-based lookups
  
    # Populate an entry for each stream configured in the basic generator config
    for index in range(C_MAX_NUM_STREAMS):
        basicSwitchConfig.ingPortConfigs[ingPortIndex].addLookupEntry(SwitchLookupEntry())
        if(index<numSwitchStreams):
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].valid     = 1
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].entryId   = index
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].egrPortId = 3
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].broadcast = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].snoop     = 0
        else:
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].valid     = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].entryId   = index
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].egrPortId = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].broadcast = 0
            basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[index].snoop     = 0

    #############################
    # Ing Port 3 (Internal Loopback)
    # Ingress Port 3 (Internal Loopback) --> Egress Port 0 (Eth Mac 0 transmission)
    #############################
    ingPortIndex += 1
    ingPortId = 3
    basicSwitchConfig.addIngressPortConfig(SwitchIngressPortConfig())
    # Populate the Ingress Port config
    basicSwitchConfig.ingPortConfigs[ingPortIndex].ingPortId = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luMode = 0 # 0 = Ingress Port-based lookups
  
    # Populate an entry for the corresponding Ingress Port (only 1 entry needed)
    basicSwitchConfig.ingPortConfigs[ingPortIndex].addLookupEntry(SwitchLookupEntry())
    # Mirror generator config for now
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].valid     = 1
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].entryId   = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].egrPortId = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].broadcast = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].snoop     = 0
  
    #############################
    # Ing Port 0 (Eth MAC 0)
    # Ingress Port 0 (Eth Mac 0 reception) --> Egress Port 1 (Eth Mac 1 transmission)
    #############################
    ingPortIndex += 1
    ingPortId = 0
    basicSwitchConfig.addIngressPortConfig(SwitchIngressPortConfig())
    # Populate the Ingress Port config
    basicSwitchConfig.ingPortConfigs[ingPortIndex].ingPortId = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luMode = 0 # 0 = Ingress Port-based lookups
  
    # Populate an entry for the corresponding Ingress Port (only 1 entry needed)
    basicSwitchConfig.ingPortConfigs[ingPortIndex].addLookupEntry(SwitchLookupEntry())
    # Mirror generator config for now
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].valid     = 1
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].entryId   = ingPortId
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].egrPortId = 1
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].broadcast = 0
    basicSwitchConfig.ingPortConfigs[ingPortIndex].luEntries[0].snoop     = 0
    return basicSwitchConfig

if __name__=="__main__":
    
    ##############################
    # DBE FPGA Model
    ##############################
    # Session
    dbeAddrBits = 20
    dbeBaseAddr = 0xF9100000
    session = MMapSession("/dev/mem", dbeAddrBits, dbeBaseAddr)
    dbe = DbeFpga(session) # DbeFpga must be instantiated before LoggedObjectManager.enableDebugging(...) so the objects are registered first

    ##############################
    # argparse
    ##############################
    parser = argparse.ArgumentParser()
    # Misc. commands
    parser.add_argument("-v", "--version", action='store_true', help = "Print Versions")
    parser.add_argument("-r", "--release_reset", action='store_true', help = "Release Reset Versions")
    parser.add_argument("-c", "--clocks", type=int, choices=range(1, 5), help = "Verify Clock Outputs, parameter programs average time")
    # JESD commands
    parser.add_argument("-j", "--Enable_Jesd",nargs=3, help="Enables JESD, takes 3 positional parameters <jesd_port> <bit_rev> <sys_ref_pos>  where all three are integers")
    parser.add_argument("-s", "--Status_Jesd", nargs=2, help = "Print JESD Status, takes 2 positional parameters <jesd_port> <reset_status_regs> ")
    # Ethernet MAC commands
    parser.add_argument("--eth_mac_status", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Print Eth MAC Status")
    parser.add_argument("--eth_mac_loopback_enable", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Enables the loopback in the selected Ethernet MAC")
    parser.add_argument("--eth_mac_loopback_disable", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Disables the loopback in the selected Ethernet MAC")
    parser.add_argument("--eth_xcvrs_loopback_enable", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Enables the loopback in the XCVRs of the selected Ethernet MAC")
    parser.add_argument("--eth_xcvrs_loopback_disable", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Disables the loopback in the XCVRs of the selected Ethernet MAC")
    parser.add_argument("--eth_mac_tx_stats", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Prints TX counters for the selected Ethernet MAC")
    parser.add_argument("--eth_mac_rx_stats", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Prints RX counters for the selected Ethernet MAC")
    parser.add_argument("--eth_mac_clear_tx_stats", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Clears all TX counters for the selected Ethernet MAC")
    parser.add_argument("--eth_mac_clear_rx_stats", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Clears all RX counters for the selected Ethernet MAC")
    parser.add_argument("--eth_mac_clear_all_stats", type=int, choices=range(0,C_NUM_ETH_MACS), help = "Clears all TX and RX counters for the selected Ethernet MAC")
    parser.add_argument("--eth_mac_read", nargs=2, help="Read 32 bits from the selected Ethernet MAC address space using 2 positional parameters <macID> <0x[addrOffset]>")
    parser.add_argument("--eth_mac_write", nargs=3, help="Write 32 bits to the selected Ethernet MAC address space using 3 positional parameters <macID> <0x[addrOffset]> <0x[wrData]>")
    # DBE Output Packetizer commands
    parser.add_argument("--gen_basic_config", nargs=2, help = "Programs the selected DBE Output Packetizer with a pre-determined configuration; takes 2 positional parameters <genId> <numGenStreams which MUST be an even number>")
    parser.add_argument("--gen_enable", type=int, choices=range(0,C_NUM_GENS), help = "Enables packet generation in the selected DBE Output Packetizer")
    parser.add_argument("--gen_disable", type=int, choices=range(0,C_NUM_GENS), help = "Disables packet generation in the selected DBE Output Packetizer")
    # DBE switch commands
    parser.add_argument("--switch_basic_config", type=int, help = "Programs a pre-determined configuration for the DBE switch for a configurable <numStreams>")
    parser.add_argument("--switch_ing_stats", type=int, choices=range(0,C_NUM_SWITCH_PORTS), help = "Prints counters for the selected switch ingress port")
    parser.add_argument("--switch_egr_stats", type=int, choices=range(0,C_NUM_SWITCH_PORTS), help = "Prints counters for the selected switch ingress port")
    parser.add_argument("--switch_clear_ing_stats", type=int, choices=range(0,C_NUM_SWITCH_PORTS), help = "Clears all ingress stats for the selected switch ingress port")
    parser.add_argument("--switch_clear_egr_stats", type=int, choices=range(0,C_NUM_SWITCH_PORTS), help = "Clears all egress stats for the selected switch egress port")
    parser.add_argument("--switch_clear_all_stats", action='store_true', help = "Clears all stats for all ingress and egress ports")
    parser.add_argument("--switch_status", action='store_true', help = "Prints status for all ingress and egress ports")
    # High-level commands (wrappers for complex operations)
    parser.add_argument("--data_path_go", type=int, help = "Programs a pre-determined configuration for the entire data path and starts the packet generators for a configurable <numStreams>")
    parser.add_argument("--poll_data_path_stats", action='store_true', help = "Polls all relevant dat path stats")
    # Supplemental commands
    debugChoices = ["DEBUG_CALLS", "DEBUG_RDS_WRS", "DEBUG_MSGS", "ALL"]
    parser.add_argument("--debug", nargs="+", type=str, choices=debugChoices, help="Optionally run selected command(s) at specified level of debug enabled") 
    parser.add_argument("--live", nargs="?", type=int, help="Optionally run selected stats command(s) using live updates every <seconds>") 


    args = parser.parse_args()
    valid_arg=False

    # Create an empty list for stats functions
    # The list should contain tuples wherein the tuple contains:
    #   0: A function pointer
    #   1: A **kwargs-style dictionary of arguments for that function.
    statsFuncList = []

    # Implement args
    if args.debug!=None:
        logging.basicConfig(level=logging.INFO)
        for arg in args.debug:
            if(arg == "DEBUG_CALLS" or arg == "ALL"):
                # Two options for debugging:
                #   1. Enable debugging for all LoggedObjects which were automatically registered with the LoggedObjectManager:
                #
                #      LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_CALLS)       
                #
                #   2. Customize what gets debugged here by calling dbe.(any LoggedObject).enabledDebugging(LoggedObject.DEBUG_CALLS):
                # 
                #      Examples: 
                #        All function calls from perspective of a core:      dbe.version.enableDebugging(LoggedObject.DEBUG_CALLS)
                #        All function calls from perspective of the session: dbe.session.enableDebugging(LoggedObject.DEBUG_CALLS)
                LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_CALLS)
                pass

            if(arg == "DEBUG_RDS_WRS" or arg == "ALL"):
                # Two options for debugging:
                #   1. Enable debugging for all LoggedObjects which were automatically registered with the LoggedObjectManager:
                #
                #      LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_RDS_WRS)       
                #
                #   2. Customize what gets debugged here by calling dbe.(any LoggedObject).enabledDebugging(LoggedObject.DEBUG_RDS_WRS):
                # 
                #      Examples: 
                #        All function calls from perspective of a core:      dbe.version.enableDebugging(LoggedObject.DEBUG_RDS_WRS)
                #        All function calls from perspective of the session: dbe.session.enableDebugging(LoggedObject.DEBUG_RDS_WRS)
                LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_RDS_WRS)
                pass

            if(arg == "DEBUG_MSGS" or arg == "ALL"):
                # Two options for debugging:
                #   1. Enable debugging for all LoggedObjects which were automatically registered with the LoggedObjectManager:
                #
                #      LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_MSGS)       
                #
                #   2. Customize what gets debugged here by calling dbe.(any LoggedObject).enabledDebugging(LoggedObject.DEBUG_MSGS):
                # 
                #      Examples: 
                #        All function calls from perspective of a core:      dbe.version.enableDebugging(LoggedObject.DEBUG_MSGS)
                #        All function calls from perspective of the session: dbe.session.enableDebugging(LoggedObject.DEBUG_MSGS)
                LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_MSGS)
                pass
          

    if args.version:
        print(dbe.version.getAllInfo())
        valid_arg=True

    if args.release_reset:
        # Add resets as desired
        # Clock Checker
        resetSatus = dbe.clockChecker.axiResets.getAllResetStatus()
        print(f"Clock Checker Reset Status (pre-release): {resetSatus:#0{dbe.clockChecker.axiResets.regNibbles + 2}X}")
        dbe.clockChecker.axiResets.releaseAllResets()
        resetSatus = dbe.clockChecker.axiResets.getAllResetStatus()
        print(f"Clock Checker Reset Status (post-release): {resetSatus:#0{dbe.clockChecker.axiResets.regNibbles + 2}X}")
        # Eth MAC IP Adapter 0
        resetSatus = dbe.eth.ethMacIpAdapter[0].axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 0 Reset Status (pre-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter[0].axiResets.regNibbles + 2}X}")
        dbe.eth.ethMacIpAdapter[0].axiResets.releaseAllResets()
        resetSatus = dbe.eth.ethMacIpAdapter[0].axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 0 Reset Status (post-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter[0].axiResets.regNibbles + 2}X}")
        # Eth MAC IP Adapter 1
        resetSatus = dbe.eth.ethMacIpAdapter[1].axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 1 Reset Status (pre-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter[1].axiResets.regNibbles + 2}X}")
        dbe.eth.ethMacIpAdapter[1].axiResets.releaseAllResets()
        resetSatus = dbe.eth.ethMacIpAdapter[1].axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 1 Reset Status (post-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter[1].axiResets.regNibbles + 2}X}")
        valid_arg=True

    if args.clocks:
        sleeptime_in_seconds = int(args.clocks)
        print(dbe.clockChecker.getClockInfo(sleeptime_in_seconds))
        valid_arg=True

    if args.Enable_Jesd!=None:
        # Parse Enable_Jesd args
        jesdPort = int(args.Enable_Jesd[0])

        if jesdPort==0: # A
            # Start from the current config
            (sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl, enable) = dbe.jesdAController.getConfig()
            # Update the parameters specified in the command option
            bitRevCrc = int(args.Enable_Jesd[1])
            dataDelayFlag = int(args.Enable_Jesd[2])
            dbe.jesdAController.updateConfig(sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl)
            dbe.jesdAController.enable()
        else: # B
            # Start from the current config
            (sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl, enable) = dbe.jesdBController.getConfig()
            # Update the parameters specified in the command option
            bitRevCrc = int(args.Enable_Jesd[1])
            dataDelayFlag = int(args.Enable_Jesd[2])
            dbe.jesdBController.updateConfig(sysRefDelay, dataDelayFlag, bitRevCrc, bitRevCtrl)
            dbe.jesdBController.enable()
        valid_arg=True

    if args.Status_Jesd!=None:
        # Parse Status_Jesd args
        jesdPort = int(args.Enable_Jesd[0])
        clearError = int(args.Enable_Jesd[1])

        if jesdPort==0: # A
            print(dbe.jesdAController.getAllStatusInfo(clearError))
        else: # B
            print(dbe.jesdBController.getAllStatusInfo(clearError))
        valid_arg=True

    ##########################################################
    ##########################################################
    # Ethernet MAC args
    ##########################################################
    ##########################################################
    if (args.eth_mac_status!=None):
        macId = int(args.eth_mac_status)
        print(dbe.eth.ethMacIpAdapter[macId].getIpAdapterStatusInfo())
        print(f"Eth MAC {macId} Status")
        print(dbe.eth.ethMac[macId].getStatusInfo())
        try:
            dbe.eth.ethMac[macId].testScratchRegister()
            print("Successfully tested scratch register")
        except Exception as e:
            print(str(e))
        valid_arg=True

    if (args.eth_mac_loopback_enable!=None):
        macId = int(args.eth_mac_loopback_enable)
        dbe.eth.ethMac[macId].enableMacLoopback()
        valid_arg=True

    if (args.eth_mac_loopback_disable!=None):
        macId = int(args.eth_mac_loopback_disable)
        dbe.eth.ethMac[macId].disableMacLoopback()
        valid_arg=True

    if (args.eth_xcvrs_loopback_enable!=None):
        macId = int(args.eth_xcvrs_loopback_enable)
        if(macId!=0):
          raise Exception("Only macId 0 is support for loopbacks at present.")
        # Enable the MAC loopback for Eth MAC 0
        dbe.eth.ethMac[macId].applyRxSoftReset()
        for xcvrId in range(dbe.eth.numAttachedXcvrs[macId]):
          dbe.eth.ethXcvrs[macId][xcvrId].enableLoopback()
        dbe.eth.ethMac[macId].releaseRxSoftReset()
        valid_arg=True

    if (args.eth_xcvrs_loopback_disable!=None):
        macId = int(args.eth_xcvrs_loopback_disable)
        if(macId!=0):
          raise Exception("Only macId 0 is support for loopbacks at present.")
        # Enable the MAC loopback for Eth MAC 0
        dbe.eth.ethMac[macId].applyRxSoftReset()
        for xcvrId in range(dbe.eth.numAttachedXcvrs[macId]):
          dbe.eth.ethXcvrs[macId][xcvrId].disableLoopback()
        dbe.eth.ethMac[macId].releaseRxSoftReset()
        valid_arg=True

    if (args.eth_mac_tx_stats!=None):
        macId = int(args.eth_mac_tx_stats)
        statsFuncList.append((dbe.eth.ethMac[macId].getTxStatsInfo, {}))
        valid_arg=True

    if (args.eth_mac_rx_stats!=None):
        macId = int(args.eth_mac_rx_stats)
        statsFuncList.append((dbe.eth.ethMac[macId].getRxStatsInfo, {}))
        valid_arg=True

    if (args.eth_mac_clear_tx_stats!=None):
        macId = int(args.eth_mac_clear_tx_stats)
        dbe.eth.ethMac[macId].clearTxStats()
        print(f"Tx stats cleared for Ethernet MAC {macId}")
        valid_arg=True

    if (args.eth_mac_clear_rx_stats!=None):
        macId = int(args.eth_mac_clear_rx_stats)
        dbe.eth.ethMac[macId].clearRxStats()
        print(f"Rx stats cleared for Ethernet MAC {macId}")
        valid_arg=True

    if (args.eth_mac_clear_all_stats!=None):
        macId = int(args.eth_mac_clear_all_stats)
        dbe.eth.ethMac[macId].clearAllStats()
        print(f"All stats cleared for Ethernet MAC {macId}")
        valid_arg=True

    if (args.eth_mac_read!=None):
        macId = int(args.eth_mac_read[0])
        rdAddrOffset = int(args.eth_mac_read[1], 16)
        try:
            rdData = dbe.eth.ethMac[macId].read(rdAddrOffset)
            print(f"Eth Mac {macId} rd @ {rdAddrOffset:#06X} = {rdData:#010X}")
        except Exception as e:
            print(str(e))
        valid_arg=True

    if (args.eth_mac_write!=None):
        macId = int(args.eth_mac_write[0])
        wrAddrOffset = int(args.eth_mac_write[1], 16)
        wrData = int(args.eth_mac_write[2], 16)
        try:
            dbe.eth.ethMac[macId].write(wrAddrOffset, wrData)
            print(f"Eth Mac {macId} wr @ {wrAddrOffset:#06X} = {wrData:#010X}")
        except Exception as e:
            print(str(e))
        valid_arg=True

    ##########################################################
    ##########################################################
    # DBE Output Packetizer args
    ##########################################################
    ##########################################################

    if (args.gen_basic_config!=None):
        genId = int(args.gen_basic_config[0])
        numGenStreams = int(args.gen_basic_config[1])
        
        basicGenConfig = getBasicGenConfig(genId, numGenStreams)
        try:
            dbe.outputPacketizer[genId].configAll(basicGenConfig)
            print(f"Finished basic configuration of Output Packetizer {genId}")
        except IndexError:
            raise Exception(f"DBE FPGA currently only implements {len(dbe.outputPacketizer)} Output packetizer; Output Packetizer with genId={genId} currently unsupported.")
        except Exception as e:
            raise e
        valid_arg=True
          

    if (args.gen_enable!=None):
        genId = int(args.gen_enable)
        try:
            dbe.outputPacketizer[genId].enableAll()
            genRunning = dbe.outputPacketizer[genId].areAnyRunning()
            if(genRunning):
                print(f"Output packetizer {genId} is running.")
            else:
                raise Exception(f"Output packetizer {genId} did not start.")
        except IndexError:
            raise Exception(f"DBE FPGA currently only implements {len(dbe.outputPacketizer)} Output packetizer; Output Packetizer with genId={genId} currently unsupported.")
        except Exception as e:
            raise e
        valid_arg=True

    if (args.gen_disable!=None):
        genId = int(args.gen_disable)
        try:
            dbe.outputPacketizer[genId].disableAll()
            print(f"Output packetizer {genId} disabled")
            genRunning = dbe.outputPacketizer[genId].areAnyRunning()
            if(not genRunning):
                print(f"Output packetizer {genId} stopped.")
            else:
                raise Exception(f"Output packetizer {genId} did not stop.")
        except IndexError:
            raise Exception(f"DBE FPGA currently only implements {len(dbe.outputPacketizer)} Output packetizer; Output Packetizer with genId={genId} currently unsupported.")
        except Exception as e:
            raise e
        valid_arg=True

    ##########################################################
    ##########################################################
    # DBE Switch args
    ##########################################################
    ##########################################################

    if(args.switch_basic_config):
        numSwitchStreams = int(args.switch_basic_config)
        basicSwitchConfig = getBasicSwitchConfig(numSwitchStreams)
        dbe.switch.configAll(basicSwitchConfig)
        valid_arg=True

    if(args.switch_ing_stats!=None):
        ingPortId = int(args.switch_ing_stats)
        statsFuncList.append((dbe.switch.getIngPortStatsInfo, {"ingPortId": ingPortId}))
        valid_arg=True

    if(args.switch_egr_stats!=None):
        egrPortId = int(args.switch_egr_stats)
        statsFuncList.append((dbe.switch.getEgrPortStatsInfo, {"egrPortId": egrPortId}))
        valid_arg=True

    if (args.switch_clear_ing_stats!=None):
        ingPortId = int(args.switch_clear_ing_stats)
        try:
            dbe.switch.ingPorts[ingPortId].portStats.clearPortStats()
            print(f"Ingress stats cleared for switch ingress port {ingPortId}")
        except IndexError:
            raise Exception(f"The DBE Switch currently only implements {C_NUM_SWITCH_PORTS} ingress port(s); Switch ingress port with ingPortId={ingPortId} currently unsupported.")
        valid_arg=True

    if (args.switch_clear_egr_stats!=None):
        egrPortId = int(args.switch_clear_egr_stats)
        try:
            dbe.switch.egrPorts[egrPortId].portStats.clearPortStats()
            print(f"Egress stats cleared for switch egress port {egrPortId}")
        except IndexError:
            raise Exception(f"The DBE Switch currently only implements {C_NUM_SWITCH_PORTS} egress port(s); Switch egress port with egrPortId={egrPortId} currently unsupported.")
        except Exception as e:
            raise e
        valid_arg=True

    if (args.switch_clear_all_stats):
        dbe.switch.clearPortStats()
        print(f"All stats cleared for DBE Switch")
        valid_arg=True

    if(args.switch_status):
        for ep in range(dbe.switch.numEgrPorts):
          print(dbe.switch.egrPorts[ep].getStatusInfo())
        valid_arg=True

    ##########################################################
    ##########################################################
    # High-level commands (wrappers for complex operations)
    ##########################################################
    ##########################################################
    if(args.data_path_go!=None):
        numStreams = int(args.data_path_go)
        
        # Configure the output packetizers
        for genId in range(C_NUM_GENS):
            basicGenConfig = getBasicGenConfig(genId, numStreams)
            try:
                dbe.outputPacketizer[genId].configAll(basicGenConfig)
                print(f"Finished basic configuration of Output Packetizer {genId}")
            except IndexError:
                raise Exception(f"DBE FPGA currently only implements {len(dbe.outputPacketizer)} Output packetizer; Output Packetizer with genId={genId} currently unsupported.")
            except Exception as e:
                raise e

        # Configure the switch
        basicSwitchConfig = getBasicSwitchConfig(numStreams)
        dbe.switch.configAll(basicSwitchConfig)
        print(f"Finished basic configuration of DBE Switch") 
        
        # Clear all stats counters before starting the generators
        dbe.switch.clearPortStats()
        print(f"All stats cleared for DBE Switch")

        # Enable the MAC loopback for Eth MAC 0
        dbe.eth.ethMac[macId].applyRxSoftReset()
        for xcvrId in range(dbe.eth.numAttachedXcvrs[0]):
          dbe.eth.ethXcvrs[0][xcvrId].enableLoopback()
        dbe.eth.ethMac[macId].releaseRxSoftReset()

        # Start each output packetizer
        for genId in range(C_NUM_GENS):
            try:
                dbe.outputPacketizer[genId].enableAll()
                genRunning = dbe.outputPacketizer[genId].areAnyRunning()
                if(genRunning):
                    print(f"Output packetizer {genId} is running.")
                else:
                    raise Exception(f"Output packetizer {genId} did not start.")
            except IndexError:
                raise Exception(f"DBE FPGA currently only implements {len(dbe.outputPacketizer)} Output packetizer; Output Packetizer with genId={genId} currently unsupported.")
            except Exception as e:
                raise e

        valid_arg=True

    if(args.data_path_stats):
        refresh = True
        for portId in range(C_NUM_SWITCH_PORTS):
            statsFuncList.append((dbe.switch.getIngPortStatsInfo, {"ingPortId" : portId, "refresh" : refresh}))
            statsFuncList.append((dbe.switch.getEgrPortStatsInfo, {"egrPortId" : portId, "refresh" : False}))
            if refresh: refresh = False # Only refresh for the very first port in the loop
        valid_arg=True

    ##########################################################
    ##########################################################
    # Stats Dispaly
    ##########################################################
    ##########################################################
    statsRequested = False
    if(len(statsFuncList)!=0):
        statsRequested = True
        aggregateStatsFunc = ConsoleFormatter.aggregateStringOutputFunctions(statsFuncList)

    if(statsRequested):
        if(args.live!=None):
            updateTimeSecs = int(args.live)
            ConsoleFormatter.continuouslyUpdate(updateTimeSecs, aggregateStatsFunc)
        else:
            print(aggregateStatsFunc())

    ##########################################################
    ##########################################################
    # Error Handling
    ##########################################################
    ##########################################################
    if valid_arg==False:
        parser.print_help(sys.stderr)
                  

