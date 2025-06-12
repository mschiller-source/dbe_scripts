#!/bin/sh
WORK_DIR=`mktemp -d`

if [ -z "$2" ];
then
    echo " Assuming intel board "
    board=intel
else
    board=$2
fi
if [ -z "$1" ];
then
    echo "No Branch (or tag) is specified, using latest succesful main artifacts"
    branch_tag=main
else
    branch_tag=$1
    
fi
echo Using $branch artifacts
projnum=1384  # Project number of the ngvla-dbe project
SCRIPT_DIR=`pwd`
cd /tmp
if [ $board = "intel" ];
then
    echo " Getting files for Intel Demo board"
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path Top/dbe_intel_demob/metadata.txt --job DBE_Test_Linux_build >$WORK_DIR/metadata.txt
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path gsrd_dk_si_agi027fc/ghrd_agib027r31b1e1vb.hps.jic --job DBE_Test_Linux_build >$WORK_DIR/ghrd_agib027r31b1e1vb.hps.jic
else
    echo " Getting Files Iwave Demo board "
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path Top/iwave_fpga/metadata.txt --job IWAVE_Test_Linux_build >$WORK_DIR/metadata.txt
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path iwave_som/iwave_agib027r31b1e1vb.hps.jic --job IWAVE_Test_Linux_build >$WORK_DIR/ghrd_agib027r31b1e1vb.hps.jic
fi


echo About to program this FPGA into QSPI
echo -------------------------------------------------------------------
echo -------------------------------------------------------------------
cat $WORK_DIR/metadata.txt
echo -------------------------------------------------------------------
echo -------------------------------------------------------------------
read -p "Are you sure? " -n 1 -r
if [[ $REPLY =~ ^[Yy]$ ]];
then
    printf "\nProgramming\n"
    
    if [ $board = "intel" ];
    then
        quartus_pgm -c 1 -m jtag -o "pvi;$WORK_DIR/ghrd_agib027r31b1e1vb.hps.jic@2"
        python $SCRIPT_DIR/power_cycle_intel_fpga.py
    else
        quartus_pgm -c 1 -m jtag -o "pvi;$WORK_DIR/ghrd_agib027r31b1e1vb.hps.jic@1"
        python $SCRIPT_DIR/power_cycle_iwave_fpga.py
    fi
    #echo Use the Power Distribution Unit to power cycle
    #echo https://ngvla-dbe-pdu01.cv.nrao.edu/loads
    #echo username: localadmin
    #echo password: 3kel1i_Y@34F
fi

rm -rf "$WORK_DIR"