"""Actual same-source spectral coverage followup, preserving prior harmonic groups."""
import argparse,pathlib
from evaluate_v02_r31_mixture_consistency import evaluate
from evaluate_v02_r31_new_source_pilot import exact,canonical,need
from evaluate_v02_r31_acoustic_reference import role_observer
from music_algorithms.vocal_swift_f0 import SwiftPitch
from v02_r31_timbre_complement import complement
PRIOR="6dc0c5de5aff2d2baf9d8c3595bba0d7a948c9b27b50ea4c0313f0771b238529"
def run(w,out):
    d=w/"v02-r3-cpu-models-376-7546381358"
    prior=exact(d/"r31-acoustic-reference-b4e1fc5e.json",PRIOR)
    old={(i["clip"]["id"],r["role"]):r for i in prior["items"] for r in i["envelope_reference"]}
    def augment(c,name,y,q):
        r=old[(c["id"],"estimated_"+name)]
        import hashlib
        need(hashlib.sha256(y.tobytes()).hexdigest()==r["pcm_sha256"] and canonical(q)==canonical(r["analysis"]),"exact prior role and diagnostic replay")
        return complement(y,q)
    evaluate(w,out,role_observer=role_observer(SwiftPitch(),augment=augment))
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
