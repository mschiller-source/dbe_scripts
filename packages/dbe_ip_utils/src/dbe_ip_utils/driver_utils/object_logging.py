################################################################################
# NRAO ngVLA
################################################################################
# Abstract Base Classes for simplifying logging at various levels within the dbe_ip_utils package.
# Any class that needs built-in logging facilities can be derived from the LoggedObject class.
# This includes other classes that become base classes or abstract base classes.
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
from abc import ABC, abstractmethod
import logging, inspect, functools

# General function to add logging as a pre-hook to an object's method call
# assuming the caller of callLogging has a function called "_debugCalls(self, debugStr)"
# implemented as a part of its class
def callLogging(func):
  @functools.wraps(func)
  def wrapper(self, *args, **kwargs):
    self._debugCalls(f"Calling {func.__name__}(...)")
    return func(self, *args, **kwargs)
  return wrapper

# Prototype class that simplifies how the CallLoggingMeta metaclass prevents infinite recursion.
# This acts as a template for how LoggedObject will be implemented. Calls from this class
# SHOULD NOT be further wrapped by call logging. This class is referenced by the metaclass
# so that functions implemented within the LoggedObject class are not wrapped.
class LoggingPrototype:
  @abstractmethod
  def __init__(self):
    pass

  @abstractmethod
  def _getStackIndent(self, currentStackLevel):
    pass

  @abstractmethod
  def _setDebugging(self, debug:bool, debuggingSubLevel:int, exclusivelySet:bool):
    pass

  @abstractmethod
  def enableDebugging(self, debuggingSubLevel:int, exclusivelyEnable:bool=True):
    pass

  @abstractmethod
  def disableDebugging(self, debuggingSubLevel:int, exclusivelyDisable:bool=True):
    pass

  @abstractmethod
  def _debug(self, debugStr, debugSubLevel:int, stackLevel:int):
    pass

  @abstractmethod
  def _debugCalls(self, debugStr):
    pass

  @abstractmethod
  def debugRdWr(self, debugStr):
    pass

  @abstractmethod
  def debugMsg(self, debugStr):
    pass

# Metaclass that wraps methods of a class with callLogging functionality before calling the method
class CallLoggingMeta(type):
  # Function to inspect callable attributes of a class
  def inspectMethods(cls):
    return [func for func in dir(cls) if callable(getattr(cls, func))]

  def __new__(mcs, classname, bases, body):
    for name, value in body.items():
      if(not inspect.isfunction(value) or (name in mcs.inspectMethods(LoggingPrototype))):
        pass
      else:
        body[name] = callLogging(value)
    return super(CallLoggingMeta, mcs).__new__(mcs, classname, bases, body)

class LoggedObject(LoggingPrototype, metaclass=CallLoggingMeta):
  DEBUG_CALLS = 0
  DEBUG_RDS_WRS = 1
  DEBUG_MSGS   = 2

  def __init__(self):
    self.logger = logging.getLogger(self.__class__.__name__)
    self.defaultLogLevel = logging.INFO
    self.debugMap = {}
    self.debugMap[self.DEBUG_CALLS]=False
    self.debugMap[self.DEBUG_RDS_WRS]=False
    self.debugMap[self.DEBUG_MSGS]=False
    self.stackIndent = False
    self.rootStackLevel = None
    LoggedObjectManager.registerObject(self)

  def _getStackIndent(self, currentStackLevel):
    if(self.stackIndent):
      if(self.rootStackLevel==None):
        self.logger.debug(f"Initializing {self.__class__.__name__} debug call formatting to use rootStackLevel={currentStackLevel}")
        self.rootStackLevel = currentStackLevel
      if(currentStackLevel<self.rootStackLevel):
        self.logger.debug(f"Adjusting {self.__class__.__name__} debug call formatting to use rootStackLevel={currentStackLevel} which is less than current rootStackLevel={self.rootStackLevel} used during previous {self.__class__.__name__} calls.")
        self.rootStackLevel = currentStackLevel
      return "  "*(currentStackLevel - self.rootStackLevel)
    else:
      return ""

  # If exclusivelySet is True, only the provided debuggingSubLevel is set.
  # Multiple debuggingsubLevels can be set individually through iterative calls to this function.
  # If exclusivelySet is False, all levels above the provided debuggingSubLevels
  # are set as well (following the behavior of a logger from logging)
  def _setDebugging(self, debug:bool, debuggingSubLevel:int, exclusivelySet:bool):
    if(debuggingSubLevel not in self.debugMap):
      raise Exception(f"Invalid debuggingSubLevel; debugginSubLevel must be one of the following {[subLevel for subLevel in self.debugMap]}")
    self.debugMap[debuggingSubLevel] = debug
    if(not exclusivelySet):
      # Enable anything above the provided level as well
      for subLevel in self.debugMap:
        if(debuggingSubLevel<subLevel):
          self.debugMap[subLevel] = debug
    if(debug):
      if(debuggingSubLevel==self.DEBUG_CALLS):
        self.stackIndent = True
      self.logger.setLevel(logging.DEBUG)
    else:
      self.logger.setLevel(self.defaultLogLevel)

  def enableDebugging(self, debuggingSubLevel:int, exclusivelyEnable:bool=True):
    self._setDebugging(True, debuggingSubLevel, exclusivelyEnable)

  def disableDebugging(self, debuggingSubLevel:int, exclusivelyDisable:bool=True):
    self._setDebugging(False, debuggingSubLevel, exclusivelyDisable)

  # debugSubLevel is used to provide custom debug logging in dbe_ip_utils
  def _debug(self, debugStr, debugSubLevel:int, stackLevel:int):
    if(self.debugMap[debugSubLevel]):
      indent = self._getStackIndent(stackLevel)
      self.logger.debug(indent + debugStr)
    else:
      pass

  def _debugCalls(self, debugStr):
    self._debug(debugStr, self.DEBUG_CALLS, len(inspect.stack()))

  def debugRdWr(self, debugStr):
    # Artifically increase the call stack length by +1 to indent compared to __debugCalls as if any
    # underlying DEBUG_RD_WR level messages were called from within the current level of hierarchy
    # called through an additional call in __getattribute__(...)
    self._debug(debugStr, self.DEBUG_RDS_WRS, len(inspect.stack())+1)

  def debugMsg(self, debugStr):
    # Artifically increase the call stack length by +1 to indent compared to __debugCalls as if any
    # underlying DEBUG_MSG level messages were called from within the current level of hierarchy
    self._debug(debugStr, self.DEBUG_MSGS, len(inspect.stack())+1)

# All abstract base classes are initially derived from the class to ensure no performance penalties are taken.
# To enable debugging at a broad scope, the base class can be changed to derive from LoggedObject instead.
# This broad approach may have performance implications since it is a potentially high-touch change.
# If only a few concrete class needs to be debugged, they can doubly inherit from LoggedOjbect overriding these methods
# with a less performant version. Note that to supercede the methods provided by UnloggedObject, the concrete class
# must derive from LoggedObject first followed by whatever class it originally derived from. This changes the
# method resolution order such that LoggedObject takes precedence.
class UnloggedObject(LoggingPrototype):
  def __init__(self):
    pass

  def _getStackIndent(self, currentStackLevel):
    pass

  def _setDebugging(self, debug:bool, debuggingSubLevel:int, exclusivelySet:bool):
    pass

  def enableDebugging(self, debuggingSubLevel:int, exclusivelyEnable:bool=True):
    pass

  def disableDebugging(self, debuggingSubLevel:int, exclusivelyDisable:bool=True):
    pass

  def _debug(self, debugStr, debugSubLevel:int, stackLevel:int):
    pass

  def _debugCalls(self, debugStr):
    pass

  def debugRdWr(self, debugStr):
    pass

  def debugMsg(self, debugStr):
    pass

class LoggedObjectManager:
  registeredObjects = []

  @classmethod
  def registerObject(cls, object:LoggedObject | UnloggedObject):
    cls.registeredObjects.append(object)

  @classmethod
  def enableDebugging(cls, debuggingSubLevel:int, exclusivelyEnable:bool=True):
    for registeredObject in cls.registeredObjects:
      registeredObject.enableDebugging(debuggingSubLevel, exclusivelyEnable)

  @classmethod
  def disableDebugging(cls, debuggingSubLevel:int, exclusivelyDisable:bool=True):
    for registeredObject in cls.registeredObjects:
      registeredObject.disableDebugging(debuggingSubLevel, exclusivelyDisable)