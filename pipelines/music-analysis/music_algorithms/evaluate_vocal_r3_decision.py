"""Versioned known-answer and failure-boundary evaluation for decision tools."""
import json
import time
import numpy as np
from .vocal_pitch_hypotheses import decode
from .vocal_duration_alignment import align

def run():
    rng=np.random.default_rng(382);start=time.monotonic();pitch=[];duration=[]
    for kind in ("steady","glide","jump"):
        for rate in (.0,.15,.35):
            for gap in (False,True):
                for rep in range(4):
                    truth=[220.]*48 if kind=="steady" else list(np.linspace(220,300,48)) if kind=="glide" else [220.]*24+[440.]*24
                    if gap:truth[20:24]=[None]*4
                    frames=[]
                    for hz in truth:
                        if hz is None:frames.append([(None,0.)]);continue
                        false=hz*2 if hz<500 else hz/2
                        bad=rng.random()<rate
                        frames.append([(hz,1. if bad else 0.),(false,0. if bad else 1.),(None,2.5)])
                    r=decode(frames)
                    raw=[min(f,key=lambda x:x[1])[0] for f in frames]
                    def correct(seq):return int(sum(a==b for a,b in zip(seq,truth)))
                    pitch.append({"kind":kind,"distractor_rate":rate,"gap":gap,"rep":rep,"frames":len(truth),
                                  "raw_correct":correct(raw),"path_correct":correct(r["hypotheses"][0]["pitch_hz"]),
                                  "top4_best_correct":max(correct(q["pitch_hz"]) for q in r["hypotheses"]),
                                  "margin":r["cost_margin"]})
    for lengths in ((5,8,7),(3,14,3),(8,4,8)):
        truth=np.repeat(np.arange(3),lengths);t=len(truth)
        for noise in (.0,.15,.35):
            for rep in range(4):
                e=np.ones((t,3))*2;e[np.arange(t),truth]=0
                for i in range(t):
                    if rng.random()<noise:e[i]=2;e[i,(truth[i]+1)%3]=0
                r=align(e,[(2,16)]*3);pred=np.concatenate([np.full(q["end"]-q["start"],q["state"]) for q in r["segments"]])
                truebounds=np.cumsum(lengths)[:-1];bounds=[q["end"] for q in r["segments"][:-1]]
                duration.append({"lengths":list(lengths),"noise":noise,"rep":rep,"frames":t,"raw_correct":int(np.sum(e.argmin(1)==truth)),"aligned_correct":int(np.sum(pred==truth)),"boundary_mae_frames":float(np.mean(abs(np.asarray(bounds)-truebounds)))})
    return {"format":"audio-kg-r3-decision-known-answer/1","seed":382,"pitch":pitch,"duration":duration,"scope":"SYNTHETIC_KNOWN_ANSWER_ONLY","elapsed_seconds":round(time.monotonic()-start,3)}
if __name__=="__main__":print(json.dumps(run(),sort_keys=True,allow_nan=False))
