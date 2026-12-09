"""Common-clock monophonic pitch evaluation. No interpolation or truth imputation."""
import math
import statistics
from bisect import bisect_left

def check_splits(groups):
    """Each source/singer/exposure group belongs to exactly one split."""
    seen={}
    for group,split in groups:
        if not isinstance(group,str) or not group or split not in ("dev","cal","iteration","test"):
            raise ValueError("invalid group or split")
        if group in seen and seen[group]!=split:raise ValueError("group leakage")
        seen[group]=split
    return len(seen)

def _validate(rows):
    last=-1
    for tick,hz in rows:
        if type(tick)!=int or tick<=last or (hz is not None and (isinstance(hz,bool) or not math.isfinite(hz) or hz<0)):
            raise ValueError("strictly increasing integer sample clock and finite nonnegative Hz")
        last=tick

def evaluate(reference, prediction, tolerance_samples=0, cents=50):
    """Rows (sample_index, Hz): 0=unvoiced, None=unknown/unavailable.
    Nearest timestamp within explicit tolerance; no reuse of prediction samples.
    Metrics retain missing predictions in denominators and report coverage.
    """
    _validate(reference);_validate(prediction)
    if type(tolerance_samples)!=int or tolerance_samples<0 or not 0<cents<600:raise ValueError("invalid tolerance")
    ticks=[t for t,_ in prediction]
    counts=dict(known=0,unknown=0,voiced=0,unvoiced=0,available=0,missing=0,
                voiced_detected=0,false_voiced=0,correct_unvoiced=0,raw_pitch_correct=0,
                raw_chroma_correct=0,octave_error=0)
    used=set();errors=[]
    for t,ref in reference:
        if ref is None:counts["unknown"]+=1;continue
        counts["known"]+=1;counts["voiced" if ref>0 else "unvoiced"]+=1
        i=bisect_left(ticks,t)
        nearby=[j for j in (i-1,i) if 0<=j<len(ticks) and abs(ticks[j]-t)<=tolerance_samples]
        j=min(nearby,key=lambda j:(abs(ticks[j]-t),ticks[j])) if nearby else None
        if j is not None and j in used:raise ValueError("ambiguous reuse of prediction timestamp")
        if j is not None:used.add(j)
        pred=prediction[j][1] if j is not None else None
        if pred is None:counts["missing"]+=1;continue
        counts["available"]+=1
        if ref==0:
            counts["false_voiced" if pred>0 else "correct_unvoiced"]+=1
        elif pred>0:
            counts["voiced_detected"]+=1
            e=1200*math.log2(pred/ref);errors.append(abs(e))
            correct=abs(e)<=cents;chroma=abs((e+600)%1200-600)<=cents
            counts["raw_pitch_correct"]+=int(correct)
            counts["raw_chroma_correct"]+=int(chroma)
            counts["octave_error"]+=int(chroma and not correct)
    def ratio(a,b):return counts[a]/counts[b] if counts[b] else None
    return {"counts":counts,"metrics":{"coverage":ratio("available","known"),
          "voicing_recall":ratio("voiced_detected","voiced"),"voicing_false_alarm":ratio("false_voiced","unvoiced"),
          "raw_pitch_accuracy":ratio("raw_pitch_correct","voiced"),"raw_chroma_accuracy":ratio("raw_chroma_correct","voiced"),
          "overall_accuracy":(counts["raw_pitch_correct"]+counts["correct_unvoiced"])/counts["known"] if counts["known"] else None,
          "median_abs_cents_both_voiced":statistics.median(errors) if errors else None},
          "unused_prediction_rows":len(prediction)-len(used),"tolerance_samples":tolerance_samples,"pitch_tolerance_cents":cents}
