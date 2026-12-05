"""Reusable deterministic routing rule; candidates are observations, not beat truth.
Thresholds are initial engineering hypotheses to be evaluated, not calibrated
for Myanmar music. No new DSP, model or chord vocabulary here.
"""
import math
def choose(clock,beats,periodicity,*,min_periodicity=.35,ambiguity_margin=.12):
    r=clock["sample_rate_hz"];n=clock["frame_count"]
    if type(r) is not int or type(n) is not int or not 8000<=r<=192000 or not 0<n<=360*r:
        raise ValueError("native clock")
    if not isinstance(beats,list) or len(beats)>2000 or any(type(x) is not int or not 0<=x<n for x in beats) or any(a>=b for a,b in zip(beats,beats[1:])):
        raise ValueError("native beat frames")
    if not isinstance(periodicity,list) or len(periodicity)>5:raise ValueError("bounded periodicity")
    for p in periodicity:
        if set(p)!={"bpm","autocorrelation"} or not all(isinstance(p[k],(int,float)) and math.isfinite(p[k]) for k in p) or not 60<=p["bpm"]<=190 or not 0<=p["autocorrelation"]<=1:
            raise ValueError("periodicity evidence")
    ranked=sorted(periodicity,key=lambda x:(-x["autocorrelation"],x["bpm"]))
    reason="CONSISTENT_PULSE"
    median=None
    if len(beats)<4 or not ranked or ranked[0]["autocorrelation"]<min_periodicity:
        reason="INSUFFICIENT_PULSE"
    else:
        gaps=sorted(b-a for a,b in zip(beats,beats[1:]));median=gaps[len(gaps)//2]
        bpm=60*r/median;top=ranked[0]
        if any(abs(p["bpm"]/top["bpm"]-2)<=.12 or abs(p["bpm"]/top["bpm"]-.5)<=.06
               for p in ranked[1:] if top["autocorrelation"]-p["autocorrelation"]<=ambiguity_margin):
            reason="HALF_DOUBLE_AMBIGUITY"
        elif abs(bpm/top["bpm"]-1)>.10:reason="GRID_PERIODICITY_CONFLICT"
        elif sum(abs(g/median-1)>.20 for g in gaps)>len(gaps)//4:reason="IRREGULAR_GRID"
    if reason=="CONSISTENT_PULSE":
        bounds=[0]+[x for x in beats if x>0]+[n];route="BEAT_SYNC_CQT"
    else:
        bounds=list(range(0,n,2*r))+[n];route="FIXED_CQT_CANDIDATE"
    return dict(route=route,reason=reason,windows=[list(x) for x in zip(bounds,bounds[1:])],
                pulse_candidates=ranked,grid_median_frames=median,clock=clock,
                beat_truth="NOT_ASSESSED",acceptedClaims=0)
