"""P09 finite mix strategy: actual pulse observations, no oracle substitution.

The constructed evaluation authority is separate from a real-song production
decision. Never execute a supplement merely because coverage is low.
"""
import json,hashlib
import numpy as np
import sap_v2_contract as c
from music_algorithms import rhythm,harmony
def sha(raw):return hashlib.sha256(raw).hexdigest()

def trigger(static,anchor,*,authorize):
    c.need(sha(c.canonical(static))==anchor and callable(authorize) and authorize(anchor,static) is True,"P09 strategy static authority")
    c.need(static["stage"]=="STATIC" and static["acceptedClaims"]==0 and static["shared_feature_calls"]==1,"P09 strategy static scope")
    return rhythm.choose(static["clock"],static["beat_candidates"],static["periodicity"])

def supplement(static,anchor,*,authorize):
    choice=trigger(static,anchor,authorize=authorize)
    c.need(choice["route"]=="BEAT_SYNC_CQT","P09 no eligible supplement")
    n=static["clock"]["frame_count"];hop=static["hop"];a=np.asarray(static["feature"],dtype="<f4")
    c.need(hop==512 and a.shape==(12,1+n//hop) and np.isfinite(a).all() and np.all(a>=0) and sha(a.tobytes())==static["feature_sha256"],"P09 shared feature pin")
    rows=harmony.predict_chords(a,choice["windows"],hop)
    c.need(rows and rows[0][0]==0 and rows[-1][1]==n and all(x[1]==y[0] for x,y in zip(rows,rows[1:])),"P09 supplement coverage")
    return dict(stage="SUPPLEMENT",source_sha256=static["source_sha256"],static_sha256=anchor,feature_sha256=static["feature_sha256"],route=choice["route"],reason=choice["reason"],rows=rows,shared_feature_calls=0,beat_truth="NOT_ASSESSED",chord_truth="NOT_ASSESSED",acceptedClaims=0)
