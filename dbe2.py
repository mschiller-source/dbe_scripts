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
from dbe_ip_utils.sessions.mmap_session import MMapSession
from dbe_ip_utils.fpgas.dbe_fpga import DbeFpga
import logging

if __name__=="__main__":
    
    ##############################
    # DBE FPGA Model
    ##############################
    # Session
    dbeAddrBits = 20
    dbeBaseAddr = 0xF9100000
    session = MMapSession("/dev/mem", dbeAddrBits, dbeBaseAddr)


    ##############################
    # argparse
    ##############################
    parser = argparse.ArgumentParser()
    debugChoices = ["DEBUG_CALLS", "DEBUG_RDS_WRS", "DEBUG_MSGS"]
    parser.add_argument("-d", "--debug", nargs="+", type=str, choices=debugChoices, help="Optionally run another commands with various levels of debug enabled") 
    parser.add_argument("-v", "--version", action='store_true', help = "Print Versions")
    parser.add_argument("-r", "--release_reset", action='store_true', help = "Release Reset Versions")
    parser.add_argument("-c", "--clocks", type=int, choices=range(1, 5), help = "Verify Clock Outputs, parameter programs average time")
    parser.add_argument("-j", "--Enable_Jesd",nargs=3, help="Enables JESD, takes 3 positional parameters <jesd_port> <bit_rev> <sys_ref_pos>  where all three are integers")
    parser.add_argument("-s", "--Status_Jesd", nargs=2, help = "Print JESD Status, takes 2 positional parameters <jesd_port> <reset_status_regs> ")
    parser.add_argument("-e", "--eth_mac_status", type=int, choices=range(0,2), help = "Print Eth MAC Status, parameter selects which MAC to query")

    args = parser.parse_args()
    valid_arg=False

    # Implement args
    if args.debug!=None:
        logging.basicConfig(level=logging.INFO)
        for arg in args.debug:
            if(arg == "DEBUG_CALLS"):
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

            if(arg == "DEBUG_RDS_WRS"):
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

            if(arg == "DEBUG_MSGS"):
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
          
    # By deferring initialization of the FPGA to after the debug call, we can see debug messages that may be run during init
    dbe = DbeFpga(session)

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
        resetSatus = dbe.eth.ethMacIpAdapter0.axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 0 Reset Status (pre-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter0.axiResets.regNibbles + 2}X}")
        dbe.eth.ethMacIpAdapter0.axiResets.releaseAllResets()
        resetSatus = dbe.eth.ethMacIpAdapter0.axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 0 Reset Status (post-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter0.axiResets.regNibbles + 2}X}")
        # Eth MAC IP Adapter 1
        resetSatus = dbe.eth.ethMacIpAdapter1.axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 1 Reset Status (pre-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter1.axiResets.regNibbles + 2}X}")
        dbe.eth.ethMacIpAdapter1.axiResets.releaseAllResets()
        resetSatus = dbe.eth.ethMacIpAdapter1.axiResets.getAllResetStatus()
        print(f"Eth MAC IP Adapter 1 Reset Status (post-release): {resetSatus:#0{dbe.eth.ethMacIpAdapter1.axiResets.regNibbles + 2}X}")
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

    if (args.eth_mac_status!=None):
        ethMacSelect = int(args.eth_mac_status)
        if(ethMacSelect==0):
          print(dbe.eth.ethMacIpAdapter0.getIpAdapterStatusInfo())
          print("Eth MAC 0 Status")
          print(dbe.eth.ethMac0.getStatusInfo())
          try:
              dbe.eth.ethMac0.testScratchRegister()
              print("Successfully tested scratch register")
          except Exception as e:
              print(str(e))
        else:
          print(dbe.eth.ethMacIpAdapter1.getIpAdapterStatusInfo())
          print("Eth MAC 1 Status")
          print(dbe.eth.ethMac1.getStatusInfo())
          try:
              dbe.eth.ethMac1.testScratchRegister()
              print("Successfully tested scratch register")
          except Exception as e:
              print(str(e))
        valid_arg=True

    # Error Handling
    if valid_arg==False:
        parser.print_help(sys.stderr)
                  

