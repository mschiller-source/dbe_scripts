#!/bin/sh
# We need to get the equivalent of the following
#siriushdl/sirius_python/dbe_proto_top_consts.py
#gsrd_dk_si_agi027fc/gsrd_socfpga/agilex7_dk_si_agi027fa-gsrd-images/kernel.itb

# This script takes a reference

# On the actual SoC those need to be moved to the FAT partition on mmcblk0p1 partition
# that paritition isn't usually mounted, so first we'll need to mount it

if [ -z "$1" ];
then
    echo "No Branch (or tag) is specified, using latest succesful main artifacts"
    branch_tag=main
else
    branch_tag=$1
    
fi
echo Using $branch_tag artifacts
projnum=1384  # Project number of the ngvla-dbe project
script_dir=/home/root/dbe_scripts



mkdir -p /home/root/kernel_upgrades/$branch_tag

echo Downloading Kernel upgrades
cd /home/root/kernel_upgrades/$branch_tag
rm -f kernel.itb
rm -f dbe_proto_top_consts.py
rm -f metadata.txt
gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path Top/dbe_intel_demo/metadata.txt --job DBE_Linux_build >metadata.txt
gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path gsrd_dk_si_agi027fc/gsrd_socfpga/agilex7_dk_si_agi027fa-gsrd-images/kernel.itb --job DBE_Linux_build >kernel.itb
gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl/sirius_python/dbe_proto_top_consts.py --job DBE_Linux_build >dbe_proto_top_consts.txt


echo About to Install this version
echo -------------------------------------------------------------------
echo -------------------------------------------------------------------
cat metadata.txt
echo -------------------------------------------------------------------
echo -------------------------------------------------------------------
read -p "Are you sure? " -n 1 -r
if [[ $REPLY =~ ^[Yy]$ ]];
then
    echo Mounting FAT boot partition
    mount /dev/mmcblk0p1 /mnt

    echo Backing up current Kernel to "last"
    mv -f /mnt/kernel.itb /mnt/kernellast.itb
    echo copying Kernel to FAT partition
    cp -f kernel.itb /mnt

    echo Installing consts for "dbe.py" script
    echo cp -f dbe_proto_top_consts.py $script_dir/dbe_proto_top_consts.py

    echo Unmounting FAT partition
    sync
    sync

    umount /mnt

    echo
    echo
    echo You must program the QSPI with a matching version to the following:
    echo -------------------------------------------------------------------
    echo -------------------------------------------------------------------
    cat metadata.txt
    echo -------------------------------------------------------------------
    echo -------------------------------------------------------------------
    echo "Use the update_spi_flash.sh on a linux computer (attached to the FPGA board) to do so"
fi
fi


if [ "$2" == "-i" ];






