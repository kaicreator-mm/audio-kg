"""Conservative, uncalibrated F0 fallback; never a human-source decision."""
import math
from .vocal_phase_advance import refine

def gated(swift, raw, confidence, pyin, probability, samples=None, phase=False):
    for h in (swift,raw,pyin):
        if h is not None and (not math.isfinite(h) or h<0):raise ValueError("invalid pitch")
    if not all(math.isfinite(c) and 0<=c<=1 for c in (confidence,probability)):raise ValueError("invalid probability")
    if swift is None or swift>0:return swift
    if not (.25<=confidence<.5 and probability>=.8 and pyin is not None and 65<=pyin<=1200 and raw is not None and raw>0 and abs(1200*math.log2(raw/pyin))<=50):return swift
    if phase:
        if samples is None:return swift
        q=refine(samples,pyin)
        if q is None or q["local_frequency_hz"]<=0 or q["bin_power_fraction"]<.01 or abs(1200*math.log2(q["local_frequency_hz"]/pyin))>50:return swift
    return pyin
