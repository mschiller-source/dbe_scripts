################################################################################
# NRAO ngVLA
################################################################################
# Functions to parse fields from registers
################################################################################
# Copyright (C) 2025 Associated Universities, Inc. Washington DC, USA. 
# Licensed under the 3-Clause BSD License Available from: https://opensource.org/license/bsd-3-clause
################################################################################
import math

# Takes an existing reg value of a certain width and inserts new data into it at a specified location and size
def regCompile(regData:int, insertData:int, insertOffset:int, insertWidth:int, regWidth:int)->int:
  # Sanity check the user input
  regMask = 2**(regWidth)-1
  insertDataMask = 2**(insertWidth)-1
  if(regData<0 or regData>regMask):
    nibbles = math.ceil(regWidth/4)
    raise Exception(f"For a {regWidth}-bit register, an initial reg value of {regData:#0{nibbles+2}X} is not allowed.")
  if(insertData<0 or insertData>insertDataMask):
    nibbles = math.ceil(insertWidth/4)
    raise Exception(f"For a {insertWidth}-bit insertData, a value of {insertData:#0{nibbles+2}X} is not allowed.")

  # Make a place for the new data in the existing register.
  # regMask and insertDataMask are both representing using positive logic
  # i.e. insertDataMask contains 1's representing the bits locations in the register
  # where the insertData should be placed. To add the insertData into the regData,
  # create a mask that contains 0's where the insertData should be located
  regMask = regMask ^ (insertDataMask << insertOffset)

  # Key everything except the field being added here (i.e. insertData)
  newRegData = regData & regMask

  # Add the insertData into the register
  newRegData = newRegData | (insertData << insertOffset)

  return newRegData

# Takes a reg value of a certain width and parses data from it at a specified location and size
def regParse(regData:int, parseOffset:int, parseWidth:int, regWidth:int)->int:
  # Sanity check the user input
  regMask = 2**(regWidth)-1
  parseDataMask = 2**(parseWidth)-1
  if(regData<0 or regData>regMask):
    nibbles = math.ceil(parseWidth/4)
    raise Exception(f"For {regWidth}-bit register, an initial reg value of {regData:#0{nibbles+2}X} is not allowed.")

  # Mask off everything in the register except the desired data
  parsedRegData = regData & ((parseDataMask) << parseOffset)

  # Normalize the parsed data back to a starting lsbit of 0
  parsedRegData = (parsedRegData >> parseOffset)

  return parsedRegData

# Returns a list of ints wherein each int represents the corresponding bit from regData
# Returned list has a length equal to regWidth
# Helpful if a register has compacted status bits that are interacted with individually
def vectorize(regData:int, regWidth:int)->list[int]:
  vector = [0] * regWidth
  for bit in range(regWidth):
    vector[bit] = regParse(regData, bit, 1, regWidth)
  return vector