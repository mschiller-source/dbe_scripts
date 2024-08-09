# dbe_scripts



## Getting started

To use the python you must first create a python venv on the SoC Linux distro  This is automated by the script:
```
   cd venv_gen
   ./generate_py_venv.sh
```
this will create /home/root/pyvenv  (or ~/pyvenv if not running as root)

If the root user is running an alias will be created in /etc/profile.d to automatically allow the environment to be entered via the pyvenv alias

