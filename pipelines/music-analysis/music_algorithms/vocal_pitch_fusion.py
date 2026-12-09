"""Uncalibrated, explicit pitch fusion policies for development evaluation."""
import math

def combine(swift, pyin, policy):
    """Hz; 0 explicit unvoiced; None unavailable/abstain."""
    for h in (swift,pyin):
        if h is not None and (isinstance(h,bool) or not math.isfinite(h) or h<0):
            raise ValueError("invalid pitch")
    if policy=="swift_fallback":
        return swift if swift is not None and swift>0 else pyin if pyin is not None else swift
    if policy=="consensus":
        if swift is None or pyin is None:return None
        if swift==pyin==0:return 0.
        if swift>0 and pyin>0 and abs(1200*math.log2(swift/pyin))<=50:
            return math.sqrt(swift*pyin)
        return None
    raise ValueError("unknown policy")
