from math import log10
import read_stp
import read_ddr
import numpy as np
from scipy.fft import fftshift
from scipy.fft import fft
import matplotlib.pyplot as plt

data=read_ddr.read_ddr_data('/users/mschille/lab_captures/test_run/cal_data_15499.0MHz_-5dbm.bin')
data = data[1::2] + 1j*data[0::2]


#[dataI,dataQ]=read_stp.read_stp_adc_datacmplx('/users/mschille/lab_captures/reset0c.csv')

#data = np.asarray(dataI) + 1j*np.asarray(dataQ)
tempq = data[22::20].copy()
tempi=data[20::20].copy()
#data[20::20] = tempq.imag + 1j*tempi.imag
#data[22::20] = tempq.real + 1j*tempi.real 
fig, ax = plt.subplots()

ax.plot(data.real,color='r',linewidth=1,label='I')
ax.plot(data.imag,color='b',linewidth=1,label='Q')

# Enable legend
ax.legend()
ax.set_title("Time Domain")
plt.show()


xf=fftshift(fft(data))
fs=4000
freqv = np.linspace(-fs/2,fs/2,xf.shape[0])
freqdb = 20*np.log10(np.abs(xf))
maxdb = np.max(freqdb)
maxdb=0
plt.plot(freqv,freqdb-maxdb)
plt.grid()
plt.show()