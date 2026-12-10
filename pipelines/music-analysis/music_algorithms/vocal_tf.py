"""Bounded STFT reassignment and frequency-only synchrosqueezing evidence.

16 kHz mono, unpadded Hann 1024/256; local frame phase convention.
No inverse SST, independent pitch search, source identity, or paper reproduction.
"""
import numpy as np

RATE, SIZE, HOP = 16000, 1024, 256

def analyze(samples, relative_floor=1e-5):
    x=np.asarray(samples,dtype=float)
    if x.ndim!=1 or not SIZE<=len(x)<=RATE*30 or not np.isfinite(x).all() or not 0<relative_floor<1:
        raise ValueError("finite bounded mono PCM and relative floor required")
    frames=np.lib.stride_tricks.sliding_window_view(x,SIZE)[::HOP]
    w=np.hanning(SIZE)
    tau=(np.arange(SIZE)-(SIZE-1)/2)/RATE
    dw=-0.5*2*np.pi*RATE/(SIZE-1)*np.sin(2*np.pi*np.arange(SIZE)/(SIZE-1)+np.pi)
    z=np.fft.rfft(frames*w,axis=1)
    dz=np.fft.rfft(frames*dw,axis=1)
    tz=np.fft.rfft(frames*w*tau,axis=1)
    mag=np.abs(z)
    good=(mag>0)&(mag>=relative_floor*mag.max())
    a=np.divide(dz,z,out=np.zeros_like(z),where=good)
    b=np.divide(tz,z,out=np.zeros_like(z),where=good)
    freq=np.fft.rfftfreq(SIZE,1/RATE)[None,:]-a.imag/(2*np.pi)
    time=(np.arange(len(frames))*HOP+(SIZE-1)/2)[:,None]/RATE+b.real
    valid=good&(freq>=0)&(freq<=RATE/2)&(time>=0)&(time<len(x)/RATE)
    # Complex frequency-only accumulation, not power-conserving or invertible.
    # Power reassignment is separate and conserves selected bin power.
    bins=np.rint(np.where(valid,freq,0)*SIZE/RATE).astype(int)
    power=np.abs(z)**2
    reassigned=np.zeros_like(power)
    squeezed=np.zeros_like(z)
    uncentered=np.zeros_like(z)
    i,j=np.nonzero(valid)
    np.add.at(reassigned,(i,bins[i,j]),power[i,j])
    np.add.at(uncentered,(i,bins[i,j]),z[i,j])
    # Align each contribution to the common frame-center phase coordinate.
    # Uncentered complex summation is retained only as a rejected comparator.
    phase=np.exp(2j*np.pi*(j-bins[i,j])*(SIZE-1)/(2*SIZE))
    np.add.at(squeezed,(i,bins[i,j]),z[i,j]*phase)
    return {"stft":z,"power_reassigned":reassigned,"frequency_squeezed":squeezed,"frequency_squeezed_uncentered":uncentered,
            "frequency_hz":np.where(valid,freq,np.nan),"time_seconds":np.where(valid,time,np.nan),
            "valid":valid,"selected_power":float(power[valid].sum()),
            "total_power":float(power.sum()),"centers_samples":np.arange(len(frames))*HOP+(SIZE-1)/2}
