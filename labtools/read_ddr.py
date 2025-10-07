from turtle import end_fill
import numpy as np

def print_header(header):
    print(f"Stream Number 0x{header[0]:0>8X}")
    print(f"Epoch Second 0x{header[1]:0>8X}")
    print(f"Sample Count 0x{header[3]:0>8X}{header[2]:0>8X}")
    ChNumI = np.mod(header[4],256)
    TxID0 = np.mod(header[4]//256,256)
    ChNumQ = np.mod(header[4]//65536,256)
    TxID1 = np.mod(header[4]//(2**24),256)
    print(f"ChNumI {ChNumI} TxID0 {TxID0} ChNumQ {ChNumQ} TxID1 {TxID1}")
    samples_per_packet = np.mod(header[5],2**30)
    jesd_link_valid = np.mod(header[5]//(2**30),2)
    channel_change_flag = header[5]//(2**31)
    print(f"jesd_link_valid {jesd_link_valid} channel_change_flag {channel_change_flag} Samples Per packet {samples_per_packet}")

def process_packet(data,signed=1):
    header = data[0:6]
    print_header(header)
    samples_in_packet = np.mod(header[5],2**30)
    assert samples_in_packet==5120
    assert header[0]//256==0xDEADBE
    print(f'Processing packet with {samples_in_packet} Samples')
    samples_temp = data[6:1926]
    footer = data[1926:]
    samples = np.zeros(samples_in_packet,np.float64)
    # now that we've stripped the header form this packet we need to convert the data into 12-bit samples

    samples[0::8] = samples_temp[0::3]%4096 # bit 11:0
    samples[1::8] = (samples_temp[0::3]//4096)%4096 # bit 23:12
    samples[2::8] = ((samples_temp[1::3]%16)*256)+ (samples_temp[0::3]//(2**24)) # bit3:0 & bit 31:24
    samples[3::8] = (samples_temp[1::3]//16)%4096  # bit 15:4
    samples[4::8] = (samples_temp[1::3]//65536)%4096 # bit 27:16
    samples[5::8] = ((samples_temp[2::3]%256)*16)+ (samples_temp[1::3]//(2**28)) # bit7:0 & bit 31:28
    samples[6::8] = (samples_temp[2::3]//256)%4096  # bit 19:8
    samples[7::8] = (samples_temp[2::3]//(2**20))  # bit 31:20
    
    if signed==1:
        samples = np.where(samples>=2048,samples-4096,samples)
    else:
        samples = samples - 2048
    return samples


def read_ddr_data(filename,signed=1,offset=-1):
    data=np.fromfile(filename,dtype=np.uint32)
    header_found = 0
    first_header = data[0:16]
    if offset<0:
        print('Searching for header')
        for offset in range(0,2000):
            first_header = data[offset:offset+16]
            if first_header[0]//256==0xDEADBE and (np.mod(first_header[5],2**30))==5120:
                header_found = 1
                break
    else:
        first_header = data[offset:offset+16]
        if first_header[0]//256==0xDEADBE and (np.mod(first_header[5],2**30))==5120:
            header_found = 1      
    assert header_found==1
    print(f'read_ddr_data_iq: Read Complete.... Parsing from offset {offset}')
    print_header(first_header)
    samples_per_packet = np.mod(first_header[5],2**30)
    header_spacing = ((samples_per_packet * 12)//32)+16
    samples = np.array([])
    while (offset+(samples_per_packet*12//32))<data.shape[0]:
        samples = np.append(samples,process_packet(data[offset:offset+header_spacing],signed))
        offset = offset + header_spacing

    return samples
