#!/bin/sh
rm -rf ~/pyvenv
python3 -m venv ~/pyvenv
source ~/pyvenv/bin/activate
python -m ensurepip --upgrade
pip install --yes --upgrade pip
cd pydevmem
pip install .
