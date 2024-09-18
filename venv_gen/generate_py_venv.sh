#!/bin/sh
echo Deleting ~/pyvenv
rm -rf ~/pyvenv
echo Creating ~/pyvenv
python3 -m venv ~/pyvenv
echo Activating new ~/pyvenv
source ~/pyvenv/bin/activate
echo Installing pip
python -m ensurepip --upgrade
pip install --upgrade pip
pip install easy-scpi
#echo Install pydevmem
#cd pydevmem
#pip install .
pip install python-gitlab autocompletion
pip install numpy

if [ "$USER" == "root" ]
then
    echo Generating Alias config in /etc/profile.d
    cp -f ./python_alias.sh /etc/profile.d
fi 
