"""R5 C01 symbolic proposal only. No adapter execution or edit authority."""
import hashlib
import json
import math


def seal(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,allow_nan=False).encode()).hexdigest()


def span(s,n):
    if not isinstance(s,list) or len(s)!=2 or any(type(x) is not int for x in s) or not 0<=s[0]<s[1]<=n:
        raise ValueError('NATIVE_SUPPORT')
    return s


def pin(s):
    return isinstance(s,str) and len(s)==64 and all(c in '0123456789abcdef' for c in s)


def propose(acoustic, vocal=None, *, ceiling_db=-1.0):
    """Consume native B01 map and optional B02 whole-song packet, never render.

    Missing/uncertain intent or protection produces a blocked hypothesis, not an
    executable node. Peak target is an explicit engineering constraint, not
    a perceived-quality target. No invented pitch, timing or timbre target.
    """
    if type(ceiling_db) not in (float,int) or not math.isfinite(ceiling_db) or not -6<=ceiling_db<=-1:
        raise ValueError('CEILING')
    src=acoustic['source_pcm_sha256']; clock=acoustic['clock_id']; geom=acoustic['geometry']; n=geom['frames']; rate=geom['rate']
    if acoustic['schema']!='r5-b01-v1' or not pin(src) or not isinstance(clock,str) or not clock or type(n) is not int or type(rate) is not int or rate not in (44100,48000) or geom['channels']!=2 or not rate<=n<=300*rate:
        raise ValueError('SOURCE_BINDING')
    evidence=[]; ids=set()
    def add(event,offset,size,digest,child_clock,origin):
        e=dict(event); eid=e.pop('id')
        if not pin(eid) or seal(e)!=eid or e['source_pcm_sha256']!=digest or e['clock_id']!=child_clock:
            raise ValueError('EVENT_BINDING')
        a,b=span(e['support'],size); c,d=span(e['halo'],size)
        if not c<=a<b<=d: raise ValueError('HALO')
        key=(origin,offset,eid)
        if key in ids: raise ValueError('DUPLICATE_EVENT')
        ids.add(key)
        evidence.append(dict(id=eid,origin=origin,offset=offset,family=e['family'],status=e['status'],intent=e['intent'],protection=e['protection'],support=[a+offset,b+offset],halo=[c+offset,d+offset]))
    for e in acoustic['events']: add(e,0,n,src,clock,'B01')
    vocal_state='MISSING'
    if vocal is not None:
        if vocal['schema']!='r5-b02-song-packet-v1' or vocal['source_pcm_sha256']!=src or vocal['clock_id']!=clock or vocal['geometry']!=geom:
            raise ValueError('VOCAL_BINDING')
        vocal_state=vocal['state']; cursor=0
        for child in vocal['chunks']:
            a,b=span(child['native_support'],n)
            if a!=cursor or b-a>30*rate or child['local_to_native_offset']!=a: raise ValueError('CHUNK_CLOCK')
            obs=child['observation']; digest=child['child_pcm_sha256']; cid=child['child_clock_id']
            if obs['geometry']!=dict(rate=rate,frames=b-a,channels=2) or obs['source_pcm_sha256']!=digest or obs['clock_id']!=cid: raise ValueError('CHILD_BINDING')
            for e in obs['events']: add(e,a,b-a,digest,cid,'B02')
            cursor=b
        if vocal_state in ('OBSERVATION','PARTIAL') and cursor!=n: raise ValueError('CHUNK_COVERAGE')
    peak=acoustic.get('peak_measurement'); value=None
    if peak is not None:
        if peak['pcm_sha256']!=src or any(peak[k]!=geom[k] for k in ('rate','frames','channels')): raise ValueError('PEAK_BINDING')
        value=peak.get('conservative_peak_db')
        if value is not None and (type(value) not in (float,int) or not math.isfinite(value)): raise ValueError('PEAK_VALUE')
    nodes=[]; held=[]
    def hold(kind, rows, reason):
        held.append(dict(capability=kind,reason=reason,evidence=rows))
    if value is None:
        hold('MIX_HEADROOM',[],'PEAK_MEASUREMENT_UNKNOWN')
    elif value>ceiling_db-.1:
        rows=[e for e in evidence if e['origin']=='B01' and e['family'] in ('true_peak','decoded_overunity')]
        gain=-max(0.,value-ceiling_db+.2)
        if gain < -3:
            hold('MIX_HEADROOM',rows,'REQUIRED_SCALAR_EXCEEDS_3_DB')
        else:
            nodes.append(dict(id='scalar-baseline',capability='MIX_LINKED_SCALAR_GAIN',goal='ENGINEERING_HEADROOM',evidence=rows,support=[0,n],halo=[0,n],parameters=dict(proposed_gain_db=gain,max_abs_gain_db=3.0,ceiling_db=ceiling_db),depends_on=[],conflicts=['all overlapping edits'],predicted_effect='reduce measured peak; not perceptual improvement',preconditions=['exact source-bound C02 qualification','reviewed scalar-relative protection baseline'],postconditions=['native geometry','remeasure peak','matched-loudness comparison'],resource_cost='ONE_BOUNDED_RENDER_IF_QUALIFIED',rollback='immutable original',state='PROPOSAL_ONLY_HOLD'))
    families={'transient':'LOCAL_REPAIR','plateau':'CLIPPING_REPAIR','dropout_candidate':'DROPOUT_REPAIR','dc':'OFFSET_REPAIR','noise':'NOISE_REPAIR','pitch':'VOCAL_PITCH','vibrato':'VOCAL_VIBRATO','breath':'VOCAL_BREATH','diction':'VOCAL_DICTION','timing':'VOCAL_TIMING'}
    for family,cap in families.items():
        rows=[e for e in evidence if e['family']==family]
        if rows: hold(cap,rows,'CONTEXT_TARGET_PROTECTION_OR_QUALIFIED_ROUTE_REQUIRED')
    # B02 phrase/dynamic measurements are vocal context. Do not drop them
    # from the capability inventory or confuse B01 mix dynamics with vocal intent.
    phrase_rows=[e for e in evidence if e['origin']=='B02' and e['family'] in ('phrasing','dynamics')]
    if phrase_rows: hold('VOCAL_DYNAMICS',phrase_rows,'CONTEXT_TARGET_PROTECTION_OR_QUALIFIED_ROUTE_REQUIRED')
    if vocal_state!='OBSERVATION': hold('VOCAL_EXPRESSION',[],'VOCAL_PACKET_'+vocal_state)
    # Context-only measurements do not create processing nodes. A missing noise
    # reference stays explicit but does not force a needless noise treatment.
    actionable=[h for h in held if h['capability'] not in ('NOISE_REPAIR','VOCAL_EXPRESSION')]
    decision='HOLD' if nodes or actionable or vocal_state!='OBSERVATION' else 'NO_CHANGE'
    out=dict(schema='r5-c01-symbolic-v1',source_pcm_sha256=src,clock_id=clock,geometry=geom,acoustic_pin=seal(acoustic),vocal_pin=seal(vocal) if vocal is not None else None,vocal_state=vocal_state,decision=decision,nodes=nodes,held=held,observed_events=len(evidence),constraints=dict(max_stages=4,render_attempts=0,overlap='SERIALIZE_AND_REOBSERVE_OR_REJECT',join='D01_E01_EXACT_C02_SOURCE_INTENT_PROTECTION_ADMISSION_REQUIRED'),execution_authority=False,edit_eligible=False)
    out['proposal_id']=seal(out)
    return out
