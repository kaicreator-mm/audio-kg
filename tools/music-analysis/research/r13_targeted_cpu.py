import json,pathlib,sqlite3,sys
from shared_pipeline import candidate as c
from shared_pipeline.contracts import sha_file
from language_profile import load
P=pathlib.Path
d,s,e=map(P,sys.argv[1:])
assert sha_file(e/'full-report.json')=='a74cd89fd75fe8d9d4d608a6f40c0e9dc1480cf6d123eddf1dd60377380750f0'
reports={x['fixture']:x for x in json.loads((e/'full-report.json').read_text())['fixtures']}
rows={x['name']:x for x in json.loads((e/'full/manifest.json').read_text())['fixtures']}
pins={'producer_sha256sums':'9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa','ffmpeg_sha256':'bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6','ffprobe_sha256':'a6dac1e9e8631e04075d06854cc4069308aec279bb04683b4a0bca5e4f54b2fe'}
profile=load(e/'full-run/profile.json')
out=d/'targeted-report.json';result={'status':'INCOMPLETE','cases':[],'source_report_sha256':sha_file(e/'full-report.json'),'acceptedClaims':0}
def save():
    tmp=out.with_suffix('.part');tmp.write_text(json.dumps(result,sort_keys=True));tmp.replace(out)
def counts(db):
    with sqlite3.connect(db) as con:return {t:con.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ('stage','completion')}
names=('truncated.wav','wav_stereo_44100_12s_music','mp3_stereo_44100_12s_music','flac_stereo_48000_15s_music','wav_stereo_44100_120s_music')
for name in names:
    row=rows[name];src=e/'full'/P(row['path']).name
    assert sha_file(src)==row['sha256']==reports[name]['sha256']
    if name=='truncated.wav':assert row['sha256']=='1f9843cb86c07aa8222b72957644de908cb21188fec1207186ddb1dbc2921f26'
    root=d/('case-'+name);db=root/'observations.sqlite'
    z=c.run_track(root,db,name,src,row['sha256'],profile,None,pipeline_dir=s,pins=pins)
    info={'fixture':name,'receipt':z,'db':counts(db) if db.exists() else {}}
    if name=='truncated.wav':
        ok=z['status']=='FAILED' and z.get('error',{}).get('code') in ('TRUNCATED_WAV','TRUNCATED_WAV_CHUNK') and info['db'].get('completion',0)==0 and info['db'].get('stage',0)==0
    else:
        ref=next(x['data']['stages'] for x in reports[name]['runs'] if x['arm']=='baseline' and x.get('data',{}).get('status')=='DONE')
        ok=z['status']=='DONE' and all(z['stages'][k]['payload_sha256']==v['payload_sha256'] for k,v in ref.items()) and info['db'].get('completion')==1
        if ok:
            replay=c.verify_replay(db,name,profile,None,pipeline_dir=s,pins=pins)
            info['replay']=replay;ok=ok and replay['measurement']==z['measurement'] and counts(db)==info['db']
    info['pass']=ok;result['cases'].append(info);save()
    print('CASE',name,ok,z['status'],z.get('error'),flush=True)
    if not ok:break
result['status']='PASS' if len(result['cases'])==len(names) and all(x['pass'] for x in result['cases']) else 'FAIL'
save();print('REPORT',result['status'],sha_file(out),flush=True);sys.exit(0 if result['status']=='PASS' else 1)
