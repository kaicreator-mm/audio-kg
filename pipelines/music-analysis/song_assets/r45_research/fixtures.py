"""Deterministic generated fixtures; scoring controls held outside the worker."""
import pathlib
import numpy as np
import acu_source_adapter as a
import acu_contract as acu
def put(directory,x):
    raw=np.asarray(x,dtype="<f4").tobytes();digest=a.sha(raw)
    p=directory/(digest+".f32")
    if not p.exists():p.write_bytes(raw)
    assert p.read_bytes()==raw
    return digest
def make(directory,route,seed,adverse=False):
    t=np.arange(a.N,dtype=float)/a.RATE
    phi=seed*.1
    x=.17*np.sin(2*np.pi*200*t+phi)+.045*np.sin(2*np.pi*400*t+phi)
    if route=="timing":
        x*=.5+.4*np.exp(-((np.arange(a.N)-48000)/6000.)**2)
        x[47990:48011]+=np.hanning(21)*.20
    guide=.16*np.sin(2*np.pi*(300*2**(50/1200))*t+.11*seed)
    src=put(directory,x);ref=put(directory,guide)
    score=dict(ppq=480,tempo=[[0,500000],[480,600000]],tick=912,source_anchor=48000) if route=="timing" else dict(cents=50,guide_nominal_hz=300)
    marks=list(range(24000,72481,240))
    if adverse:marks[10]+=100
    span=[24000,72000] if route=="timing" else [marks[1],marks[-2]]
    oracle=dict(case=seed,route=route,expected_anchor=49920) if route=="timing" else dict(case=seed,route=route,expected_hz=200*2**(50/1200))
    control=dict(route=route,source_sha256=src,guide_sha256=ref,clock_id=a.clock(src)[1],
        score=score,score_sha256=acu.digest(score),scoring_sha256=acu.digest(oracle),runtime=dict(a.RUNTIME),
        score_family="generated-score-"+str(seed),guide_family="generated-guide-"+str(seed),
        scoring_family="held-out-oracle-"+str(seed),span=span,marks=marks if route=="pitch" else [])
    return dict(request=a.request(route,src,ref,control),control=control),oracle
