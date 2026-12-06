import unittest
import pipeline_v2_semantic_admission as a
import pipeline_v2_intent as p
import sap_v2_contract as c
import r03q_combined as r

class Admission(unittest.TestCase):
    def fixture(self,*,selected=True):
        source=dict(content_sha256="1"*64,bytes=32044,source_ref="synthetic",group={})
        budget=dict(cpu_seconds=30,gpu_seconds=0,storage_bytes=1000000,provider_calls=int(selected),provider_timeout_seconds=60 if selected else 0)
        plan=p.draft(source,"analysis",budget,semantic=selected,separation=False)
        perm=b"synthetic grant only"
        rights={"analysis":"2"*64}
        if selected:rights["external_processing"]=r.sha(perm)
        intent=p.freeze(plan,{k:"3"*64 for k in plan["stages"]},{k:"4"*64 for k in plan["stages"]},rights,lambda *a:True,lambda *a:True)
        clock=dict(sample_rate_hz=16000,frame_count=16000,source_channels=1)
        audio=dict(sha256="5"*64,bytes=32044,start_frame=0,end_frame=16000,mapping_sha256="6"*64)
        snapshot=c.snapshot(r.sha(intent),source["content_sha256"],clock,"7"*64,audio,{},{"lyrics":"not prepared"})
        limits=dict(audio_bytes=32044,audio_frames=16000,response_bytes=65536,calls=1,timeout_seconds=60)
        request=c.request(snapshot,"8"*64,a.ROUTE,"9"*64,"a"*64,list(r.COMPONENTS),limits,r.sha(perm),lambda *a:True)
        return intent,snapshot,request,perm
    def run_preflight(self,f,**kw):
        i,s,q,p=f
        opts=dict(verify_objects=lambda *a:True,authorize_current=lambda _:True,qualify_recipe=lambda *a:True)
        opts.update(kw)
        return a.preflight(i,r.sha(i),s,q,r.sha(q),p,**opts)
    def test_selected_bounded_no_dispatch(self):
        x=r.load(self.run_preflight(self.fixture()))
        self.assertEqual(x["reservation"],"REQUIRED_FROM_P09")
        self.assertEqual(x["provider_calls_executed"],0)
    def test_reject_wrong_route_budget_and_authority(self):
        f=self.fixture()
        for change in (dict(verify_objects=lambda *a:False),dict(authorize_current=lambda *a:False),dict(qualify_recipe=lambda *a:False)):
            with self.subTest(change=list(change)),self.assertRaises(ValueError):self.run_preflight(f,**change)
        with self.assertRaises(ValueError):self.run_preflight(self.fixture(selected=False))
        for change in (dict(route="FIXTURE_ONLY_NO_DISPATCH"),dict(limits=dict(r.load(f[2])["limits"],calls=2)),dict(limits=dict(r.load(f[2])["limits"],timeout_seconds=61))):
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.run_preflight((f[0],f[1],c.canonical(dict(r.load(f[2]),**change)),f[3]))
        with self.assertRaises(ValueError):self.run_preflight((*f[:3],b"wrong"))
if __name__=="__main__":unittest.main()
