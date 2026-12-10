"""Replay archived observations; historical exposure only, not independent test."""
import argparse
import json
from .vocal_pitch_evaluation import evaluate

def historical(doc):
    assert doc["format"]=="audio-kg-vocal-reference-evaluation/1"
    row=doc["result"]["rows"][0]
    assert row["id"]==30
    obs=row["observations"]
    ref=[(round(q["t"]*16000),q["ref"]) for q in obs]
    # Historical null means the algorithm explicitly produced no pitch,
    # not an unavailable inference. Keep that semantic distinct.
    pred=[(round(q["t"]*16000),q["hz"] if q["hz"] is not None else 0) for q in obs]
    result=evaluate(ref,pred)
    c=result["counts"];old=row["counts"]
    assert (c["voiced"],c["unvoiced"],c["voiced_detected"],c["false_voiced"],c["raw_pitch_correct"])==(old["voiced"],old["unvoiced"],old["detected"],old["false_voiced"],old["within_50"])
    return {"scope":"HISTORICALLY_EXPOSED_DIAGNOSTIC_ONLY","source_id":30,"sample_rate":16000,"result":result,"new_independent_reference":False}

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("historical_result");a=p.parse_args()
    with open(a.historical_result) as f:print(json.dumps(historical(json.load(f)),allow_nan=False,sort_keys=True))
