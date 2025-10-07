# dbe_ip_utils

An extensible Python framework for interacting with FPGAs.

Perfect for:
- Initial feature bring-up (i.e. prior to driver support from the product's software stack)
- Debugging
- Creating on-target test scenarios that would otherwise be difficult to encounter during normal operations
- Creating complex configurations in a cocotb testbench

## Installing

To use this package:

```
git clone https://gitlab.nrao.edu/ngvlabackend/dbe_scripts.git 
cd dbe_scripts/packages/dbe_ip_utils/
pip install -e .
```

Within the dbe_ip_utils package structure, there is a package which is *not* tracked as a part of the Git repo. 
The src/dbe_ip_utils/dbe_mmap/ package must be populated with the necessary .py files produced by cheby.
See the [dbe_mmap README](./src/dbe_ip_utils/dbe_mmap/README.md) for more details.

## Getting started

This framework provides classes that partition the responsibilities of modeling FPGAs and providing access to them.

1. The abstract `Session` class provides a template for interacting with the target FPGA hardware. 
Concrete derived classes must implement read(...) and write(...) functions that execute register access to the target FPGA somehow. 
The means through which the conrete derived classes achieve register access to the target FPGA hardware is abstracted from higher layers.

2. The abstract `Accessor` class provides a template for defining further customization that may be required by some classes derived from the the `Session` class. 
For example, the `NativeSession` must know what executable or shell command to execute as a subprocess to access register contents on the target FPGA's host hardware. 
Other sessions, can provide stand-alone access to FPGA registers without an `Accessor` class. 
For example, the `MMapSession` may use */dev/mem* or */sys/bus/pci/devices/...* to provide direct memory access to the FPGA via `os.open(...)`.

3. The abstract `Core` class provides a template for partitioning the target FPGA's facilities into manageable chunks of code. 
Generally, anything with its own register map/file (e.g. .cheby definition) can be abstracted by creating a derived class from the `Core` class. 
However, a core could be also be a collection of facilities split up into multiple files to provide additional organization or hierarchy. 
Concrete classes derived from the `Core` class should implement their own functions for performing specific tasks related to the corresponding RTL of the FPGA which may be called by users from a higher layer of code.

4. The abstract `Fpga` class is the highest-level class within this framework acting mostly as a template for creating container classes. 
The `Fpga` constructor called via `super().__init__(...)` must be provided a `Session` object to define how the `Fpga` container class actually executes reads and writes. 
A model of a specific FPGA can be built by creating a concrete class dervied from the `Fpga` class. 
The concrete classes dervied from `Fpga` should instantiate concrete classes derived from `Core` representing facilities provided by the FPGA. 
The constructors of the concrete classes derived from `Fpga` should accept a `Session` object.

Beyond this, users should create a Python script to provide high-level functionality utilizing the concrete classes derived from the `Fpga` class. 
Using this model of a specific FPGA, users may interact with the underlying FPGA facilities by calling functions provided by objects derived from the `Core` class. 

## Debugging

All abstract base classes and base classes within this framework derive from dbe_ip_utils.driver_utils.object_logging `UnloggedObject`. 
The `UnloggedObject` class acts as a placeholder for debug in the form of calls to `self.debugRdWr(...)` and `self.debugMsg(...)`. 
The `UnloggedObject` methods are implemented with `pass` in the method's body. 
These methods can be optionally overridden by the non-trivial methods of `LoggedObject`.

When debugging is required, there are 4 steps to getting started:

1. Derive from `LoggedObject`
2. Add debug to the code
3. Establish a root-level logger
4. Enable debuging

### Derive from `LoggedObject`

There are 2 options for how this can be achieved. Each option has pros and cons.

1. Change the abstract base class or base class from `UnloggedObject` to `LoggedObject`.
2. Use multiple inheritance to supercede the trivial methods inherited from `UnloggedObject` with the non-trivial methods of `LoggedOjbect` in a conrete class.

>>> [!important]
These 2 methods are mutually exclusive. 
It is recommended to start with Option 1 as it is easier to undo should the performance penalty be too much. 
Option 2 helps mantain performance of the framework but creates more work to undo. 
>>>

#### Option 1: Change the abstract base class or base class from `UnloggedObject` to `LoggedObject`. 

This method allows all classes derived from the modified abstract base class or base class have non-trivial implementations of the debug calls necessary to provide debug information. 
This approach is nice in that it minimizes the amount of code changes to enable debug. 
The trade-off is that this change has a broad impact and could have performance implications. 

Use `Core` from *core.py* as an example:

```python
class Core(UnloggedObject): 
  def __init__(self, ...): 
    super().__init__(self, ...): 
``` 

To enable debugging for all of `Core's` subclasses, make the following changes:

```python
class Core(LoggedObject): 
  def __init__(self, ...): 
    super().__init__(self, ...): 
``` 

In doing so, all classes that derived from `Core` inherit non-trivial method implementations from `LoggedObject`.

#### Option 2: Use multiple inheritance to supercede the trivial methods inherited from `UnloggedObject` with the non-trivial methods of `LoggedOjbect` in a conrete class. 
This method only enables debugging for the concrete class it is applied to. 
In doing so, the performance impacts are smaller than applying this approach to all concrete classes. 
The trade-off is that more code changes are required to enable debugging. 

Use `Version` from *version.py* as an example: 

```python
class Version(Core): 
  def __init__(self, ...): 
    Core.__init__(self,...): 
``` 

To enable debugging for only this class make the following changes: 

```python
class Version(LoggedOjbect, Core): 
  def __init__(self, ...): 
    LoggedObject.__init__(self): 
    Core.__init__(self,...): 
``` 

>>> [!note]
The order the classes are listed matters because of Python's Method Resolution Order. 
`LoggedObject` must be included first to successfully take precedence over trivial methods present in the original base class. 
>>>

### Add debug to the code

All classes derived from `LoggedObject` and `UnloggedObject` have two methods for adding managed debug messages to the code: 
1. `self.debugRdWr(debugStr)`
2. `self.debugMsg(debugStr)`

These functions separate out the types of messages such that they can be individually turned on or off to manage verbosity of debug. 
Many base classes such as `Session`, `Fpga`, and `Core` have built-in calls to `self.debugRdWr(debugStr)`to show direct memory access from their perspective. 
As such, these types of debug messages would not typically be added in concrete classes deriving from the base class. 
Instead, `self.debugMsg(debugStr)` is the most common type of debug message a user would add to their concrete class.

### Establish a root-level logger

All dbe_ip_utils debugging is based on Python's logging package. In the calling script, choose the appropriate config for your root-level logger.

For example:

```python
import logging
logging.basicConfig(level=logging.INFO)
```

All loggers in dbe_ip_utils will report back to this logger and follow its `Handler` and `Formatter` config.

### Enable debugging

All `LoggedObjects` are automatically registered with the `LoggedObjectManager` upon initialization. 
No additional user code is needed to achieve this. This provides a simple interface to enable debug for all `LoggedObjects`. 
All relevant classes from *dbe_ip_utils.driver_utils.object_logging* (including `LoggedObjectManager` and `LoggedObject`) have the `enableDebugging(debuggingSubLevel=LoggedObjects.<level>, exclusivelyEanbled=<bool>)` method which can be called to enable debugging. 
`exclusivelyEnabled` is an optional parameter that defaults to `True`. By setting it to `True`, only the provided `debuggingSubLevel` is enabled. 
By setting it to `False`, all levels including and above the provided `debuggingSubLevel` are enabled following Python logging conventions.

To prevent excessive debug output, the level of debug can be customized by the calling script. 
*dbe_ip_utils.driver_utils.object_logging* provides 3 levels of logging: 
1. `LoggedObjects.DEBUG_CALLS` which outputs function calls made.
2. `LoggedObjects.DEBUG_RDS_WRS` outputs help text on address and data read by and written by the block in question.
3. `LoggedObjects.DEBUG_MSGS` outputs help text as determined by the code's author.

These 3 logging levels can be enabled in a piece-wise fashion or following the convention of Python logging. 

>>> [!tip]
`LoggedObject.DEBUG_RDS_WRS` messages are helpful but cumbersome to parse on their own. 
Try enabling `LoggedObjects.DEBUG_CALLS` as well to get the most benefit from `LoggedObject.DEBUG_RDS_WRS`.
>>>

Using `LoggedObjectManager` is the simplest way to enable debug output but also provides the least control over verbosity. 
All classes that derive from `LoggedObject` are automatically registered with `LoggedObjectManager` when they initialize the `LoggedObject` constructor through `super().__init__(self)`. 
By using `LoggedObjectManager`, all classes deriving from `LoggedObject` have debug output enabled at the requested level.
For example: 

```python
from dbe_ip_utils.driver_utils.object_logging import LoggedObjectManager

# Session
session = MMapSession("/dev/mem", dbeAddrBits, dbeBaseAddr)

# Fpga
dbe = DbeFpga(session)

# Called after instantiation of objects so they are registered with LoggedObjectManager FIRST
LoggedObjectManager.enableDebugging(LoggedObjects.DEBUG_MSGS)
```
An alternative to this approach is directly calling `enableDebugging(...)` on objects of interest. 
This approach limits debug output at the cost of additional complexity of managing debug in the calling script.

```python
# Session
session = MMapSession("/dev/mem", dbeAddrBits, dbeBaseAddr)

# Fpga
dbe = DbeFpga(session)

# Enables function call tracking to these ojbects
dbe.session.enableDebugging(LoggedObject.DEBUG_CALLS)
dbe.version.enableDebugging(LoggedObject.DEBUG_CALLS)

# Enables read/write info for these objects
dbe.version.enableDebugging(LoggedObject.DEBUG_RDS_WRS)

# Enables debug messages from these objects
dbe.version.enableDebugging(LoggedObject.DEBUG_MSGS)
```

## Integration with cocotb

This package integrates with cocotb allowing for complex config in a testbench, cosimulation of the `dbe_ip_utils` package, 
and establishes a sole source of truth between simulation and on-target testing.

To setup `dbe_ip_utils` in a cocotb testbench, take the following steps.
1. Instantiate a `Session` from `dbe_ip_utils.sessions.cocotb_session`. This module contains classes that act as the interface between `dbe_ip_utils.fpgas` and cocotb. 
Of particular interest is `CocotbAxiLiteSession` which uses the AXI bus abstractions provided by cocotb. It is convenient to provide a unique 
AXI bus per `Core` in the testbench. This allows for a direct connection from the AXI bus to the instance in HDL without recreating 
the entire address space to manage address offsets.
2. Instantiate an `Fpga` from `dbe_ip_utils.fpgas.cocotb_fpga`. This module contains classes that acts as the interface between `dbe_ip_utils.cores` and `dbe_ip_utils.sessions`. 
Of particular interest is `CocotbCoreInterface` which inherits from `Fpga`. This class allows you to dynamically add `Cores` of interest 
acting as a container class if desired. However, there is little benefit from adding the `Cores` to this class since the `Cores` themselves are 
instantiated in the testbench Python environment and can be used directly. The primary need for this class is to maintain the interface expectations 
of the `Cores` whose constructors need read and write functions of the variety provided by the `Fpga` class.
3. The `dbe_ip_utils` package is written without use of the `async` keyword which is required of cocotb coroutines which utilize `await`. 
To appropriately use the `dbe_ip_utils` package with cocotb, all `dbe_ip_utils` function calls that ultimately 
use a class from `dbe_ip_utils.sessions.cocotb_session` must use a special wrapping function. 
The entire function must be called using `await cocotb.external(<function>)(<args>)`.

```python
  # Setup the AXI bus
  switch_aximm = AxiLiteMaster(AxiLiteBus.from_prefix(entity=dut, prefix="switch_aximm"), dut.axi_clk, dut.switch_aximm_reset)

  # Create a session, fpga, and core (DBE Switch) for this testbench
  tbAddrBits = math.ceil(math.log(switch_mm.DBE_SWITCH_SIZE,2))
  tbRegWdith = 32
  switchSession = CocotbAxiLiteSession(switch_aximm, tbAddrBits)
  dutPyIf = CocotbCoreInterface(switchSession, tbAddrBits, tbRegWdith) # Only really needed so the Switch class can get read/write functions

  # Since the dbe_ip_utils Switch code reads cheby regs to initialize itself, the AXI bus must be ready to use before calling the constructor
  # Release aximm_resets
  await reset_dut(resetsig=dut.switch_aximm_reset,clksig=dut.axi_clk, duration_ns=500)

  # Since the dbe_ip_utils Switch code reads cheby regs to initialize itself, call the constructor using cocotb.external(...)(...)
  dbeSwitchCore = await cocotb.external(Switch)(switchAddrOffset=0, fpgaWrFunction=dutPyIf.write, fpgaRdFunction=dutPyIf.read)

  # Add DBE Switch Core to dutPyIf
  dutPyIf.addCore("switch", dbeSwitchCore)

  # Configure the switch by calling Switch class functions directly (bypass dutPyIf)
  await cocotb.external(dbeSwitchCore.configAll)(switchConfig)
```

>>> [!note]
In the example above, the instantiation of the `CocotbCoreInterface` happens prior to instantiation of the `Core`. 
This is a deconstructed version of what other `Fpga` classes like `DbeFpga` do. They instantiate `Cores` during their own `__init__` function. 
This is because a `Core` requires read and write functions of the variety provided by an `Fpga`. 
As such, a `CocotbCoreInterface` must exist prior to instantiating a `Core` to succesfully provide read and write functions.
>>>

>>> [!note]
Debugging using the methods described above works as expected with a minor exception. 
You must use `dut._log.setLevel(logging.<level>)` to initialize the logger provided by cocotb instead of `logging.basicConfig(...)`. 
>>>