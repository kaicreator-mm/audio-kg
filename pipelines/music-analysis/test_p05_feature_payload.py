"""Actual public-input constructed role fixture; not separated song truth."""
import io,json,hashlib,pathlib,sys,unittest,wave
import numpy as np
from song_assets import p05_feature_payload as p
from music_algorithms import separation,local_voicing
class Test(unittest.TestCase):
    def test_invalid_geometry(self):
        x=np.zeros((16000,1),dtype="<f4");d={k:x for k in p.ROLES}
        for bad in [dict(d,vocals=x[:-1]),dict(d,bass=x.astype("float64")),dict(d,other=np.zeros((16000,2),dtype="<f4"))]:
            with self.assertRaises(ValueError):p.build(bad,16000,0,16000)
    def test_silence_masks_and_native_offset(self):
        x=np.zeros((16000,1),dtype="<f4");raw,assets=p.build({k:x for k in p.ROLES},16000,32000,48000,voicing_policy=local_voicing.POLICY)
        z=json.loads(raw);self.assertEqual(z["native_interval"],[32000,48000]);self.assertEqual(z["frames"][0]["native_interval"],[32000,34048])
        self.assertEqual(z["missing"]["singer_asset"],"NOT_QUALIFIED")
        with np.load(io.BytesIO(assets["features/timbre.npz"]),allow_pickle=False) as a:
            self.assertFalse(a["valid"].any());np.testing.assert_array_equal(a["native_support"],[[-1,-1]])
def actual(root):
    root=pathlib.Path(root)
    specs={"vocals":("vocadito_ref/Audio/vocadito_30.wav","ce2128d9bfcd434a9c1507d1f2fcd504677e0b1e0fb5fe8bbe07406158df144f"),
           "bass":("00_BN1-129-Eb_solo_mic.wav","2a6057d0485d8ee2f4a04175ee085d610c0f7a13194e083b13ce803bec091d43"),
           "drums":("01_BN1-129-Eb_solo_mic.wav","76330537c6a88df56c7e338da9dd81d84cbf7f3a5ae7cd1b32a663bded6b76b4"),
           "other":("03_BN3-119-G_solo_mic.wav","363ecc7d9a3817fb48e20a81889021734f6c1070a106131a8c132868a37be057")}
    tracks={}
    for k,(n,h) in specs.items():
        f=root/n;assert hashlib.sha256(f.read_bytes()).hexdigest()==h
        with wave.open(str(f),"rb") as w:
            assert (w.getnchannels(),w.getsampwidth(),w.getframerate())==(1,2,44100);w.setpos(44100)
            tracks[k]=np.frombuffer(w.readframes(8*44100),dtype="<i2").astype("<f4")[:,None]/32768
    start,end=44100,9*44100
    raw,assets=p.build(tracks,44100,start,end,minimum_rms=1/32768,voicing_policy=local_voicing.POLICY);z=json.loads(raw)
    assert len(z["frames"])==224 and len(z["windows"])==8
    assert all(len(z["activity"][k])==8 for k in p.ROLES)
    assert all(start<=f["native_interval"][0]<f["native_interval"][1]<=end for f in z["frames"])
    assert all(n["native_interval"][0]>=start and n["native_interval"][1]<=end for n in z["contour"]["notes"])
    for k,v in assets.items():assert z["arrays"][k]["sha256"]==hashlib.sha256(v).hexdigest()
    with np.load(io.BytesIO(assets["features/pitch-frames.npz"]),allow_pickle=False) as f:
        assert np.all(~f["valid"]|f["raw_valid"]);assert np.array_equal(f["f0_hz"][f["valid"]],f["raw_f0_hz"][f["valid"]])
    with np.load(io.BytesIO(assets["features/timbre.npz"]),allow_pickle=False) as t:
        assert t["descriptor"].shape==(8,24)
        for i,w in enumerate(z["windows"]):
            assert bool(t["valid"][i])==w["descriptor_valid"]
            if w["descriptor_valid"]:assert any(f["valid"] and f["native_interval"]==w["native_descriptor_support"] for f in z["frames"])
    # Actual recorded component PCM with deliberately assigned fixture roles:
    # additive reference control for the metric, not a separator evaluation.
    ref={k:x.astype("float64") for k,x in tracks.items()};mix=sum(ref.values());swapped=dict(ref,vocals=ref["bass"],bass=ref["vocals"])
    a=separation.evaluate(mix,ref,ref);b=separation.evaluate(mix,swapped,ref)
    assert a["reconstruction"]["relative_residual"]==0 and b["reconstruction"]["relative_residual"]<1e-20
    assert a["stems"]["vocals"]["si_sdr"]["state"]=="PERFECT_SCALE_MATCH"
    assert b["stems"]["vocals"]["si_sdr"]["state"]=="MEASURED"
    summary=dict(scope="constructed four-role fixture using original vocal and guitar recordings; not genuine stems or Demucs inference",input_pins=specs,frames=len(z["frames"]),windows=len(z["windows"]),activity_rows=sum(len(v) for v in z["activity"].values()),boundary_candidates=len(z["energy"]["boundary_candidates"]),notes=len(z["contour"]["notes"]),arrays=z["arrays"],payload_sha256=hashlib.sha256(raw).hexdigest(),reference_control=dict(exact=a,swapped=b),acceptedClaims=0)
    (root/"p05_payload_result.json").write_text(json.dumps(summary,sort_keys=True,allow_nan=False));print(json.dumps(summary),flush=True)
if __name__=="__main__":
    if len(sys.argv)==2:actual(sys.argv.pop())
    unittest.main(verbosity=2)
