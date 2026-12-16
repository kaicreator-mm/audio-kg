"""R49 caller admission/validation candidate. No renderer, grant issuer or publisher."""
from concurrent.futures import ThreadPoolExecutor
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
RESIDUAL_ROUTE='R49_SCALAR_BASE_LOCAL_RESIDUAL'
RESIDUAL_BASES={'G11':-1.5,'G12':-2.0}
TREATMENT_ROUTE='R49_SCALAR_BASE_REVIEWED_TRANSIENT'
TREATMENT_FOOTPRINT=[[3099878,3100382]]
TREATMENT_SOURCE=dict(source_sha256='180d3ddaaa1f46ec71c7dafc784d1f6510ab046c8a1252a4f28c47c49d16c5a2',pcm_sha256='4bf4a97bcdd4e47575f1038dcbdba75dd07b280c4612bf89ea6bd7bc9bf4c745',clock_id='bb81936125ea1386834ccbc7fde0e0a06378aa1b49dbaef5362d1040b6e325e4',frames=7819264,rate=44100,channels=2)
TREATMENT_EVIDENCE='feae0684685b2e819c93cb08e976e9a88a05b66fe1dffbeccf35fc16e03f610a'
TREATMENT_CAP_DB=0.57
TREATMENT_TOTAL_DB=2.57
RESIDUAL_ROUTES=(RESIDUAL_ROUTE,TREATMENT_ROUTE)
SCALAR_ARITHMETIC='FLOAT64_MULTIPLY_SINGLE_FLOAT32_ROUND'
PATHS={'projection':'song_assets/r49_authority_projection.py','gate':'song_assets/r49_candidate_gate.py','peak':'music_algorithms/r49_native_peak.py','meter':'music_algorithms/r44_candidates/p04_block_truepeak/block_truepeak.py','protection':'song_assets/r48_protection.py','caller':'song_assets/r49_staged_candidate.py','algorithm_init':'music_algorithms/__init__.py'}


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


def residual_contract(recipe):
    s=recipe['source'];n=s['frames'];m=recipe['map'];base=recipe['base_db']
    need(recipe['arm']=='R' and recipe['route'] in RESIDUAL_ROUTES and type(base) in (int,float) and base==RESIDUAL_BASES[recipe['slot']],'RESIDUAL_POLICY')
    need(recipe['ceiling_db']==-1 and recipe['max_cut_db']==3 and recipe['baseline_arithmetic']==SCALAR_ARITHMETIC and recipe['operation_span']==[[0,n]],'RESIDUAL_POLICY')
    need(m['source']==s and m['provenance']=='ACTUAL_REVIEWED_SOURCE_BOUND' and seal(m)==recipe['map_pin'],'RESIDUAL_MAP')
    need(type(recipe['protection_review']) is str and bool(recipe['protection_review']),'RESIDUAL_PROTECTION_REVIEW')
    e=recipe['scalar_exception']
    need(type(e.get('review')) is str and bool(e['review']),'RESIDUAL_SCALAR_REVIEW')
    expected=dict(source=s,arm='R',route=recipe['route'],base_db=base,operation_span=[[0,n]],baseline_arithmetic=SCALAR_ARITHMETIC,review=e['review'],version=recipe['version'])
    need(e==expected,'RESIDUAL_SCALAR_EXCEPTION')
    editable=spans(m['editable'],n);protected=spans(m['protected'],n);unknown=spans(m['unknown'],n)
    cursor=0
    for a,b in sorted(editable+protected+unknown):
        need(a==cursor,'RESIDUAL_PARTITION');cursor=b
    need(cursor==n,'RESIDUAL_PARTITION')
    fp=spans(recipe['footprint'],n)
    if recipe['route']==TREATMENT_ROUTE:
        treatment_contract(recipe,fp,protected)
    else:
        need(bool(fp) and covered(fp,editable),'PROTECTED_OR_UNKNOWN')
    return base,fp


def treatment_contract(recipe,fp,protected):
    """A reviewed intervention is not a change to semantic protection."""
    s=recipe['source'];t=recipe['treatment']
    need(recipe['slot']=='G12' and all(s.get(k)==v for k,v in TREATMENT_SOURCE.items()) and recipe['base_db']==-2,'TREATMENT_SOURCE')
    need(fp==TREATMENT_FOOTPRINT and covered(fp,protected),'TREATMENT_FOOTPRINT')
    need(type(t.get('review')) is str and bool(t['review']) and t['review']==recipe['protection_review'],'TREATMENT_REVIEW')
    expected=dict(source=s,slot='G12',arm='R',route=TREATMENT_ROUTE,footprint=fp,base_db=-2,local_cap_db=TREATMENT_CAP_DB,total_cap_db=TREATMENT_TOTAL_DB,kernel_pin=recipe['code_pins']['peak'],map_pin=recipe['map_pin'],evidence_sha256=TREATMENT_EVIDENCE,risk_disposition='REVIEWED_TOLERABLE_BOUNDED_EXPERIMENT',component_attribution='UNKNOWN_MIXED_PROTECTED',boundary_disposition='FULL_FOOTPRINT_AND_UNCERTAINTY_REVIEWED',purpose='PRIVATE_DEV_ONLY',review=t['review'],version=recipe['version'])
    need(t==expected,'TREATMENT_BINDING')


def residual_expected(x,recipe):
    """Exact bounded arithmetic shared by staged renderer and output recomputation."""
    import numpy as np
    from music_algorithms.r49_native_peak import _envelope,_regions,_merge,HALO,pcm_pin
    base,fp=residual_contract(recipe);s=recipe['source'];n=s['frames']
    need(x.dtype==np.dtype('<f4') and x.shape==(n,2) and pcm_pin(x)==s['pcm_sha256'] and np.isfinite(x).all(),'RESIDUAL_INPUT')
    g=_envelope(x,s['rate'],10**((-1-base)/20))
    need(np.isfinite(g).all() and np.all(g>0) and np.all(g<=1),'RESIDUAL_ENVELOPE')
    support=_regions(g<1);actual=_merge([[max(0,a-HALO),min(n,b+HALO)] for a,b in support])
    need(bool(support) and actual==fp,'FOOTPRINT_DRIFT_OR_PROTECTED')
    b=10**(base/20);combined=b*g
    need(np.all(combined>=10**(-3/20)) and np.all(combined<=1),'GAIN_BUDGET')
    if recipe['route']==TREATMENT_ROUTE:
        need(np.all(g>=10**(-TREATMENT_CAP_DB/20)) and np.all(combined>=10**(-TREATMENT_TOTAL_DB/20)),'TREATMENT_GAIN_BUDGET')
    scaled=x.astype(np.float64)*b
    baseline=scaled.astype('<f4');y=(scaled*g[:,None]).astype('<f4')
    need(np.isfinite(y).all() and np.array_equal(np.signbit(x),np.signbit(y)),'RESIDUAL_OUTPUT')
    need(float(np.max(np.abs(y.astype(np.float64)-baseline.astype(np.float64))))>1e-5,'SCALAR_ONLY')
    return baseline,y


def verify(snapshot,recipe,recipe_pin,now,loaded):
    """Pure, testable decision; synthetic snapshots cannot confer execution authority."""
    try:
        a=snapshot['ledger'];t=a['r49_successor_transition'];s=recipe['source'];n=s['frames'];arm=recipe['arm'];slot=recipe['slot']
        residual=arm=='R' and recipe['route'] in RESIDUAL_ROUTES
        treatment=residual and recipe['route']==TREATMENT_ROUTE
        need(seal(recipe)==recipe_pin and recipe['scope']==SCOPE and (residual or recipe['route']==ROUTES[arm]),'RECIPE')
        if treatment:
            activation=t.get('bounded_transient_treatment',{})
            need(activation.get('state')=='ACTIVE_SCOPED_ACTUAL_QUALIFICATION' and activation.get('version')==snapshot['version'] and activation.get('design_review')=='591/7764914675' and activation.get('implementation_review') and activation.get('slot')=='G12','TREATMENT_NOT_ACTIVATED')
        elif residual:
            activation=t.get('scalar_residual_route_activation',{})
            need(activation.get('state')=='ACTIVE_SCOPED_ACTUAL_QUALIFICATION' and activation.get('version')==snapshot['version'] and activation.get('design_review')=='591/7762087543' and activation.get('implementation_review'),'RESIDUAL_NOT_ACTIVATED')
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
        if residual:
            residual_contract(recipe)
            need(all(row.get(k)==recipe[k] for k in ('base_db','baseline_arithmetic','operation_span','scalar_exception','protection_review')),'RESIDUAL_QUALIFICATION_BINDING')
            if treatment:need(row.get('treatment')==recipe['treatment'],'TREATMENT_QUALIFICATION_BINDING')
        elif arm=='R':need(covered(fp,editable),'PROTECTED_OR_UNKNOWN')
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
        if residual:need(g.get('qualification_sha256')==seal(row),'RESIDUAL_GRANT_QUALIFICATION')
        need(sum(z['task']==592 and z['claim']==recipe['claim'] and z['state']=='RESERVED' for z in a['concurrency']['pending_claims'])==1,'CURRENT_CLAIM')
        return dict(state='PREFLIGHT_ELIGIBLE',execution_authority=False)
    except (KeyError,TypeError,ValueError,StopIteration,IndexError) as e:
        return dict(state='HOLD',reason=str(e),execution_authority=False)


def _version_pins(get,version):
    """Independent immutable-ref reads; get enforces the shared live deadline."""
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures={k:pool.submit(get,'/contents/pipelines/music-analysis/'+v+'?ref='+version) for k,v in PATHS.items()}
        return {k:f.result()['sha'] for k,f in futures.items()}


def live_preflight(recipe,pin):
    """Authenticated read-only currentness check. No injected callback, no side effects."""
    start=time.monotonic()
    def get(path,raw=False):
        left=20-(time.monotonic()-start);need(left>0,'LIVE_TIMEOUT')
        b=subprocess.check_output(['gh','api',REPO+path]+(['-H','Accept: application/vnd.github.raw+json'] if raw else []),timeout=left)
        return b if raw else json.loads(b)
    def refs():return {k:get('/git/ref/heads/'+v)['object']['sha'] for k,v in [('control',CONTROL),('version',VERSION)]}
    try:
        from .r49_authority_projection import LIVE_PATH,LIVE_QUERY,decode_live
        p=refs()
        left=20-(time.monotonic()-start);need(left>0,'LIVE_TIMEOUT')
        response=subprocess.check_output(['gh','api','graphql','-f','query='+LIVE_QUERY,
            '-f','full='+p['control']+':'+LEDGER,
            '-f','shadow='+p['control']+':'+LIVE_PATH],timeout=left)
        a=decode_live(json.loads(response),p['version'])['ledger']
        # Fail early when no exact grant; never need a media file to refuse.
        need(bool(a['r49_successor_transition']['source_route_grants']),'NO_CURRENT_GRANTS')
        deps=get('/issues/592/dependencies/blocked_by?per_page=100');need(len(deps)==1 and deps[0]['number']==591 and deps[0]['state']=='closed','NATIVE_DEPENDENCIES')
        need(592 in {z['number'] for z in get('/issues/591/dependencies/blocking?per_page=100')} and get('/issues/592')['state']=='open','NATIVE_TASK')
        root=pathlib.Path(__file__).resolve().parent.parent
        loaded={k:blob((root/v).read_bytes()) for k,v in PATHS.items()}
        pins=_version_pins(get,p['version'])
        need(refs()==p,'REF_DRIFT')
        need(time.monotonic()-start<20,'LIVE_TIMEOUT')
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
            reference=x
            if recipe.get('route') in RESIDUAL_ROUTES:
                reference,expected=residual_expected(x,recipe)
                need(expected.tobytes()==y.tobytes(),'RESIDUAL_EXPECTED_PCM')
            cursor=0
            for a,b in fp:
                need(reference[cursor:a].tobytes()==y[cursor:a].tobytes(),'OUTSIDE_FOOTPRINT');cursor=b
            need(reference[cursor:].tobytes()==y[cursor:].tobytes(),'OUTSIDE_FOOTPRINT')
            xx=x.astype(float);yy=y.astype(float);g=float(np.sum(xx*yy)/np.sum(xx*xx));need(np.isfinite(g) and np.max(np.abs(yy-g*xx))>1e-5,'SCALAR_ONLY')
        grid=20*math.log10(max(_meter(y),float(np.max(np.abs(y))),1e-30))
        p=subprocess.run(['ffmpeg','-hide_banner','-nostdin','-nostats','-threads','1','-f','f32le','-ar',str(rate),'-ac','2','-i','pipe:0','-af','ebur128=peak=true:framelog=verbose','-f','null','-'],input=y.tobytes(),capture_output=True,timeout=90,check=True)
        matches=re.findall(r'True peak:\s*\n\s*Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS',p.stderr.decode('utf-8','replace').rsplit('Summary:',1)[-1]);need(len(matches)==1,'EBU_MEASURE')
        ebu=float(matches[0]);need(grid<=-1 and ebu<=-1.1,'OUTPUT_PEAK')
        return dict(state='VALIDATED_IN_MEMORY',grid_db=grid,ebu_dbtp=ebu,output_pcm_sha256=pcm_pin(y),execution_authority=False,quality='NOT_ASSESSED')
    except (KeyError,TypeError,ValueError,OSError,subprocess.SubprocessError) as e:
        return dict(state='HOLD',reason=str(e),execution_authority=False)
