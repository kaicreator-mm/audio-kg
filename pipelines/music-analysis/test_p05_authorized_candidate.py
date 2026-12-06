"""Constructed public-recording fixture through actual P03 delivery/PCM readers."""
import hashlib,json,pathlib,sys,tempfile,wave
import numpy as np
import sap_v2_contract as c
import scoped_adaptation as a
import scoped_delivery as d
import pipeline_v2_stem_assets as stems
from song_assets import p05_authorized_candidate as stage
from music_algorithms import local_voicing

def run(root):
    specs={"vocals":("vocadito_ref/Audio/vocadito_30.wav","ce2128d9bfcd434a9c1507d1f2fcd504677e0b1e0fb5fe8bbe07406158df144f"),"bass":("00_BN1-129-Eb_solo_mic.wav","2a6057d0485d8ee2f4a04175ee085d610c0f7a13194e083b13ce803bec091d43"),"drums":("01_BN1-129-Eb_solo_mic.wav","76330537c6a88df56c7e338da9dd81d84cbf7f3a5ae7cd1b32a663bded6b76b4"),"other":("03_BN3-119-G_solo_mic.wav","363ecc7d9a3817fb48e20a81889021734f6c1070a106131a8c132868a37be057")}
    digest=stage.digest;N=8*44100;clock=dict(sample_rate_hz=44100,frame_count=N,source_channels=2)
    legacy=(root/"fixture-legacy-binding.json").read_bytes();candidate=(root/"p05-candidate-binding.json").read_bytes()
    negative=(root/"r02bi-archive.json").read_bytes();schema=(root/"contract/records.schema.json").read_bytes()
    db=(root/"fixture-demucs-binding.json").read_bytes()
    assert digest(db)=="b7823ca5af45958a0f1a9588c62a45d8db5f7f459122d4018291d2d49ddd6e9b"
    assert digest(legacy)=="0a906e28cccf51a3b94f5b7ddb42e269a10effb2bbe8638c67f048bc0379398b"
    assert digest(candidate)=="3bc7d833dcadaaa38be42b1aaf2f5f77d4b2c27283148c5c69df899bbd872965"
    assert digest(negative)==stage.NEGATIVE
    with tempfile.TemporaryDirectory(dir=root) as td:
        w=pathlib.Path(td);rows={};mix=np.zeros((N,2),dtype="<f4")
        for role,(rel,h) in specs.items():
            f=root/rel;assert digest(f.read_bytes())==h
            with wave.open(str(f)) as src:
                assert (src.getnchannels(),src.getsampwidth(),src.getframerate())==(1,2,44100)
                src.setpos(44100);x=np.repeat(np.frombuffer(src.readframes(N),dtype="<i2")[:,None],2,axis=1)
            assert x.shape==(N,2);mix+=x.astype("<f4")/32768
            dest=w/(role+".wav")
            with wave.open(str(dest),"wb") as out:
                out.setparams((2,2,44100,N,"NONE","not compressed"));out.writeframes(x.tobytes())
            rows[role]=dict(path=dest.name,sha256=digest(dest.read_bytes()),bytes=dest.stat().st_size,pcm=dict(frames=N,rate=44100,channels=2))
        source=digest(mix.tobytes());bh=digest(db)
        obs=c.canonical(dict(format="audio-kg-v2-separation-adaptation/1",scope="ADAPTATION_EVALUATION_ONLY",acceptedClaims=0,
                  clock=clock,interval=[0,N],source_sha256=source,binding_sha256=bh,reference_quality="NOT_ASSESSED",stem_assets=rows))
        man=stems.make(obs,digest(obs),w,authorize=lambda h,z:h==digest(obs) and z["source_sha256"]==source)
        sh=stems.sap_handoff(man,digest(man),w,authorize=lambda h,z:h==digest(man) and z["source_sha256"]==source)
        rec=a.recipe("demucs",db,bh,authorize=lambda x:True)
        rr=a.receipt(rec,digest(rec),obs,digest(obs),handoff=sh,handoff_sha=digest(sh),authorize=lambda x:True)
        bundle=d.make(db,rec,obs,rr,handoff=sh,manifest=man,authorize=lambda h,z:z["source_sha256"]==source)
        anchor=digest(bundle)
        hand=c.canonical(dict(format="audio-kg-p03-consumer-handoff/1",delivery_sha256=anchor,source_sha256=source,
            clock=clock,status="PARTIAL",acceptedClaims=0,production_eligible=False))
        hh=digest(hand);policy=local_voicing.POLICY
        recipe=stage.recipe(source=source,clock=clock,interval=[0,N],delivery_sha=anchor,handoff_sha=hh,legacy_sha=digest(legacy),
            candidate_sha=digest(candidate),negative_sha=digest(negative),schema_sha=digest(schema),voicing_policy=policy)
        args=[w,bundle,anchor,hand,hh,legacy,digest(legacy),candidate,digest(candidate),negative,digest(negative),schema,digest(schema),0,N]
        opts=dict(voicing_policy=policy,authorize=lambda h,z:h==anchor and z["source_sha256"]==source,
            authorize_region=lambda h,z,role,lo,hi:h==digest(man) and z["source_sha256"]==source and role in stems.ROLES and (lo,hi)==(0,N),
            authorize_recipe=lambda raw:raw==recipe,authorize_payload=lambda h,s,p,t,v:h==digest(recipe) and s==source and t==clock and v==[0,N])
        result,used,assets=stage.analyze(*args,**opts);z=json.loads(result)
        assert used==recipe and z["status"]=="PARTIAL" and z["acceptedClaims"]==0 and set(z["reads"])==set(stems.ROLES)
        assert all(z["artifacts"][k]["sha256"]==digest(v) for k,v in assets.items())
        assert z["counts"]=={"note":21,"activity":32}
        rejected=[]
        def reject(label,aa,kw):
            try:stage.analyze(*aa,**kw)
            except ValueError as e:rejected.append([label,str(e)])
            else:raise AssertionError(label)
        for key in ("authorize","authorize_region","authorize_recipe","authorize_payload"):
            reject(key,args,dict(opts,**{key:lambda *v:False}))
        other=list(args);other[10]="0"*64;reject("negative pin",other,opts)
        other=list(args);other[8]="0"*64;reject("candidate pin",other,opts)
        f=w/"vocals.wav";f.write_bytes(f.read_bytes()+b"x");reject("stem drift",args,opts)
        assert len(rejected)==7
        out=dict(scope="constructed public-recording stereo role fixture; exact old bindings; no retained private source or actual separator inference",
                 inputs=specs,result=z,recipe_sha256=digest(used),negative_tests=rejected,acceptedClaims=0)
        (root/"p05_authorized_candidate_result.json").write_text(json.dumps(out,sort_keys=True));print(json.dumps(out),flush=True)
if __name__=="__main__":run(pathlib.Path(sys.argv[1]))
