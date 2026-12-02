"""Concrete CPU-side phase helpers; no GPU or production dispatch.
Every helper keeps the R20 adapter contract, returning exactly
{runtime, terminal, outputs}. R23 timing goes to an optional accumulator.
The duration profile only bounds the input; computations are whole-track."""
import contextlib,json,pathlib,subprocess,time
from stage_major import canonical,digest,sha,require,STEMS,track_ids_ok
P=pathlib.Path
def write(path,payload):
    path=P(path)
    with path.open('x',encoding='utf-8') as f:f.write(canonical(payload))
    return str(path)
def record(timing,**fields):
    """Measurement only; never part of the adapter result."""
    if timing is not None:timing.update(fields)
def source_duration(root,refs,probe):
    """A track's source duration: the PCM header of a synthetic source, or, for
    admitted original bytes, the producer's probe of the source, which is what
    unified.track uses (measured from the bytes, never taken from a manifest)."""
    s=refs['source'].get('pcm')
    return s['frames']/s['rate'] if s else probe(root/refs['source']['path'])['duration_s']
def transcode(ffmpeg,expected_sha,src,dst,rate,ch):
    require(sha(ffmpeg)==expected_sha,'FFmpeg identity')
    # Same original transcode argument order and PCM recipe; every admitted
    # profile is <=600s, so -t600 is not a truncation.
    require(not dst.exists(),'fresh output')
    subprocess.run([str(ffmpeg),'-nostdin','-v','error','-i',str(src),'-map','0:a:0','-t','600','-ac',str(ch),'-ar',str(rate),'-c:a','pcm_s16le',str(dst)],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=180)
    require(sha(ffmpeg)==expected_sha,'FFmpeg drift')
def prepare(root,work,inputs,ffmpeg,ffmpeg_sha,runtime,timing=None):
    outputs={};per=[]
    for sid,refs in inputs.items():
        src=root/refs['source']['path'];require(sha(src)==refs['source']['sha256'],'source drift')
        dst=work/(sid+'.wav');t=time.perf_counter_ns();transcode(ffmpeg,ffmpeg_sha,src,dst,44100,2)
        outputs[sid]={'separation_input':str(dst)};per.append({'track':sid,'transcode_ns':time.perf_counter_ns()-t})
    record(timing,phase='prepare',tracks=per)
    return {'runtime':runtime,'terminal':digest({'scope':'foreground CPU transcode returned','outputs':{k:sha(v['separation_input']) for k,v in outputs.items()}}),'outputs':outputs}
def stem_cpu(root,work,inputs,ffmpeg,ffmpeg_sha,runtime,features,timing=None):
    outputs={};per=[]
    for sid,refs in inputs.items():
        stems={s:root/refs[s]['path'] for s in STEMS}
        require(all(sha(p)==refs[s]['sha256'] for s,p in stems.items()),'stem drift')
        d=work/sid;d.mkdir()
        dst=d/'vocal16.wav';t=time.perf_counter_ns();transcode(ffmpeg,ffmpeg_sha,stems['vocals'],dst,16000,1);v=time.perf_counter_ns()-t
        t=time.perf_counter_ns();arrangement=features.arrangement(stems);a=time.perf_counter_ns()-t
        t=time.perf_counter_ns();pitch=features.pitch(stems['vocals']);p=time.perf_counter_ns()-t
        outputs[sid]={'arrangement':write(d/'arrangement.json',arrangement),'vocal_pitch':write(d/'pitch.json',pitch),'vocal16':str(dst)}
        per.append({'track':sid,'vocal16_transcode_ns':v,'arrangement_ns':a,'pitch_ns':p})
    record(timing,phase='stem_cpu',tracks=per)
    return {'runtime':runtime,'terminal':digest({'scope':'foreground CPU stem analysis returned','outputs':{k:{n:sha(p) for n,p in v.items()} for k,v in outputs.items()}}),'outputs':outputs}
def build_observations(root,roles,profile,features,unified,kr):
    """Reuse original semantic validators and Whisper abstention function.
    No knowledge_context, admission or original production completion."""
    from stage_major import read_json
    duration=source_duration(root,roles,unified.acoustic.probe)
    payloads={k:read_json(root/roles[k]['path']) for k in ('acoustic','harmony_structure','production')}
    payloads['separation']={'status':'ESTIMATED_STEMS','stems':{s:roles[s]['sha256'] for s in STEMS},'duration_s':duration}
    for k in ('arrangement','vocal_pitch'):payloads[k]=read_json(root/roles[k]['path'])
    for backend in ('omni','whisper'):
        raw=read_json(root/roles['asr_'+backend+'_raw']['path'])
        tr=unified.whisper_candidate(raw,duration,profile) if backend=='whisper' else unified.transcript(raw,duration,'omniASR_CTC_1B_v2',profile)
        payloads['asr_'+backend]=tr
        reason=kr.association_inputs(payloads['vocal_pitch'],tr)
        payloads['association_'+backend]={'status':'DEFERRED_MISSING_CANDIDATE_INPUT','reason':reason,'segments':[],'syllable_alignment':None} if reason else features.link_text_pitch(tr,payloads['vocal_pitch'],language=profile['language'])
    measured={}
    for name,p in payloads.items():
        kr.validate_observation(name,p,profile,duration,source_meta=payloads['acoustic']['source_audio'])
        kr.observation.validate_cross(name,p,measured)
        measured[name]={'payload':p}
    return payloads

def cpu_phase(root,work,inputs,profile,day,pipeline_dir,pins,runtime,code,duration='standard-120',timing=None):
    """Use unchanged approved CPU candidate in a single interpreter and ledger.
    Caller supervises the whole CPU phase, supplies exact qualified pins.
    Export only replay-bound canonical payloads to orchestration artifacts.
    """
    import sqlite3
    from shared_pipeline import candidate as c
    from shared_pipeline.contracts import digest as payload_digest
    from stage_major import read_json
    require(track_ids_ok(list(inputs)),'track set/order')   # the sealed pair, or one to eleven admitted tracks in order
    db=work/'cpu.sqlite';outputs={};per={}
    for sid,refs in inputs.items():
        src=root/refs['source']['path'];h=refs['source']['sha256']
        d=work/sid;d.mkdir()
        t=time.perf_counter_ns();r=c.run_track(d,db,sid,src,h,profile,day,pipeline_dir=pipeline_dir,pins=pins,duration=duration);run_ns=time.perf_counter_ns()-t
        require(r['status']=='DONE' and r['runtime']==runtime and r['code']==code and r['content_sha256']==h and r['duration_profile']==duration,'CPU receipt')
        t=time.perf_counter_ns();v=c.verify_replay(db,sid,profile,day,pipeline_dir=pipeline_dir,pins=pins,duration=duration);replay_ns=time.perf_counter_ns()-t
        require(v['measurement']==r['measurement'] and v['context']==r['context'] and v['content_sha256']==h,'CPU replay')
        outputs[sid]={};t=time.perf_counter_ns()
        with contextlib.closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as con:   # closed, not only committed
            for k in ('acoustic','harmony_structure','production'):
                x=v['stages'][k]
                require(x['identity']==r['stages'][k]['identity'] and x['payload_sha256']==r['stages'][k]['payload_sha256'],'CPU stage binding')
                row=con.execute('SELECT payload FROM stage WHERE content_sha=? AND name=? AND identity=?',(h,k,x['identity'])).fetchone()
                require(row is not None,'CPU stage absent')
                p=json.loads(row[0]);require(payload_digest(p)==x['payload_sha256'],'CPU payload drift')
                outputs[sid][k]=write(d/(k+'.json'),p)
        export_ns=time.perf_counter_ns()-t
        write(d/'receipt.json',{'receipt':r,'replay':v})
        # Stage publish time covers compute, validation and ledger write together.
        per[sid]={'run_track_ns':run_ns,'replay_verify_ns':replay_ns,'export_ns':export_ns,'stage_publish_ns':{k:r['stages'][k]['ns'] for k in ('acoustic','harmony_structure','production')},'decode_counts':r['counts'],'wall_ns':r['wall_ns']}
    record(timing,phase='cpu',tracks=per,duration_profile=duration)
    return {'runtime':runtime,'terminal':digest({'scope':'foreground CPU batch returned','receipts':{sid:sha(work/sid/'receipt.json') for sid in outputs}}),'outputs':outputs}
def finalize_phase(root,work,inputs,profile,features,unified,kr,runtime,timing=None):
    outputs={};per=[]
    for sid,refs in inputs.items():
        t=time.perf_counter_ns();p=build_observations(root,refs,profile,features,unified,kr)
        outputs[sid]={'validated_observations':write(work/(sid+'.json'),{'status':'CANDIDATE_OBSERVATIONS_ONLY','observations':p,'acceptedClaims':0})}
        per.append({'track':sid,'semantic_validation_ns':time.perf_counter_ns()-t})
    record(timing,phase='finalize',tracks=per)
    return {'runtime':runtime,'terminal':digest({'scope':'semantic candidate validation returned','outputs':{k:sha(v['validated_observations']) for k,v in outputs.items()}}),'outputs':outputs}
def final_check(root,sid,roles,profile,features,unified,kr):
    from stage_major import read_json
    expected={'status':'CANDIDATE_OBSERVATIONS_ONLY','observations':build_observations(root,roles,profile,features,unified,kr),'acceptedClaims':0}
    require(canonical(read_json(root/roles['validated_observations']['path']))==canonical(expected),'final semantic drift')
