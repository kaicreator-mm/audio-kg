"""Generated-only native-clock rhythm/phrase/epoch observation, no edit authority."""
import numpy as np
from .r46_vocal_observation import observe_paired, digest
from .r46_pitch_observe import observe_note

RATE=48000
HOP=480
ACTIVITY_HOP=240

def _spans(mask,hop):
    e=np.diff(np.r_[False,mask,False].astype(np.int8))
    return list(zip((np.flatnonzero(e==1)*hop).tolist(),(np.flatnonzero(e==-1)*hop).tolist()))

def _beat_grid(x):
    n=len(x)//HOP
    z=x[:n*HOP].astype(float).reshape(n,HOP)
    e=np.sqrt(np.mean(z*z,axis=1))
    if len(e)<3 or max(e)<.01:
        return dict(state="UNKNOWN",reason="NO_PULSE")
    novelty=np.maximum(0,np.diff(e,prepend=0))
    peaks=np.flatnonzero((novelty>=max(.006,.3*max(novelty))) &
                        (novelty>=np.r_[0,novelty[:-1]]) &
                        (novelty>np.r_[novelty[1:],0]))
    # Require observed regular attacks, not an extrapolated beat sequence.
    p=[]
    for i in peaks:
        if not p or i-p[-1]>=18:
            p.append(int(i))
        elif novelty[i]>novelty[p[-1]]:
            p[-1]=int(i)
    if len(p)<5:
        return dict(state="UNKNOWN",reason="INSUFFICIENT_ATTACKS")
    gaps=np.diff(p);period=float(np.median(gaps))
    if not 25<=period<=100 or np.max(np.abs(gaps-period))>max(2,.08*period):
        return dict(state="UNKNOWN",reason="IRREGULAR_OR_AMBIGUOUS_PULSE")
    return dict(state="PULSE_CANDIDATE",samples=[i*HOP for i in p],bpm=6000/period,
                resolution_samples=HOP,meter="UNKNOWN",downbeat="UNKNOWN")

def observe_temporal(mix,vocal,other,*,clock_id,expected_hashes,clean_pair=None,generated_dev=False,language=None):
    obs=observe_paired(mix,vocal,other,clock_id=clock_id,expected_hashes=expected_hashes,
                       clean_pair=clean_pair,generated_dev=generated_dev)
    if obs["state"]!="OBSERVATION":
        return obs
    n=len(vocal)//ACTIVITY_HOP
    rms=np.sqrt(np.mean(vocal[:n*ACTIVITY_HOP].astype(float).reshape(n,ACTIVITY_HOP)**2,axis=1))
    spans=_spans(rms>=max(.008,.12*float(rms.max())),ACTIVITY_HOP)
    notes=[];phrases=[];defects=[]
    for a,b in spans:
        if b-a<12000:
            defects.append(dict(support=[a,b],kind="SHORT_ACTIVITY_UNRESOLVED"))
            continue
        s,t=max(960,a+960),min(len(vocal)-960,b-960)
        if t-s<12000:
            defects.append(dict(support=[a,b],kind="EPOCH_SUPPORT_TOO_SHORT"))
            continue
        local=[f for f in obs["pitch_frames"] if s<=f["sample"]<=t]
        if not local or any(f["state"]!="OBSERVED_UNQUALIFIED" for f in local):
            notes.append(dict(support=[a,b],state="UNKNOWN",reason="F0_OR_BLEED_AMBIGUITY"))
            defects.append(dict(support=[a,b],kind="PITCH_OBSERVATION_UNRESOLVED"))
        else:
            e=observe_note(vocal,s,t)
            if e["state"]=="PROPOSAL":
                p=e["pitch_rows"][:,1]
                if np.ptp(1200*np.log2(p))>150:
                    notes.append(dict(support=[a,b],state="UNKNOWN",reason="NOT_SINGLE_NOTE"))
                else:
                    notes.append(dict(support=[a,b],state="SINGLE_NOTE_CANDIDATE",
                         center_hz=float(np.median(p)),epoch_samples=e["marks"].tolist(),
                         epoch_support=[s,t],calibration="UNASSESSED"))
            else:
                notes.append(dict(support=[a,b],state="UNKNOWN",reason=e["reason"]))
        # Phrase here means activity groups, not linguistic or musical segmentation.
        if phrases and a-phrases[-1][1]<=14400:
            phrases[-1][1]=b
        else:
            phrases.append([a,b])
    return dict(state="OBSERVATION",clock_id=clock_id,rate=RATE,frames=len(vocal),
                source_hashes=obs["source_hashes"],beat=_beat_grid(other),
                activity_spans=[list(v) for v in spans],activity_resolution_samples=ACTIVITY_HOP,note_candidates=notes,
                phrase_activity_groups=phrases,defect_candidates=defects,
                lyric_alignment=dict(state="UNKNOWN",reason="NO_INDEPENDENT_ALIGNMENT"),
                phoneme_alignment=dict(state="UNKNOWN",reason="NO_INDEPENDENT_ALIGNMENT"),
                language=language,language_protection=dict(state="PROTECT_ALL",support=[0,len(vocal)],
                reason="TONE_CONSONANT_BOUNDARIES_UNQUALIFIED"),
                execution_authority=False,quality="NOT_ASSESSED")
