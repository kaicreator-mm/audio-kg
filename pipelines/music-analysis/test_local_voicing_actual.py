"""Reproduce the fixed comparison through the integrated optional route."""
import hashlib,json,sys,wave,time,io
from pathlib import Path
import numpy as np
from music_algorithms import local_voicing,resampling,vocal_frames,vocal_contour
from evaluate_vocadito_reference import notescore
from compare_vocal_voicing import GATES

def run(root,id,pins):
    def p(name):
        f=root/name
        assert hashlib.sha256(f.read_bytes()).hexdigest()==pins[name]
        return f
    with wave.open(str(p(f'Audio/vocadito_{id}.wav')),'rb') as w:
        assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,44100)
        q=np.frombuffer(w.readframes(12*44100),dtype='<i2')
    assert len(q)==12*44100
    x,_=resampling.resample_pcm(q.astype('<f4')[:,None]/32768,44100,16000)
    t=time.monotonic();rows,d,pv,dv=vocal_frames.observe(x,16000,minimum_rms=1/32768,voicing_policy=local_voicing.POLICY);wall=time.monotonic()-t
    ref=np.loadtxt(p(f'Annotations/F0/vocadito_{id}_f0.csv'),delimiter=',');expected=json.loads((root/f'voicing_comparison_{id}.json').read_text())['rows'][0]
    metrics=dict(voiced=0,unvoiced=0,detected=0,within50=0,false_voiced=0,unscored=0);raw_count=0
    for j,row in enumerate(rows):
        frames=row['frames'];mask=[f['valid'] for f in frames];raw=[f['raw_valid'] for f in frames]
        assert row['voiced_coverage']==sum(mask)/28 and row['raw_voiced_coverage']==sum(raw)/28
        assert bool(pv[j])==bool(row['pitch_valid'])==(sum(mask)>=14)
        assert bool(dv[j])==bool(row['descriptor_valid'])
        assert (row['f0'] is not None)==bool(pv[j])
        if dv[j]:
            assert d[j].any() and any(f['valid'] and [f['start_frame'],f['end_frame']]==row['descriptor_support'] for f in frames)
        else:assert not d[j].any() and row['descriptor_support'] is None
        for f in frames:
            raw_count+=int(f['raw_valid']);assert not f['valid'] or f['raw_valid']
            assert f['f0_hz']==(f['raw_f0_hz'] if f['valid'] else None)
            t=(f['start_frame']+f['end_frame'])/32000;k=int(np.argmin(abs(ref[:,0]-t)));v=float(ref[k,1]);h=f['f0_hz']
            if abs(ref[k,0]-t)>.01:metrics['unscored']+=1;continue
            if v>0:
                metrics['voiced']+=1;metrics['detected']+=int(h is not None);metrics['within50']+=int(h is not None and abs(1200*np.log2(h/v))<=50)
            else:metrics['unvoiced']+=1;metrics['false_voiced']+=int(h is not None)
    assert raw_count==sum(v['candidate_hz'] is not None for v in expected['observations'])
    for k,v in metrics.items():assert v==expected['metrics']['LOCAL_RMS_CORR'][k],(id,k,v,expected['metrics']['LOCAL_RMS_CORR'][k])
    pred=[(n['interval'][0]/16000,n['interval'][1]/16000,440*2**((n['midi']-69)/12)) for n in vocal_contour.summarize(rows)['notes']]
    metrics['notes']={}
    for a in ('A1','A2'):
        ref_notes=[(float(t),float(f),float(d)) for t,f,d in np.loadtxt(p(f'Annotations/Notes/vocadito_{id}_notes{a}.csv'),delimiter=',',ndmin=2) if t>=0 and t+d<=12]
        metrics['notes'][a]=notescore(pred,ref_notes)
    assert metrics['notes']==expected['metrics']['LOCAL_RMS_CORR']['notes']
    # scoped array roundtrip; this is not the production SAP adapter.
    buf=io.BytesIO();np.savez_compressed(buf,descriptors=d,pitch_valid=pv,descriptor_valid=dv);buf.seek(0)
    with np.load(buf,allow_pickle=False) as z:
        for name,value in [('descriptors',d),('pitch_valid',pv),('descriptor_valid',dv)]:np.testing.assert_array_equal(z[name],value)
    return dict(id=id,seconds=12,metrics=metrics,raw_candidates=raw_count,filtered_candidates=sum(f['valid'] for r in rows for f in r['frames']),pitch_valid_windows=int(pv.sum()),descriptor_valid_windows=int(dv.sum()),array_bytes=len(buf.getvalue()),array_sha256=hashlib.sha256(buf.getvalue()).hexdigest(),wall_seconds=wall,parity=True,acceptedClaims=0)
if __name__=='__main__':
    root=Path(sys.argv[1]);m=json.loads((root/'inputs.json').read_text());pins={v['member']:v['sha256'] for v in m['members']};out=[]
    for id in (30,1):
        z=run(root,id,pins);out.append(z);print(json.dumps(z),flush=True)
    (root/'integrated_voicing_result.json').write_text(json.dumps(dict(rows=out,acceptedClaims=0),sort_keys=True))
