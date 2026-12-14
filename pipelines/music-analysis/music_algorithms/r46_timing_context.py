"""Explicit context-relative timing plan; never infer real vocal timing."""
import hashlib,json
import numpy as np
from .r46_microtiming import digest,generated_clock,render_generated

def canon(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def seal(v):return hashlib.sha256(canon(v)).hexdigest()
def refuse(reason):return dict(state='ABSTAIN',reason=reason,execution_authority=False)

def plan_generated(x,context,context_sha256,*,authorize_context=None,generated_dev=False):
    if generated_dev is not True:return refuse('GENERATED_SCOPE')
    try:
        if seal(context)!=context_sha256:return refuse('CONTEXT_PIN')
        if set(context)!=set(('source_sha256','clock_id','rate','support','protected','beat_state','beat_anchors','events','role','intent')):return refuse('CONTEXT_FIELDS')
        if type(context['rate']) is not int or context['rate']!=48000:return refuse('SAMPLE_RATE')
        if context['source_sha256']!=digest(x):return refuse('SOURCE_BINDING')
        if context['clock_id']!=generated_clock(x,context['rate']):return refuse('CLOCK_BINDING')
        if context['role']!='GENERATED_EXPLICIT_CONTEXT' or context['intent']!='RELATIVE_MICROTIMING':return refuse('CONTEXT_ROLE')
        if context['beat_state']!='EXPLICIT_ANCHORS':return refuse('UNKNOWN_BEAT_PHASE')
        a,b=context['support'];beats=context['beat_anchors'];events=context['events']
        if not (type(a) is int and type(b) is int and 0<=a<b<=len(x) and 24000<=b-a<=144000):return refuse('SUPPORT')
        if not isinstance(beats,list) or not 1<=len(beats)<=3 or any(type(k) is not int or not a+480<=k<b-480 for k in beats) or beats!=sorted(set(beats)):return refuse('BEAT_GEOMETRY')
        if not isinstance(events,list) or not 1<=len(events)<=4-len(beats):return refuse('EVENT_GEOMETRY')
        pairs=[(k,k) for k in beats]
        for event in events:
            if set(event)!=set(('source','beat','reference_offset')):return refuse('EVENT_FIELDS')
            s,k,o=(event[i] for i in ('source','beat','reference_offset'))
            if any(type(i) is not int for i in (s,k,o)) or k not in beats or abs(o)>24000:return refuse('EVENT_GEOMETRY')
            t=k+o
            if not a+480<=s<b-480 or not a+480<=t<b-480 or abs(t-s)>1920:return refuse('EDIT_BOUND')
            pairs.append((s,t))
        pairs.sort()
        if any(t2-t1<5761 or s2-s1<5761 for (s1,t1),(s2,t2) in zip(pairs,pairs[1:])):return refuse('ANCHOR_CONFLICT')
        try:ok=callable(authorize_context) and authorize_context(context_sha256,json.loads(canon(context))) is True
        except Exception:ok=False
        if not ok:return refuse('CONTEXT_AUTHORITY')
        if all(s==t for s,t in pairs):return dict(state='NO_CHANGE',execution_authority=False,context_sha256=context_sha256)
        return dict(state='PLAN_GENERATED',execution_authority=False,context_sha256=context_sha256,clock_id=context['clock_id'],rate=context['rate'],source_sha256=context['source_sha256'],support=[a,b],protected=context['protected'],anchors=[list(z) for z in pairs])
    except (TypeError,KeyError,ValueError,IndexError):return refuse('CONTEXT_GEOMETRY')

def _peak_freq(x):
    if len(x)<8192 or np.sqrt(np.mean(x.astype(float)**2))<.005:return None
    z=x[(len(x)-8192)//2:(len(x)-8192)//2+8192].astype(float)
    spec=np.abs(np.fft.rfft(z*np.hanning(len(z)),n=65536))
    k=int(np.argmax(spec[110:2458])+110)
    if k<=110 or k>=2457:return None
    v=np.log(np.maximum(spec[k-1:k+2],1e-20));den=v[0]-2*v[1]+v[2]
    return (k+(.5*(v[0]-v[2])/den if den<0 else 0))*48000/65536

def assess(x,y,plan):
    if plan['rate']!=48000 or plan['clock_id']!=generated_clock(x,plan['rate']):return refuse('CLOCK_BINDING')
    a,b=plan['support'];pairs=plan['anchors'];h=480
    l=r=a;errors=[];seams=[]
    for s,t in pairs+[[b+h,b+h]]:
        i,j,u,v=l,s-h,r,t-h
        if min(j-i,v-u)<8192:return refuse('PITCH_WITNESS_SHORT')
        f,g=_peak_freq(x[i:j]),_peak_freq(y[u:v])
        if f is None or g is None:return refuse('PITCH_WITNESS_UNKNOWN')
        errors.append(float(abs(1200*np.log2(g/f))))
        # Measured first-difference change, not a claim about listening quality.
        seams.extend([float(np.max(np.abs(np.diff(y[u:u+240].astype(float))-np.diff(x[i:i+240].astype(float))))),float(np.max(np.abs(np.diff(y[v-240:v].astype(float))-np.diff(x[j-240:j].astype(float)))))])
        l=s+h+1;r=t+h+1
    return dict(state='PASS' if max(errors)<=10 and max(seams)<=.04 else 'HOLD',pitch_error_cents=errors,max_seam_edit_step=max(seams),metric_scope='STATIONARY_GENERATED_GAP_WITNESS',execution_authority=False)

def compare_generated(x,context,context_sha256,*,authorize_context,authorize_curve,generated_dev=False):
    plan=plan_generated(x,context,context_sha256,authorize_context=authorize_context,generated_dev=generated_dev)
    if plan['state']!='PLAN_GENERATED':return x.copy(),plan
    options=[];valid=[]
    for route in ('WSOLA','PV'):
        # Each route gets its own source and plan copy. A failed backend cannot
        # contaminate the next candidate or the original rollback bytes.
        stage='RENDER'
        try:
            y,r=render_generated(x.copy(),rate=plan['rate'],clock_id=plan['clock_id'],expected_sha256=plan['source_sha256'],support=plan['support'].copy(),anchors=json.loads(canon(plan['anchors'])),protected=json.loads(canon(plan['protected'])),authorize=authorize_curve,generated_dev=True,route=route)
            stage='ASSESS'
            m=assess(x.copy(),y.copy(),json.loads(canon(plan))) if r['state']=='RENDERED_GENERATED' else None
            if m and m['state']=='PASS':valid.append((max(m['pitch_error_cents']),m['max_seam_edit_step'],route,y))
            options.append(dict(route=route,render=r,measurement=m))
        except Exception as exc:
            options.append(dict(route=route,render=refuse('ROUTE_EXCEPTION'),measurement=None,exception_stage=stage,exception_type=type(exc).__name__))
    if not valid:return x.copy(),dict(state='ABSTAIN',reason='NO_ELIGIBLE_ROUTE',options=options,plan=plan,execution_authority=False)
    p,s,route,y=min(valid,key=lambda v:(v[0],v[1],v[2]))
    return y,dict(state='RENDERED_GENERATED',selected=route,options=options,plan=plan,execution_authority=False,quality='NOT_ASSESSED')
