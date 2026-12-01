import json,pathlib,sqlite3,sys,hashlib
from shared_pipeline import candidate as c
from shared_pipeline.contracts import sha_file
from shared_pipeline.bounded_input import SourceSnapshot,probe_audio,decode_pcm
from language_profile import load
import acoustic,features
P=pathlib.Path
d,s,e=map(P,sys.argv[1:])
assert sha_file(e/'full-report.json')=='a74cd89fd75fe8d9d4d608a6f40c0e9dc1480cf6d123eddf1dd60377380750f0'
manifest=json.loads((e/'full/manifest.json').read_text());rows={x['name']:x for x in manifest['fixtures']}
old={x['fixture']:x for x in json.loads((e/'full-report.json').read_text())['fixtures']}
pins={'producer_sha256sums':'9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa','ffmpeg_sha256':'bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6','ffprobe_sha256':'a6dac1e9e8631e04075d06854cc4069308aec279bb04683b4a0bca5e4f54b2fe'}
profile=load(e/'full-run/profile.json')
from knowledge_consumption.integrity import digest
rt=c.Runtime(s,pins)
out=d/'paired-report.json';assert not out.exists()
result={'status':'INCOMPLETE','cases':[],'acceptedClaims':0,'old_report_sha256':sha_file(e/'full-report.json')}
def save():out.write_text(json.dumps(result,sort_keys=True))
warm=e/'full'/P(manifest['warm_fixture']['path']).name;assert sha_file(warm)==manifest['warm_fixture']['sha256']
for fn in (features.basic,features.harmonic_structure,features.production):fn(str(warm))
wd=d/'paired-warm';z=c.run_track(wd,wd/'obs.sqlite','warm',warm,sha_file(warm),profile,None,pipeline_dir=s,pins=pins)
assert z['status']=='DONE',z.get('error')
for name in ('wav_stereo_44100_12s_music','mp3_stereo_44100_12s_music','flac_stereo_48000_15s_music','wav_stereo_44100_120s_music'):
    row=rows[name];src=e/'full'/P(row['path']).name;assert sha_file(src)==row['sha256']==old[name]['sha256']
    root=d/('paired-'+name);root.mkdir();sd=root/'snap';sd.mkdir()
    snap=SourceSnapshot(src,sd,row['sha256']);meta,stream=probe_audio(snap,rt.ffprobe);raw=decode_pcm(snap,rt.ffmpeg,meta,stream,'mono')
    pcm_equal=raw==acoustic.decode(str(src)).astype('<f4',copy=False).tobytes()
    base={k:digest(fn(str(src))) for k,fn in [('acoustic',features.basic),('harmony_structure',features.harmonic_structure),('production',features.production)]}
    db=root/'obs.sqlite';z=c.run_track(root,db,name,src,row['sha256'],profile,None,pipeline_dir=s,pins=pins)
    cand={k:v['payload_sha256'] for k,v in z['stages'].items()};oldbase={k:v['payload_sha256'] for k,v in next(a['data']['stages'] for a in old[name]['runs'] if a['arm']=='baseline' and a.get('data',{}).get('status')=='DONE').items()}
    replay=c.verify_replay(db,name,profile,None,pipeline_dir=s,pins=pins) if z['status']=='DONE' else None
    with sqlite3.connect(db) as conn:counts={k:conn.execute('SELECT COUNT(*) FROM '+k).fetchone()[0] for k in ('stage','completion')}
    ok=pcm_equal and z['status']=='DONE' and cand==base and replay['measurement']==z['measurement'] and counts=={'stage':3,'completion':1}
    result['cases'].append({'fixture':name,'pcm_equal':pcm_equal,'baseline':base,'old_baseline':oldbase,'candidate':cand,'same_current':cand==base,'same_historical':cand==oldbase,'receipt':z,'replay':replay,'db':counts,'pass':ok})
    save();print('CASE',name,'PCM',pcm_equal,'CURRENT',cand==base,'HISTORICAL',cand==oldbase,'REPLAY',bool(replay and replay['measurement']==z['measurement']),'ERROR',z.get('error'),flush=True)
    if not ok:break
result['status']='PASS' if len(result['cases'])==4 and all(x['pass'] for x in result['cases']) else 'FAIL';save();print('REPORT',result['status'],sha_file(out),flush=True);sys.exit(0 if result['status']=='PASS' else 1)
