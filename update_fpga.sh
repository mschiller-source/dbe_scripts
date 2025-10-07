#!/bin/sh
# We need to get the equivalent of the following
#siriushdl/sirius_python/dbe_proto_top_consts.py
#gsrd_dk_si_agi027fc/gsrd_socfpga/agilex7_dk_si_agi027fa-gsrd-images/kernel.itb

# This script takes a reference

# On the actual SoC those need to be moved to the FAT partition on mmcblk0p1 partition
# that paritition isn't usually mounted, so first we'll need to mount it

host=`hostname`
if [ $host = "agilex7ig43m" ];
then
    echo " Operating on an iwave board! "
else
    echo " Operating on an Intel Board! "
fi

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
rm -rf mmap_files
if [ $host = "agilex7ig43m" ];
then
    rm -f iwave_build.core.rbf
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path Top/iwave_fpga/metadata.txt --job IWAVE_TEST_FPGA_build >metadata.txt
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path iwave_sw/kernel/linux-socfpga/arch/arm64/boot/kernel.itb --job IWAVE_TEST_FPGA_build >kernel.itb
    #gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl/sirius_python/dbe_proto_top_consts.py --job IWAVE_Test_Linux_build >dbe_proto_top_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path uboot_manual/iwave_build.core.rbf --job IWAVE_TEST_FPGA_build >iwave_build.core.rbf
    echo About to Install this version
    echo -------------------------------------------------------------------
    echo -------------------------------------------------------------------
    cat metadata.txt
    echo -------------------------------------------------------------------
    echo -------------------------------------------------------------------
    read -p "Are you sure? " -n 1 -r
    if [[ $REPLY =~ ^[Yy]$ ]];
    then
        #printf "\nMounting FAT boot partition\n"
        #mount /dev/mmcblk0p1 /mnt

        echo Backing up current Kernel to "last"
        mv -f /run/media/mmcblk0p1/kernel.itb /run/media/mmcblk0p1/kernel.itb.last
        echo copying Kernel to FAT partition
        cp -f kernel.itb /run/media/mmcblk0p1

        mv -f /run/media/mmcblk0p1/IG43m.core.rbf /run/media/mmcblk0p1/IG43m.core.rbf.last
        
        cp -f iwave_build.core.rbf /run/media/mmcblk0p1/IG43m.core.rbf

        #echo Installing consts for "dbe.py" script
        #cp -f dbe_proto_top_consts.py $script_dir/dbe_proto_top_consts.py

        #echo Unmounting FAT partition
        sync
        sync
        #umount /mnt
        sync
        sync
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
else
    rm -f ghrd_agib027r31b1e1vb.core.rbf
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path Top/dbe_intel_demob/metadata.txt --job DBE_TEST_FPGA_build >metadata.txt
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path pfg_gen/kernel.itb --job DBE_TEST_FPGA_build >kernel.itb
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path pfg_gen/ghrd_agib027r31b1e1vb.core.rbf --job DBE_TEST_FPGA_build >ghrd_agib027r31b1e1vb.core.rbf 

    # Grab all the dbe_mmap files
    mkdir mmap_files

    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/aximm_datacollector_ddr_consts.py --job DBE_TEST_FPGA_build >mmap_files/aximm_datacollector_ddr_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/aximm_fifo_fpga_to_sw_consts.py --job DBE_TEST_FPGA_build >mmap_files/aximm_fifo_fpga_to_sw_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/aximm_fpga_version_consts.py --job DBE_TEST_FPGA_build >mmap_files/aximm_fpga_version_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/aximm_reset_consts.py --job DBE_TEST_FPGA_build >mmap_files/aximm_reset_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/axis_to_aximm_consts.py --job DBE_TEST_FPGA_build >mmap_files/axis_to_aximm_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/clock_checker_consts.py --job DBE_TEST_FPGA_build >mmap_files/clock_checker_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/dbe_input_processor_consts.py --job DBE_TEST_FPGA_build >mmap_files/dbe_input_processor_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/dbe_output_packetizeror_consts.py --job DBE_TEST_FPGA_build >mmap_files/dbe_output_packetizeror_consts.py
    #gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/dbe_proto_top_consts.py --job DBE_TEST_FPGA_build >mmap_files/dbe_proto_top_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/dbe_subband_generator_consts.py --job DBE_TEST_FPGA_build >mmap_files/dbe_subband_generator_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/dbe_switch_consts.py --job DBE_TEST_FPGA_build >mmap_files/dbe_switch_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/dsp_nci_spec_analyzer_consts.py --job DBE_TEST_FPGA_build >mmap_files/dsp_nci_spec_analyzer_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/eth_mac_ip_adapter_consts.py --job DBE_TEST_FPGA_build >mmap_files/eth_mac_ip_adapter_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/eth_mac_ip_regs_consts.py --job DBE_TEST_FPGA_build >mmap_files/eth_mac_ip_regs_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/eth_xcvr_ip_regs_consts.py --job DBE_TEST_FPGA_build >mmap_files/eth_xcvr_ip_regs_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/jesd_input_processor_with_aximm_consts.py --job DBE_TEST_FPGA_build >mmap_files/jesd_input_processor_with_aximm_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/jesd_ti_jmode30_consts.py --job DBE_TEST_FPGA_build >mmap_files/jesd_ti_jmode30_consts.py
    gitlab project-artifact raw --project-id $projnum --ref-name $branch_tag --artifact-path siriushdl_private/external_ip/siriushdl/sirius_python/sirius_mmap/math_casper_wb_fft_dbe_axi_consts.py --job DBE_TEST_FPGA_build >mmap_files/math_casper_wb_fft_dbe_axi_consts.py

    echo About to Install this version
    echo -------------------------------------------------------------------
    echo -------------------------------------------------------------------
    cat metadata.txt
    echo -------------------------------------------------------------------
    echo -------------------------------------------------------------------
    read -p "Are you sure? " -n 1 -r
    if [[ $REPLY =~ ^[Yy]$ ]];
    then
        printf "\nMounting FAT boot partition\n"
        mount /dev/mmcblk0p1 /mnt

        echo Backing up current Kernel to "last"
        mv -f /mnt/kernel.itb /mnt/kernellast.itb
        echo copying Kernel to FAT partition
        cp -f kernel.itb /mnt

        mv -f /boot/ghrd.core.rbf /boot/ghrd.core.rbf.last
        
        cp -f ghrd_agib027r31b1e1vb.core.rbf /boot/ghrd.core.rbf

        #echo Installing consts for "dbe.py" script
        cp -f mmap_files/*.py $script_dir/packages/dbe_ip_utils/src/dbe_ip_utils/dbe_mmap/

        echo Unmounting FAT partition
        sync
        sync

        umount /mnt
        sync
        sync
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








