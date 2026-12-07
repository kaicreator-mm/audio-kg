"""Time-ordered four-part chroma profiles on the existing recurrence grid.
Same cosine threshold as legacy; diagnostic candidate, not section truth.
"""
import numpy as np
from .recurrence_profiles import block_profiles
from .recurrence_sequences import observe_profiles

def profiles(chroma,rate,hop,frames):
    base,spans,valid,block_frames=block_profiles(chroma,rate,hop,frames)
    x=np.asarray(chroma); ordered=[]; usable=[]
    for (lo,hi),ok in zip(spans,valid):
        a=lo//hop; b=min(x.shape[1],(hi+hop-1)//hop)
        chunks=np.array_split(x[:,a:b],4,axis=1)
        vectors=[]; good=bool(ok)
        for part in chunks:
            v=part.mean(axis=1) if part.shape[1] else np.zeros(12)
            norm=float(np.linalg.norm(v))
            good=good and norm>1e-8
            vectors.append(v/max(norm,1e-8))
        ordered.append(np.concatenate(vectors)/2.)
        usable.append(good)
    return base,np.asarray(ordered),spans,valid,usable,block_frames

def observe(chroma,rate,hop,frames):
    base,ordered,spans,valid,usable,block_frames=profiles(chroma,rate,hop,frames)
    # Recompute baseline on precisely the candidate's usable block set.
    matched=observe_profiles(base,spans,usable,block_frames)
    candidate=observe_profiles(ordered,spans,usable,block_frames)
    if matched["eligible_pairs"]!=candidate["eligible_pairs"]:
        raise ValueError("matched eligibility")
    pairs=dict(both_high=0,baseline_only=0,temporal_only=0,both_low=0)
    for a in range(len(spans)):
        for b in range(a+3,len(spans)):
            if not (usable[a] and usable[b]):continue
            l=float(np.clip(np.dot(base[a],base[b]),-1,1))>=.95
            r=float(np.clip(np.dot(ordered[a],ordered[b]),-1,1))>=.95
            pairs["both_high" if l and r else "baseline_only" if l else "temporal_only" if r else "both_low"]+=1
    if sum(pairs.values())!=matched["eligible_pairs"] or pairs["both_high"]+pairs["baseline_only"]!=matched["high_pairs"] or pairs["both_high"]+pairs["temporal_only"]!=candidate["high_pairs"]:
        raise ValueError("paired count readback")
    return dict(format="audio-kg-temporal-recurrence/1",parts=4,legacy_usable_blocks=sum(valid),
                matched_usable_blocks=sum(usable),paired_counts=pairs,matched_baseline=matched,temporal=candidate,
                section_truth="NOT_ASSESSED")
