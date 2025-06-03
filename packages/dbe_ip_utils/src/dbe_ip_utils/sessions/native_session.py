################################################################################
# NRAO ngVLA
################################################################################
# Executes read/write commands on the native host system
# when run through the Python interpreter.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.accessors.accessor import Accessor
from dbe_ip_utils.sessions.session import Session
import subprocess
import sys

class NativeSession(Session):
  def __init__(self, accessor:Accessor):
    Session.__init__(self)
    self.accessor = accessor

  # Function for executing writes to the attached FPGA
  def write(self, wrAddr:int, wrData:int, wrWidth:int):
    wrCmd = self.accessor(wrAddr, wrData, wrWidth)
    proc = subprocess.run(wrCmd, shell=False, capture_output=True)
    if(proc.stderr!=b''): raise Exception(f"Failed while executing command \"{wrCmd}\"; subprocess.run(...)-->{proc}")
    result = proc.stdout.decode(sys.stdout.encoding)
    return proc

  # Function for executing reads and retrieving data from the attached FPGA
  def read(self, rdAddr:int, rdWidth:int) -> int:
    rdCmd = self.accessor(rdAddr, rdWidth)
    proc = subprocess.run(rdCmd, shell=False, capture_output=True)
    if(proc.stderr!=b''): raise Exception(f"Failed while executing command \"{rdCmd}\"; subprocess.run(...)-->{proc}")
    result = proc.stdout.decode(sys.stdout.encoding)
    rdDataInt = self.accessor.parseReadResult(result)
    return rdDataInt
