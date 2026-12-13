import hashlib,json,pathlib,tempfile,unittest,wave
import numpy as np
from .r46_retained_observation import observe_retained_generated

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def fixture(root):
    root=pathlib.Path(root);phase=root/"phase-demucs";phase.mkdir()
    n=44100
    t=np.arange(n)/44100
    a=np.rint(5000*np.sin(2*np.pi*220*t)).astype("<i2")
    b=np.rint(3000*np.sin(2*np.pi*330*t)).astype("<i2")
    z=np.zeros(n,dtype="<i2")
    def row(path,y):
        p=root/path;p.parent.mkdir(parents=True,exist_ok=True)
        with wave.open(str(p),"wb") as w:
            w.setnchannels(2);w.setsampwidth(2);w.setframerate(44100)
            w.writeframes(np.column_stack([y,y]).astype("<i2").tobytes())
        return dict(path=path,bytes=p.stat().st_size,sha256=sha(p),pcm=dict(rate=44100,frames=n,channels=2))
    inp=row("input.wav",(a+b).astype("<i2"))
    out={k:row("phase-demucs/stems/955717e8/synthetic-a/"+k+".wav",y)
         for k,y in dict(vocals=a,bass=b,drums=z,other=z).items()}
    pins={}
    def write(name,obj):
        p=phase/(name+".json");p.write_text(json.dumps(obj));pins[name]=sha(p)
    runtime={"fixture":True}
    write("request",dict(phase="demucs",fixture_scope="GENERATED_ENGINEERING_ONLY",runtime=runtime,
                          inputs={"synthetic-a":{"separation_input":inp}}))
    write("child-result",dict(request_sha256=pins["request"],runtime=runtime,outputs={"synthetic-a":out}))
    coord=dict(input_sha256=inp["sha256"],input_frames=n,loaded_frames=n,normalized_pcm_exact=True,
               stems={k:dict(frames=n,sha256=v["sha256"]) for k,v in out.items()})
    write("child-timing",dict(request_sha256=pins["request"],phase_ns=0,
          phase_timing=dict(coordinate_observation=dict(tracks={"synthetic-a":coord}))))
    write("manager-end",dict(Result="success",ExecMainStatus="0"))
    return pins,inp,out

class RetainedTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=pathlib.Path(self.tmp.name)
        self.pins,self.inp,self.out=fixture(self.root)
    def call(self,**kw):
        a=dict(track="synthetic-a",expected_input_sha256=self.inp["sha256"],native_clock="native",
               analysis_clock="analysis",start=4410,stop=39690,channel=0,
               authorize=lambda *args:True,generated_dev=True)
        a.update(kw)
        return observe_retained_generated(self.root,self.pins,**a)
    def test_actual_bridge(self):
        r=self.call()
        self.assertEqual(r["state"],"OBSERVATION",r.get("reason",r.get("observation",{}).get("reason")))
        self.assertEqual(r["native_window"],[4410,39690])
        self.assertEqual(r["analysis_view"]["frames"],38400)
        self.assertEqual(r["analysis_view"]["native_samples_per_view_sample"],[147,160])
        self.assertEqual(r["observation"]["clock_id"],"analysis")
        self.assertEqual(r["native_diagnostics"]["reconstruction"]["relative_residual"],0.)
        self.assertEqual(r["lead_harmony_state"],"UNKNOWN")
        self.assertFalse(r["execution_authority"])
        self.assertEqual(r["model_inference"],"NOT_RUN")
        print("native/analysis frames",35280,r["analysis_view"]["frames"],"closure",r["native_diagnostics"]["reconstruction"]["relative_residual"])
    def test_bad_receipt(self):
        p=self.root/"phase-demucs/child-result.json";p.write_text("{}")
        self.assertEqual(self.call()["reason"],"RETAINED_VERIFICATION_FAILED")
    def test_bad_artifact(self):
        p=self.root/self.out["vocals"]["path"]
        with p.open("ab") as f:f.write(b"x")
        self.assertEqual(self.call()["reason"],"RETAINED_VERIFICATION_FAILED")
    def test_authority(self):
        self.assertEqual(self.call(authorize=lambda *args:False)["reason"],"RETAINED_VERIFICATION_FAILED")
    def test_native_binding(self):
        self.assertEqual(self.call(expected_input_sha256="bad")["reason"],"SOURCE_OR_WINDOW_BINDING")
        self.assertEqual(self.call(analysis_clock="native")["reason"],"DISTINCT_CLOCKS_REQUIRED")
        self.assertEqual(self.call(channel=None)["reason"],"EXPLICIT_CHANNEL_REQUIRED")
    def test_scope(self):
        self.assertEqual(self.call(generated_dev=False)["reason"],"GENERATED_SCOPE_REQUIRED")
        self.assertEqual(self.call(track="admitted-01")["reason"],"GENERATED_TRACK_REQUIRED")
if __name__=="__main__":
    unittest.main()
