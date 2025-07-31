################################################################################
# NRAO ngVLA
################################################################################
# Container class for the DUT used in a cocotb testbench.
# Maintains hierarchy of interactions between the provided Session and Core.
#
# Usage:
#   - To improve reusability, this class does not explicitly instantiate Cores since
#     it can be reused by multiple testbenches.
#   - However, to instantiate a Core, an FPGA wr/rd function pointer must be provided.
#   - To achieve this, the Core's constructor temporarily uses wr/rd function
#     pointers of None. This class overrides the provided function pointers to
#     to establish the link between Core and the now-valid Fpga wr/rd functions.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from dbe_ip_utils.cores.core import Core
from dbe_ip_utils.sessions.session import Session
from dbe_ip_utils.fpgas.fpga import Fpga

class CocotbCoreInterface(Fpga):
  def __init__(self, session:Session, core:Core):
    # Initialize Fpga ABC
    tbAddrBits = core.coreAddrBits
    tbRegWidth = core.regWidth
    Fpga.__init__(self, session, tbAddrBits, tbRegWidth)
    # Keep the DUT
    self.core = core
    # Establish link between DUT and the now-valid write/read functions
    self.core.fpgaWrFunction = self.write
    self.core.fpgaRdFunction = self.read