import csv
#import itertools


def read_stp_adc_datareal(filename,signed=1):
    outdata =[]
    with open(filename,'r') as file:
        testtext="NotY"
        while testtext[0:5]!="Data:":
            testtext=file.readline()
            #print(testtext)
        print('Starting to Read CSV file')
        csvfile = csv.DictReader(file)
        #print('CSV Read complete')
        for row in csvfile:
            data = row[' dbe_proto_top_intel_demo_1_0_instance|dbe_proto_inst|jmode_gen[0].jesd_input_inst|o_j204c_rx_avst_data[0..479]']
            if data[1:4]=="XXX":
                continue
            hexstring = data[1:]
            #print(hexstring)
            for int_to_parse in range(40,0,-1):
                wordstring = hexstring[int_to_parse*3-3:int_to_parse*3]
                #print(f'int={int_to_parse} wordstring={wordstring}')
                if signed==0:
                    outdata.append(int(wordstring,16)-2048)
                else:
                    temp=int(wordstring,16)
                    if temp>=2048:
                        temp = temp-4096
                    outdata.append(temp)
    print("File Read Complete")
    return outdata


def read_stp_adc_datacmplx(filename,signed=1):
    outdataI =[]
    outdataQ = []
    print(f'Processing Filename {filename}')
    with open(filename,'r') as file:
        testtext="NotY"
        while testtext[0:5]!="Data:":
            testtext=file.readline()
            #print(testtext)
        print('Starting to Read CSV file')
        csvfile = csv.DictReader(file)
        #print('CSV Read complete')
        for row in csvfile:
            data = row[' dbe_proto_top_intel_demo_1_0_instance|dbe_proto_inst|jmode_gen[0].jesd_input_inst|o_j204c_rx_avst_data[0..479]']
            if data[1:4]=="XXX":
                continue
            hexstring = data[1:]
            #print(hexstring)
            for int_to_parse in range(38,-1,-2):
                wordstring = hexstring[int_to_parse*3:int_to_parse*3+3]
                #print(f'int={int_to_parse} wordstring={wordstring}')
                if signed==0:
                    outdataI.append(int(wordstring,16)-2048)
                else:
                    temp=int(wordstring,16)
                    if temp>=2048:
                        temp = temp-4096
                    outdataI.append(temp)
            for int_to_parse in range(39,-1,-2):
                wordstring = hexstring[int_to_parse*3:int_to_parse*3+3]
                #print(f'int={int_to_parse} wordstring={wordstring}')
                if signed==0:
                    outdataQ.append(int(wordstring,16)-2048)
                else:
                    temp=int(wordstring,16)
                    if temp>=2048:
                        temp = temp-4096
                    outdataQ.append(temp)
            
    print("File Read Complete")
    return outdataI,outdataQ





' dbe_proto_top_intel_demo_1_0_instance|dbe_proto_inst|jmode_gen[0].jesd_input_inst|o_j204c_rx_avst_data[0..479]'
