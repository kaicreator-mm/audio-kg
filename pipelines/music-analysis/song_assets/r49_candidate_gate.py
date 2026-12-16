"""R49 caller admission/validation candidate. No renderer, grant issuer or publisher."""
import hashlib
import json
import math
import pathlib
import re
import subprocess
import time

REPO='repos/kaicreator-mm/audio-kg'
CONTROL='control/audio-kg-admission'
VERSION='version/v0.2.0-r4.6'
LEDGER='docs/architecture/v020/v02/r4.6/implementation/CONTROLLER-AUTHORITY.json'
SCOPE='PRIVATE_DETERMINISTIC_NON_ML_DSP_TEST_MEDIA_ONLY'
ROUTES={'E':'E08_LINKED_UNIFORM_GAIN','R':'R49_NATIVE_LINKED_PEAK'}
PATHS={'gate':'song_assets/r49_candidate_gate.py','peak':'music_algorithms/r49_native_peak.py','meter':'music_algorithms/r44_candidates/p04_block_truepeak/block_truepeak.py','protection':'song_assets/r48_protection.py','caller':'song_assets/r49_staged_candidate.py','algorithm_init':'music_algorithms/__init__.py'}


def seal(x):
    return hashlib.sha256(json.dumps(x,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()


def blob(raw):
    return hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()


def need(ok,reason):
    if not ok:raise ValueError(reason)


def spans(rows,n):
    need(type(rows) is list and len(rows)<=4096,'SPANS')
    for i,row in enumerate(rows):
        need(type(row) is list and len(row)==2 and all(type(v) is int for v in row) and 0<=row[0]<row[1]<=n and (i==0 or rows[i-1][1]<=row[0]),'SPANS')
    return rows


def covered(rows,allowed):
    return all(any(c<=a<b<=d for c,d in allowed) for a,b in rows)


def disjoint(a,b):
    return all(y<=u or v<=x for x,y in a for u,v in b)


def verify(snapshot,recipe,recipe_pin,now,loaded):
    """Pure, testable decision; synthetic snapshots cannot confer execution authority."""
    try:
        a=snapshot['ledger'];t=a['r49_successor_transition'];s=recipe['source'];n=s['frames'];arm=recipe['arm'];slot=recipe['slot']
        need(seal(recipe)==recipe_pin and recipe['scope']==SCOPE and recipe['route']==ROUTES[arm],'RECIPE')
        need(a['generation']==2 and a['state']=='ACTIVE' and t['state']=='ACTIVE_SCOPED_R49' and t['dispatch_enabled'] is True,'CONTROLLER')
        need(snapshot['native_ready'] is True and snapshot['task']==592 and snapshot['version']==recipe['version'],'CURRENT_TASK')
        need(slot in t['initial_cohort'] and t['owner_scope']['state']=='OWNER_AUTHORIZED_CONDITIONAL_PRIVATE_DSP' and t['owner_scope']['receipt']=='591/7756623307','OWNER_SCOPE')
        need(any(z['slot']==slot and z['raw']==s['source_sha256'] and z['pcm']==s['pcm_sha256'] for z in t['owner_scope']['sources']),'SOURCE_ROSTER')
        need(s['role']=='G' and s['stream']=='a:0' and s['rate'] in (44100,48000) and s['channels']==2 and type(n) is int and s['rate']<=n<=300*s['rate'] and s['clock_id']==seal({k:v for k,v in s.items() if k!='clock_id'}),'SOURCE_CLOCK')
        need(recipe['ceiling_db']==-1 and recipe['max_cut_db']==3 and recipe['rollback']=='ORIGINAL_IMMUTABLE','POLICY')
        need(recipe['budget']=={'candidates':1,'max_seconds':120,'gpu_bytes':0},'BUDGET')
        need(recipe['code_pins']==loaded==snapshot['code_pins'] and set(loaded)==set(PATHS),'CODE_PINS')
        q=t.get('b01_actual_route_qualification',{});need(q.get('state')=='ACCEPT_SCOPED_ACTUAL_ROUTE' and q.get('version')==snapshot['version'] and q.get('independent_review'),'ROUTE_NOT_QUALIFIED')
        rows=[z for z in q['rows'] if z['slot']==slot and z['arm']==arm]
        need(len(rows)==1,'AMBIGUOUS_QUALIFICATION')
        row=rows[0];need(row['source']==s and row['route']==recipe['route'] and row['protection_review'] and row['map']==recipe['map'] and seal(row['map'])==recipe['map_pin'],'PROTECTION_BINDING')
        m=row['map'];need(m['source']==s and m['provenance']=='ACTUAL_REVIEWED_SOURCE_BOUND','MAP_PROVENANCE')
        editable=spans(m['editable'],n);protected=spans(m['protected'],n);unknown=spans(m['unknown'],n);fp=spans(recipe['footprint'],n)
        need(disjoint(editable,protected) and disjoint(editable,unknown) and fp==row['footprint'] and bool(fp),'FOOTPRINT_BINDING')
        if arm=='R':need(covered(fp,editable),'PROTECTED_OR_UNKNOWN')
        else:need(fp==[[0,n]] and recipe['gain_db']==-3 and row['common_scalar_exception_review'],'SCALAR_EXCEPTION')
        grants=t['source_route_grants']
        # A run ID is unique across the ledger; the remaining identity fields are checked below.
        exact=[z for z in grants if z['run_id']==recipe['run_id']]
        need(len(exact)==1,'AMBIGUOUS_OR_MISSING_RUN')
        g=exact[0];need(g['slot']==slot and g['arm']==arm,'RUN_SCOPE')
        # Only distinct, fully consumed history may coexist with the current grant.
        siblings=[z for z in grants if z['slot']==slot and z['arm']==arm]
        need(len({z['run_id'] for z in siblings})==len(siblings),'AMBIGUOUS_RUN_HISTORY')
        need(all(z is g or (z['state']=='CONSUMED' and z['remaining_candidates']==0) for z in siblings),'COMPETING_GRANT')
        need(g['state']=='IN_FLIGHT' and g['remaining_candidates']==1 and g['expires_unix']>now and g['recipe_sha256']==recipe_pin and g['run_id']==recipe['run_id'] and g['claim']==recipe['claim'] and g['version']==snapshot['version'] and g['destination']==recipe['destination'] and g['code_pins']==loaded and g['runtime_pin']==recipe['runtime_pin'],'CURRENT_GRANT')
        need(sum(z['task']==592 and z['claim']==recipe['claim'] and z['state']=='RESERVED' for z in a['concurrency']['pending_claims'])==1,'CURRENT_CLAIM')
        return dict(state='PREFLIGHT_ELIGIBLE',execution_authority=False)
    except (KeyError,TypeError,ValueError,StopIteration,IndexError) as e:
        return dict(state='HOLD',reason=str(e),execution_authority=False)


def live_preflight(recipe,pin):
    """Authenticated read-only currentness check. No injected callback, no side effects."""
    start=time.monotonic()
    def get(path,raw=False):
        left=20-(time.monotonic()-start);need(left>0,'LIVE_TIMEOUT')
        b=subprocess.check_output(['gh','api',REPO+path]+(['-H','Accept: application/vnd.github.raw+json'] if raw else []),timeout=left)
        return b if raw else json.loads(b)
    def refs():return {k:get('/git/ref/heads/'+v)['object']['sha'] for k,v in [('control',CONTROL),('version',VERSION)]}
    try:
        p=refs();raw=get('/contents/'+LEDGER+'?ref='+p['control'],True)
        need(blob(raw)==get('/contents/'+LEDGER+'?ref='+p['control'])['sha'],'LEDGER_BLOB');a=json.loads(raw)
        # Fail early when no exact grant; never need a media file to refuse.
        need(bool(a['r49_successor_transition']['source_route_grants']),'NO_CURRENT_GRANTS')
        deps=get('/issues/592/dependencies/blocked_by?per_page=100');need(len(deps)==1 and deps[0]['number']==591 and deps[0]['state']=='closed','NATIVE_DEPENDENCIES')
        need(592 in {z['number'] for z in get('/issues/591/dependencies/blocking?per_page=100')} and get('/issues/592')['state']=='open','NATIVE_TASK')
        root=pathlib.Path(__file__).resolve().parent.parent
        loaded={k:blob((root/v).read_bytes()) for k,v in PATHS.items()}
        pins={k:get('/contents/pipelines/music-analysis/'+v+'?ref='+p['version'])['sha'] for k,v in PATHS.items()}
        need(refs()==p,'REF_DRIFT')
        return verify(dict(p,ledger=a,task=592,native_ready=True,code_pins=pins),recipe,pin,time.time(),loaded)
    except (KeyError,TypeError,ValueError,OSError,subprocess.SubprocessError) as e:
        return dict(state='HOLD',reason=str(e),execution_authority=False)


def validate_output(x,y,rate,recipe):
    """In-memory candidate check only; must be followed by trusted staged readback."""
    import numpy as np
    from music_algorithms.r49_native_peak import _meter,pcm_pin
    try:
        s=recipe['source'];n=s['frames'];arm=recipe['arm'];fp=spans(recipe['footprint'],n)
        need(rate==s['rate'] and x.shape==y.shape==(n,2) and x.dtype==y.dtype==np.dtype('<f4') and pcm_pin(x)==s['pcm_sha256'] and np.isfinite(x).all() and np.isfinite(y).all(),'OUTPUT_GEOMETRY')
        need(np.array_equal(np.signbit(x),np.signbit(y)) and np.all(np.abs(y)<=np.abs(x)),'ATTENUATION')
        gain=np.divide(y,x,out=np.ones_like(x),where=np.abs(x)>1e-7);valid=np.abs(x)>1e-7;both=valid.all(axis=1)
        need(np.all(gain[valid]>=10**(-3/20)-2e-7) and np.all(np.abs(gain[both,0]-gain[both,1])<=2e-7),'LINKED_GAIN')
        if arm=='E':need(np.array_equal(y,(x.astype(float)*10**(-3/20)).astype('<f4')),'SCALAR_BASELINE')
        else:
            cursor=0
            for a,b in fp:
                need(x[cursor:a].tobytes()==y[cursor:a].tobytes(),'OUTSIDE_FOOTPRINT');cursor=b
            need(x[cursor:].tobytes()==y[cursor:].tobytes(),'OUTSIDE_FOOTPRINT')
            xx=x.astype(float);yy=y.astype(float);g=float(np.sum(xx*yy)/np.sum(xx*xx));need(np.isfinite(g) and np.max(np.abs(yy-g*xx))>1e-5,'SCALAR_ONLY')
        grid=20*math.log10(max(_meter(y),float(np.max(np.abs(y))),1e-30))
        p=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-nostats','-threads','1','-f','f32le','-ar',str(rate),'-ac','2','-i','pipe:0','-af','ebur128=peak=true:framelog=verbose','-f','null','-'],input=y.tobytes(),capture_output=True,timeout=90,check=True)
        matches=re.findall(r'True peak:\s*\n\s*Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS',p.stderr.decode('utf-8','replace').rsplit('Summary:',1)[-1]);need(len(matches)==1,'EBU_MEASURE')
        ebu=float(matches[0]);need(grid<=-1 and ebu<=-1.1,'OUTPUT_PEAK')
        return dict(state='VALIDATED_IN_MEMORY',grid_db=grid,ebu_dbtp=ebu,output_pcm_sha256=pcm_pin(y),execution_authority=False,quality='NOT_ASSESSED')
    except (KeyError,TypeError,ValueError,OSError,subprocess.SubprocessError) as e:
        return dict(state='HOLD',reason=str(e),execution_authority=False)
