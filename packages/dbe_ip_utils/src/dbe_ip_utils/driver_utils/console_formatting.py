##################################################################################
# Various classes and functions for preparing and outputing strings to a console
##################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
##################################################################################
import os, sys, threading, queue, time
from typing import Any, Optional
from collections.abc import Callable

class ConsoleFormatter:
  @classmethod
  def __getNumOutputLines(cls, outputStr:str)->int:
    return outputStr.count("\n")+1

  # Returns ANSI constrol sequence code for moving cursor up
  # Helpful when printing the same text over and over with minor updates.
  # E.g. printing a statistic that updates while remainder of text is the same
  @classmethod
  def __getAnsiControlSequenceCusrorUp(cls, numLines:int)->str:
    return f"\x1B[{numLines}A"

  # Returns ANSI constrol sequence code for clearing a line
  # Removes any leftovers from a previously output string on a given cursor line.
  # Helpful when printing the same text over and over with minor updates.
  # E.g. printing a statistic that updates while remainder of text is the same
  @classmethod
  def __getAnsiControlSequenceClearRemainderOfLine(cls)->str:
    return f"\x1B[0K"

  # Helper function for prepare the console for recurring calls to printUpdateString.
  # This function must be called once before calling printUpdatedString
  @classmethod
  def __prepareForStringUpdates(cls, outputStr:str):
    os.system("") # Enable ANSI escape/control sequences in termainal?
    # Note: print will automatically generate a new line so take that into account when outputing
    newLines = "\n" * (cls.__getNumOutputLines(outputStr))
    print(newLines)

  # Prints a string under the assumption this function was previously called with the same output text
  # Usually called in a loop wherein outputStr only sees minor changes.
  # Call __prepareForStringUpdates(outputStr) once BEFORE calling this function to prepare the
  # console output for what this function does.
  @classmethod
  def __printUpdatedString(cls, outputStr:str):
    # This same outputStr was already printed once before.
    # Move the cursor back to where the string should've started.
    outputLines = cls.__getNumOutputLines(outputStr)+1

    formattedOutput = ""
    # Move the cursor back up depending on how many lines were "previously output"
    formattedOutput += f"{cls.__getAnsiControlSequenceCusrorUp(outputLines)}"

    # Reconstruct the output but clear any old text from the previous line when rewriting
    for line in outputStr.split("\n"):
      formattedOutput += f"{line}{cls.__getAnsiControlSequenceClearRemainderOfLine()}\n"
    print(formattedOutput)

  @classmethod
  def __getEnterKeyPress(csl, parentThreadQueue:queue.Queue):
    input()
    parentThreadQueue.put(True)

  # Convenience function to call a series of functions that return strings iteratively.
  # If multiple stats-related functions are to be called then displayed at the same time,
  # this function dynamically generates a wrapper function that can be singularly called
  # by continouslyUpdate(...).
  # 
  # This function accepts a list of tuples wherein the tuple contains:
  #   0: A function pointer
  #   1: A **kwargs-style dictionary of arguments for that function.
  #
  # This function assumes that the arguments to any provided functions do not need to
  # be updated iteratively or dynamically as these functions are continually called with
  # the arguments provided in a static fashion.
  # 
  # For example:
  #   def getTimeOfDay()->str:
  #     timeStr = f"ToD: {time.ctime(time.time())}\n"
  #     return timeStr
  #   
  #   def getElapsedTime(startTime)->str:
  #     elapsedTimeStr = f"Elapsed Time: {time.time() - startTime} seconds\n"
  #     return elapsedTimeStr
  #
  #   # Dictionary with function as the key and **kwargs as the contents
  #   funcList = []
  #   funcList.append((getTimeOfDay, {}))
  #   funcList.append((getElapsedTime, {"startTime": time.time()}))
  #   aggregateOutputFunction = ConsoleFormatter.aggregateStringOutputFunctions(funcList)
  #   print(aggregateOutputFunction())
  @classmethod
  def aggregateStringOutputFunctions(cls, funcList:list[tuple[Callable[[Any], str], dict[str, Any]]])->Callable[[], str]:
    def aggregateFunction()->str:
      outputStr = ""
      for index in range(len(funcList)):
        (func, args) = funcList[index]
        outputStr += func(**args)
      return outputStr
    return aggregateFunction

  # Provide a functionPtr to a function that returns a string that you want to continually update
  # **kwargs are the arguments to that function
  # Adds help text on how to exit the function
  @classmethod
  def continuouslyUpdate(cls, updateTimeSecs, functionPtr, **kwargs):
    functionStr = functionPtr(**kwargs)
    helpText = "To exit, press the Enter key at any time.\n"
    outputStr = helpText + functionStr
    cls.__prepareForStringUpdates(outputStr)
    updateExitQueue = queue.Queue() 
    updateExitThread = threading.Thread(target=cls.__getEnterKeyPress, args=(updateExitQueue,), daemon=True)
    updateExitThread.start()
    updateExit = False
    while not updateExit:
      cls.__printUpdatedString(outputStr)
      time.sleep(updateTimeSecs)
      functionStr = functionPtr(**kwargs)
      outputStr = helpText + functionStr
      # UpdateExitQueue will only be non-empty when the user presses Enter
      if(not updateExitQueue.empty()):
        updateExit = True