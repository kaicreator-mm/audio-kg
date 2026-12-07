"""Uncapped recurrence diagnostics and contiguous repeat candidates.

Same block profiles and >=.95 similarity as legacy recurrence. No section labels.
"""
import numpy as np
from .recurrence_profiles import block_profiles

def observe(chroma,rate,hop,frames):
    A,spans,valid,block_frames=block_profiles(chroma,rate,hop,frames)
    return observe_profiles(A,spans,valid,block_frames)

def observe_profiles(A,spans,valid,block_frames):
    n=len(spans); tested=high=0; runs=[]; offsets=[]
    for d in range(3,n):
        flags=[]; count=eligible=0
        for a in range(n-d):
            ok=bool(valid[a] and valid[a+d])
            hit=ok and float(np.clip(np.dot(A[a],A[a+d]),-1,1))>=.95
            flags.append(hit);eligible+=int(ok);count+=int(hit)
        tested+=eligible;high+=count
        offsets.append(dict(offset_blocks=d,eligible_pairs=eligible,high_pairs=count))
        # maximal diagonal streaks; choose at most d blocks to avoid self-overlap.
        i=0
        while i<len(flags):
            if not flags[i]:
                i+=1;continue
            j=i+1
            while j<len(flags) and flags[j]:j+=1
            L=min(j-i,d)
            if L>=3:
                runs.append(dict(a=[spans[i][0],spans[i+L-1][1]],b=[spans[i+d][0],spans[i+d+L-1][1]],blocks=L,offset_blocks=d,diagonal_streak_blocks=j-i))
            i=j
    runs.sort(key=lambda q:(-q["blocks"],q["a"][0],q["b"][0]))
    return dict(format="audio-kg-recurrence-sequences/1",block_frames=block_frames,blocks=n,
                usable_blocks=sum(valid),eligible_pairs=tested,high_pairs=high,
                high_pair_fraction=high/tested if tested else None,legacy_cap=40,legacy_cap_truncated=high>40,
                sequence_candidates_total=len(runs),max_sequence_blocks=max((q["blocks"] for q in runs),default=0),
                offset_observations=offsets,sequence_candidates=runs[:20],
                sequence_cap_truncated=len(runs)>20,
                discriminative_state="NO_ELIGIBLE_PAIRS" if not tested else "ALL_ELIGIBLE_PAIRS_HIGH" if high==tested else "NONE_HIGH" if not high else "MIXED_SIMILARITY",
                section_truth="NOT_ASSESSED")
