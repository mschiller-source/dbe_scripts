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
from dbe_ip_utils.driver_utils.object_logging import LoggedObject, LoggedObjectManager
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

    # Fpga
    dbe = DbeFpga(session)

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

    args = parser.parse_args()
    valid_arg=False

    # Implement args
    if args.debug!=None:
        logging.basicConfig(level=logging.INFO)
        for arg in args.debug:
            if(arg == "DEBUG_CALLS"):
                # Customize what gets debugged here.
                #   1. LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_CALLS)
                #   2. dbe.(any LoggedObject).enableDebugging(LoggedObject.DEBUG_CALLS)
                #     Examples: 
                #       All function calls from perspective of a core:      dbe.version.enableDebugging(LoggedObject.DEBUG_CALLS)
                #       All function calls from perspective of the session: dbe.session.enableDebugging(LoggedObject.DEBUG_CALLS)
                pass

            if(arg == "DEBUG_RDS_WRS"):
                # Customize what gets debugged here.
                #   1. LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_RDS_WRS)
                #   2. dbe.(any LoggedObject).enableDebugging(LoggedObject.DEBUG_RDS_WRS)
                #     Examples: 
                #       All rds/wrs from perspective of a core:      dbe.version.enableDebugging(LoggedObject.DEBUG_RDS_WRS)
                #       All rds/wrs from perspective of the session: dbe.session.enableDebugging(LoggedObject.DEBUG_RDS_WRS)
                pass

            if(arg == "DEBUG_MSGS"):
                # Customize what gets debugged here.
                #   1. LoggedObjectManager.enableDebugging(LoggedObject.DEBUG_MSGS)
                #   2. dbe.(any LoggedObject).enableDebugging(LoggedObject.DEBUG_MSGS)
                #     Examples: 
                #       All messages from perspective of a core:      dbe.version.enableDebugging(LoggedObject.DEBUG_MSGS)
                #       All messages from perspective of the session: dbe.session.enableDebugging(LoggedObject.DEBUG_MSGS)
                pass
          
    if args.version:
        print(dbe.version.getAllInfo())
        valid_arg=True

    if args.release_reset:
        # Add resets as desired
        resetSatus = dbe.clockChecker.axiResets.getAllResetStatus()
        print(f"Clock Checker Reset Status (pre-release): {resetSatus:#0{dbe.clockChecker.axiResets.regNibbles + 2}X}")
        dbe.clockChecker.axiResets.releaseAllResets()
        resetSatus = dbe.clockChecker.axiResets.getAllResetStatus()
        print(f"Clock Checker Reset Status (post-release): {resetSatus:#0{dbe.clockChecker.axiResets.regNibbles + 2}X}")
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

    # Error Handling
    if valid_arg==False:
        parser.print_help(sys.stderr)
                  

