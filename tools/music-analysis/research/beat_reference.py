"""Candidate beat evaluation, separate from chord and lyrics references."""
from paired_contracts import check
def validate_times(times,duration):
    check(isinstance(times,list) and len(times)<=2000 and all(type(t) is int and 0<=t<duration for t in times),'time bounds')
    check(all(a<b for a,b in zip(times,times[1:])),'strict event order')
def compare(reference,prediction,duration,tolerance_ms=70):
    check(type(duration) is int and 0<duration<=600000 and type(tolerance_ms) is int and 0<=tolerance_ms<=200,'metric bounds')
    validate_times(reference,duration);validate_times(prediction,duration)
    # Ordered one-to-one maximum-cardinality matching; never credit a predicted
    # event twice. No metrical-level correction or downbeat inference.
    i=j=hits=0
    while i<len(reference) and j<len(prediction):
        a,b=reference[i],prediction[j]
        if b<a-tolerance_ms:j+=1
        elif a<b-tolerance_ms:i+=1
        else:hits+=1;i+=1;j+=1
    n,m=len(reference),len(prediction)
    return {'reference_count':n,'prediction_count':m,'matched':hits,'missed':n-hits,'false_events':m-hits,'precision':hits/m if m else None,'recall':hits/n if n else None,'f1':2*hits/(n+m) if n+m else None,'tolerance_ms':tolerance_ms,'acceptedClaims':0}
