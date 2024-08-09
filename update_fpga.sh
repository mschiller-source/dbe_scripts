#!/bin/sh
# We need to get the equivalent of the following
#https://gitlab.nrao.edu/ngvlabackend/ngvla-dbe/-/jobs/145742/artifacts/raw/siriushdl/sirius_python/dbe_proto_top_consts.py
#https://gitlab.nrao.edu/ngvlabackend/ngvla-dbe/-/jobs/145742/artifacts/raw/gsrd_dk_si_agi027fc/gsrd_socfpga/agilex7_dk_si_agi027fa-gsrd-images/kernel.itb

# On the actual SoC those need to be moved to the FAT partition on mmcblk0p1 partition
# that paritition isn't usually mounted, so first we'll need to mount it
if [ -z "$1" ]
then
    echo "No specific job supplied this should get the latest..... but for now exiting"
    jobnum=0
else
    jobnum=$1
    echo Using $jobnum artifacts
fi

projnum=1384  # Project number of the ngvla-dbe project
script_dir=$(dirname "$0")
# you must geneate a token on gitlab and store it (not in Revision control!) as token.sec
token=`echo $script_dir/token.sec`



mkdir -p /home/root/kernel_upgrades

echo Downloading Kernel upgrades
cd /home/root/kernel_upgrades
rm -f kernel.itb
rm -f dbe_proto_top_consts.py
if [ $jobnum -gt 0]
then
    wget --header "PRIVATE-TOKEN: $token" https://gitlab.nrao.edu/api/v4/projects/$projnum/jobs/$jobnum/artifacts/siriushdl/sirius_python/dbe_proto_top_consts.py
    wget --header "PRIVATE-TOKEN: $token" https://gitlab.nrao.edu/api/v4/projects/$projnum/jobs/$jobnum/artifacts/gsrd_dk_si_agi027fc/gsrd_socfpga/agilex7_dk_si_agi027fa-gsrd-images/kernel.itb
else
    echo Getting Latest Successful Artifacts
    wget --header "PRIVATE-TOKEN: $token" https://gitlab.nrao.edu/api/v4/projects/$projnum/jobs/artifacts/main/raw/siriushdl/sirius_python/dbe_proto_top_consts.py?job=DBE_LINUX
    wget --header "PRIVATE-TOKEN: $token" https://gitlab.nrao.edu/api/v4/projects/$projnum/jobs/artifacts/main/raw/gsrd_dk_si_agi027fc/gsrd_socfpga/agilex7_dk_si_agi027fa-gsrd-images/kernel.itb?job=DBE_LINUX
fi
mv kernel.itb kernel_$jobnum.itb
mv dbe_proto_top_consts.py dbe_proto_top_consts_$jobnum.py


echo pretending to install to fat partition
echo Mounting FAT boot paritition
mount /dev/mmcblk0p1 /mnt
echo mv /mnt/kernel.itb /mnt/kernellast.itb
echo cp -f kernel_$jobnum.itb /mnt
echo cp -f kernel_$jobnum.itb /mnt/kernel.itb

echo pretending to install to scripts

echo cp -f dbe_proto_top_consts_$jobnum.py $script_dir/dbe_proto_top_consts.py




