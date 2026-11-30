"""Prospective synthetic route proposal; diagnostics are not confidence."""
import math
from paired_contracts import check
from reference_metrics import normalize
def diagnostic(x):
    check(set(x)=={'text','target_chars','letter_marks','nonempty_span_s','duration_s','nonempty_segments','repeated_segments'},'diagnostic shape')
    n,t,seg,rep=(x[k] for k in ('letter_marks','target_chars','nonempty_segments','repeated_segments'))
    check(isinstance(x['text'],str) and all(type(v) is int and v>=0 for v in (n,t,seg,rep)) and t<=n and rep<=seg,'counts')
    d,s=x['duration_s'],x['nonempty_span_s']
    check(isinstance(d,(int,float)) and isinstance(s,(int,float)) and math.isfinite(d) and math.isfinite(s) and 0<d<=600 and 0<=s<=d,'span')
    text=bool(normalize(x['text']))
    check(not text or seg>0,'text without segment')
    return (int(text and n>0),t/n if n else 0,s/d,1-rep/seg if seg else 0)
def route(omni,whisper=None):
    a=diagnostic(omni)
    if not a[0]:decision='VOCAL_REVIEW_AND_COMPARE'
    elif a[1]>=.8 and a[2]>=.65 and a[3]>=.75:decision='OMNI_ONLY_CANDIDATE'
    else:decision='COMPARE_FALLBACK'
    # Same ranking for dual and triggered comparison; no oracle/reference use.
    dual=None
    if whisper is not None:
        b=diagnostic(whisper)
        check(omni['duration_s']==whisper['duration_s'],'paired duration')
        dual='whisper' if b>a else 'omni'
    return {'route':decision,'dual_choice':dual,'conditional_choice':'omni' if decision=='OMNI_ONLY_CANDIDATE' else dual,'authority':'RESEARCH_ONLY'}
