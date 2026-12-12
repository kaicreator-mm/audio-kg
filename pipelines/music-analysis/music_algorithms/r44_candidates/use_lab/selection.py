"""Constraint-first, synthetic-only recipe selection. No real-source dispatcher.

Known observations and user-requested targets are separate from evaluator truth.
Only fixed generated cases are executed here. No authority or quality promotion.
"""
import argparse
import json
from pathlib import Path
import numpy as np
import workflows as w

HERE=Path(__file__).resolve().parent
BASE='74b55b982aa467ec210c9b7822e14dabef04a745'

def choose(rows,limits,objective):
    """Conjunctive numeric constraints; no absent/NaN/bool metric can pass.

    limits maps metric -> (lower,upper), None denotes an open bound.
    objective is a metric to minimize, with deterministic name tie-break.
    Never scores a refused branch. Returns disposition and all rejection reasons.
    """
    def number(v):return type(v) in (int,float) and np.isfinite(v)
    if not limits or not objective:raise ValueError('explicit constraints/objective required')
    for name,(lo,hi) in limits.items():
        if (lo is None and hi is None) or any(v is not None and not number(v) for v in (lo,hi)) or (lo is not None and hi is not None and lo>hi):raise ValueError('invalid bound '+name)
    seen=set();eligible=[];decisions=[]
    for row in rows:
        name=row['route'];m=row['metrics'];reasons=[]
        if not isinstance(name,str) or not name or name in seen:raise ValueError('duplicate or invalid route')
        seen.add(name)
        if row['complete'] is not True:reasons.append('INCOMPLETE')
        for key,(lo,hi) in limits.items():
            v=m.get(key)
            if not number(v):reasons.append('UNKNOWN:'+key)
            elif (lo is not None and v<lo) or (hi is not None and v>hi):reasons.append('BOUND:'+key)
        if not number(m.get(objective)):reasons.append('UNKNOWN_OBJECTIVE:'+objective)
        if not reasons:eligible.append((m[objective],name))
        decisions.append({'route':name,'reasons':reasons})
    return {'status':'SELECTED_SYNTHETIC' if eligible else 'NO_FEASIBLE_ROUTE','selected':min(eligible)[1] if eligible else None,'constraints':{k:list(v) for k,v in limits.items()},'objective':objective,'decisions':decisions,'quality':'NOT_ASSESSED','execution_authority':False}

def row(name,ok,**m):return {'route':name,'complete':bool(ok),'metrics':m}
def db(a,b):return float(20*np.log10(max(a,1e-12)/max(b,1e-12)))

def repair(lab,i,lazy=True):
    """Fit alternatives on actual available context; withhold two observed gaps.
    The true hidden gap is never consulted until AFTER selecting a route.
    """
    n=w.N;t=np.arange(n)/w.RATE;f=[220.,300.,440.,300.][i];a=16000;length=[24,64,128,64][i];b=a+length
    # Fourth fixture is noise, not an adequate harmonic model.
    x=(.23*np.sin(2*np.pi*f*t)+.06*np.cos(4*np.pi*f*t)).astype('f4')
    if i==3:x+=(.075*np.random.default_rng(303).normal(size=n)).astype('f4')
    damaged=x.copy();damaged[a:b]=0
    # Inputs for validation and production are separate; validation windows
    # include their own complete context and are disjoint from the real gap.
    cases=[a-2048,b+2048];routes={'am':('p05.harmonic_am_gap',(f,2,256)),'pencil':('p05.matrix_pencil_gap',(256,4))}
    if length<=32:routes['pchip']=('p05.pchip_gap',())
    rows=[];outputs={};case=f'repair-select-{i}'
    for name,(ident,args) in routes.items():
        errors=[];ok=True
        for j,s in enumerate(cases):
            v=damaged.copy();v[s:s+length]=0
            y,good=lab.call(case,name+f'-heldout{j}',ident,v,s,s+length,*args)
            if not good:ok=False;break
            if not np.array_equal(y[:s],v[:s]) or not np.array_equal(y[s+length:],v[s+length:]):raise ValueError('heldout exterior')
            errors.append(w.err(y[s:s+length],damaged[s:s+length])/max(w.rms(damaged[s:s+length]),1e-8))
        rows.append(row(name,ok,**({'worst_heldout_nrmse':max(errors),'exterior_error':0.} if ok else {})))
    # Validation-only ordering; test actual render in that order, without
    # hidden truth. The eager comparator renders every eligible candidate.
    limits={'worst_heldout_nrmse':(0.,.08),'exterior_error':(0.,0.)}
    ranking=choose(rows,limits,'worst_heldout_nrmse')
    eligible={d['route'] for d in ranking['decisions'] if not d['reasons']}
    ordered=sorted((r['metrics']['worst_heldout_nrmse'],r['route']) for r in rows if r['route'] in eligible)
    actual=[]
    for _,name in ordered:
        ident,args=routes[name];y,ok=lab.call(case,name+'-actual',ident,damaged,a,b,*args)
        outside=bool(np.array_equal(y[:a],damaged[:a]) and np.array_equal(y[b:],damaged[b:]));metrics=next(r['metrics'] for r in rows if r['route']==name).copy();metrics['exterior_error']=0. if outside else 1.
        actual.append(row(name,ok,**metrics));outputs[name]=y
        if lazy and ok and outside:break
    decision=choose(actual,limits,'worst_heldout_nrmse')
    y=outputs.get(decision['selected'],damaged)
    # Independent evaluation only; counterfactual hidden event leaves observed PCM unchanged.
    hidden=x.copy();hidden[a:b]+=(.09*np.sin(2*np.pi*7100*np.arange(length)/w.RATE)).astype('f4')
    return {'case':case,'gap_frames':length,'routes':rows,'validation_decision':ranking,'rendered_routes':actual,'decision':decision,'before_rmse':w.err(damaged[a:b],x[a:b]),'after_rmse':w.err(y[a:b],x[a:b]),'hidden_event_rmse':w.err(y[a:b],hidden[a:b]),'output':w.fp(y),'no_change':bool(np.array_equal(y,damaged))}

def local_blend(x,y,start,end,fade):
    """Explicit support; convex blend, exact original outside, zero endpoint gain.

    This is a composite edit, not evidence of unchanged phase inside support.
    """
    w.validate_pcm(x);w.validate_pcm(y)
    if any(type(v) is not int for v in (start,end,fade)) or not (0<=start<end<=len(x) and 2<=fade and 2*fade<end-start):raise ValueError('invalid local blend support')
    gain=np.ones(end-start);ramp=.5-.5*np.cos(np.pi*np.arange(fade)/(fade-1));gain[:fade]=ramp;gain[-fade:]=ramp[::-1]
    z=x.copy();z[start:end]=(x[start:end].astype(float)+(y[start:end].astype(float)-x[start:end])*gain).astype('f4');w.validate_pcm(z)
    return z

def vocal(lab,i):
    """Select a dynamics order using a requested attenuation and PCM mask.
    All candidates have identical input; final protected samples are checked,
    not merely the output of the first stage. No implicit restoration splice.
    """
    t=np.arange(w.N)/w.RATE;f=[196.,220.,261.63,220.,220.][i];x=(.14*np.sin(2*np.pi*f*t)+.05*np.sin(4*np.pi*f*t)).astype('f4')
    a,b=19000,21000;x[a:b]+=(w.tone(6500,.22,n=b-a)*np.hanning(b-a)).astype('f4');burst=slice(a,b);voice=np.r_[0:a,b:w.N];protect=slice(32000,33000)
    ds=w.step('p04.relative_energy_deess',w.relative_deess.Settings(absolute_db=-40,relative_db=-12,ratio=4,max_cut_db=12));comp=w.step('p04.sliding_peak_compressor',settings=w.r44_peak_compressor.Settings(threshold_db=-19,ratio=3,attack_ms=3,release_ms=80))
    case=f'vocal-select-{i}';rows=[];outputs={};full={};edits=[]
    for name,steps in [('deess-compress',[ds,comp]),('compress-deess',[comp,ds]),('compress-only',[comp]),('deess-only',[ds])]:
        y,ok=lab.chain(case,name,x,steps);outputs[name]=y;full[name]=(y,ok)
        # Band projection over the explicit burst, not phonetic truth.
        attenuation=db(w.amp(x[burst],6500),w.amp(y[burst],6500))
        rows.append(row(name,ok,burst_cut_db=attenuation,voiced_level_delta_db=abs(db(w.rms(y[voice]),w.rms(x[voice]))),protected_rmse=w.err(y[protect],x[protect]),sample_peak=w.peak(y)))
    # Render once, then localize an already measured alternative. A strict
    # support is user supplied, never inferred from the evaluator reference.
    for name in ('deess-compress','compress-deess'):
        y,ok=full[name];label='local-'+name
        if not ok:rows.append(row(label,False));continue
        s,e,fade=a-480,b+480,480
        z=local_blend(x,y,s,e,fade);outputs[label]=z
        exact=bool(np.array_equal(z[:s],x[:s]) and np.array_equal(z[e:],x[e:]));assert exact
        edits.append({'route':label,'parent_route':name,'source':w.fp(x),'processed':w.fp(y),'output':w.fp(z),'support':[s,e],'fade_frames':fade,'outside_exact':exact,'edge_delta':float(max(abs(float(z[s])-float(x[s])),abs(float(z[e-1])-float(x[e-1]))))})
        rows.append(row(label,True,burst_cut_db=db(w.amp(x[burst],6500),w.amp(z[burst],6500)),voiced_level_delta_db=abs(db(w.rms(z[voice]),w.rms(x[voice]))),protected_rmse=w.err(z[protect],x[protect]),sample_peak=w.peak(z)))
    limits={'burst_cut_db':(30. if i==4 else 7.,None),'voiced_level_delta_db':(0.,4.),'sample_peak':(0.,.6),'protected_rmse':(0.,0. if i>=3 else .08)}
    decision=choose(rows,limits,'voiced_level_delta_db');y=outputs.get(decision['selected'],x)
    return {'case':case,'routes':rows,'decision':decision,'output':w.fp(y),'no_change':bool(np.array_equal(y,x)),'strict_protection':i>=3,'local_edits':edits}

def mix(lab,i):
    """Compare same-clock stems against explicit peak and retention bounds.
    Share the identical carved prefix across tails, never skip final meter.
    """
    f=[375,500,625,500][i];lead=w.tone(f,.32).astype('f4');bg=(w.tone(f,.22)+w.tone(3000,.2)).astype('f4');case=f'mix-select-{i}';rows=[];outputs={}
    carved,good=lab.call(case,'shared-carve','p04.spectral_carve',bg,lead,2.,18.,1024)
    for label,back,pre in [('plain',bg,True),('carved',carved,good)]:
        if not pre:continue
        mid,ok=lab.call(case,label+'-mix','p04.priority_peak_mix',lead,back,.45,960)
        if not ok:continue
        for tail,lim in [('local',w.step('p04.oversampled_domain_limit',.4,120,480)),('global',w.step('p04.uniform_peak_headroom',20*np.log10(.4)))]:
            name=label+'-'+tail;y,ok=lab.chain(case,name,mid,[lim,w.step('p04.tpdf_dither',16,88+i)]);outputs[name]=y
            retention=w.amp(y,3000)/w.amp(bg,3000)
            rows.append(row(name,ok,final_grid16=w.grid(y),nonoverlap_retention=retention,loss=1-retention,overlap_amp=w.amp(y,f)))
    # The strict negative must stop rather than returning an unqualified render.
    limits={'final_grid16':(0.,.4),'nonoverlap_retention':(.95 if i==3 else .30,1.01)}
    decision=choose(rows,limits,'loss');y=outputs.get(decision['selected'])
    return {'case':case,'routes':rows,'decision':decision,'output':w.fp(y) if y is not None else None,'strict_retention':i==3}

def run():
    lab=w.Lab();cases=[f(lab,i) for f,count in ((repair,4),(vocal,5),(mix,4)) for i in range(count)]
    return {'format':'audio-kg-r44-use-selection/1','base_head':BASE,'scope':'GENERATED_FIXTURES_ONLY','quality':'NOT_ASSESSED','execution_authority':False,'recipe_sha256':w.sha(Path(__file__).read_bytes()),'prior_receipt_sha256':w.sha((HERE/'RESULTS.json').read_bytes()),'catalog_sha256':w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()),'association_sha256':w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()),'cases':cases,'calls':lab.rows,'unique_algorithms':sorted({r['candidate'] for r in lab.rows})}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['run','verify','query']);p.add_argument('case',nargs='?');a=p.parse_args()
    if a.action=='run':out=run()
    else:
        stored=json.loads((HERE/'SELECTION-RESULTS.json').read_text())
        if a.action=='verify':
            assert run()==stored;out={'exact_replay':True,'calls':len(stored['calls']),'cases':len(stored['cases'])}
        else:
            if stored['recipe_sha256']!=w.sha(Path(__file__).read_bytes()) or stored['catalog_sha256']!=w.sha((w.ROOT/'CAPABILITIES.json').read_bytes()) or stored['association_sha256']!=w.sha((w.ROOT/'ASSOCIATIONS.json').read_bytes()) or stored['prior_receipt_sha256']!=w.sha((HERE/'RESULTS.json').read_bytes()):raise ValueError('stale receipt')
            lab=w.Lab()
            for r in stored['calls']:
                c=lab.related[r['candidate']]
                if r['source']!=c['source'] or r['catalog_entry_sha256']!=c['catalog_entry_sha256']:raise ValueError('stale route')
            out=next(c for c in stored['cases'] if c['case']==a.case)
    print(json.dumps(out,indent=2,allow_nan=False))
