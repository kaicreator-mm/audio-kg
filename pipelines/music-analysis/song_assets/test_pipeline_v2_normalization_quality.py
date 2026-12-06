import io,json,unittest
import numpy as np
import pipeline_v2_normalization_quality as q
import sap_v2_contract as c
class Quality(unittest.TestCase):
    def setUp(self):
        self.clock=dict(sample_rate_hz=100,frame_count=300,source_channels=2);self.span=[0,200]
    def npz(self,**kw):
        f=io.BytesIO();np.savez_compressed(f,**kw);return f.getvalue()
    def pitch(self,**over):
        d=dict(frame=np.array([50,150],dtype="<i8"),hz=np.array([440,0],dtype="<f4"),valid=np.array([True,False]),
               rms=np.array([.1,.0],dtype="<f4"),native_interval=np.array([[0,100],[100,200]],dtype="<i8"),voiced_coverage=np.array([.8,0],dtype="<f4"))
        return self.npz(**dict(d,**over))
    def test_mask(self):
        z=q.numeric("pitch",self.pitch(),self.span,self.clock);self.assertEqual((z["valid_windows"],z["valid_frames"],z["abstained_windows"]),(1,100,1))
        z=q.numeric("pitch",self.pitch(valid=np.array([False,False]),hz=np.zeros(2,dtype="<f4")),self.span,self.clock)
        self.assertEqual(z["status"],"ABSTAIN_ALL_WINDOWS")
        with self.assertRaisesRegex(ValueError,"mask values"):q.numeric("pitch",self.pitch(hz=np.array([440,10],dtype="<f4")),self.span,self.clock)
        with self.assertRaisesRegex(ValueError,"finite"):q.numeric("pitch",self.pitch(hz=np.array([np.nan,0],dtype="<f4")),self.span,self.clock)
    def test_timbre(self):
        data=dict(native_interval=np.array([[0,100],[100,200]],dtype="<i8"),valid=np.array([True,False]),descriptor=np.zeros((2,24),dtype="<f4"),native_support=np.array([[10,20],[-1,-1]],dtype="<i8"))
        self.assertEqual(q.numeric("timbre",self.npz(**data),self.span,self.clock)["valid_windows"],1)
        data["native_support"][0]=[10,101]
        with self.assertRaisesRegex(ValueError,"timbre support"):q.numeric("timbre",self.npz(**data),self.span,self.clock)
    def test_acoustic(self):
        data=dict(start_frame=np.array([0,100],dtype="<i8"),end_frame=np.array([100,200],dtype="<i8"),rms_linear=np.array([.1,.2],dtype="<f4"),peak_linear=np.array([.2,.3],dtype="<f4"),samples_above_full_scale=np.array([0,0],dtype="<i8"))
        self.assertEqual(q.numeric("acoustic",self.npz(**data),self.span,self.clock)["valid_frames"],200)
        data["samples_above_full_scale"][0]=201
        with self.assertRaisesRegex(ValueError,"acoustic units"):q.numeric("acoustic",self.npz(**data),self.span,self.clock)
    def test_event_union(self):
        rows=[dict(track="mix",start_frame=a,end_frame=b,kind="chord",state="CANDIDATE",value={"label_state":"LABEL"}) for a,b in [(0,100),(50,150)]]
        z=q.event_coverage(rows);self.assertEqual(z["tracks"]["mix"]["candidate_labeled_frames"],150)
    def test_original_text_namespace(self):
        s="a"*64;h="b"*64;seal="c"*64
        card=dict(artifact_id="old",artifact_sha256=h,locator="whole",start_frame=None,end_frame=None,facts={"state":"CANDIDATE"})
        brief=c.canonical(dict(format="sap-evidence-brief/1",content_sha256=s,timeline=self.clock,audio_access="NOT_USED",cards=[card]))
        task=c.canonical(dict(format="sap-gemini-drive-task/1",brief_sha256=q.sha(brief),request={"evidence":json.loads(brief)},profile={"audio_access":"NOT_USED"},seal_sha256=seal,acceptedClaims=0))
        ref={k:card[k] for k in ("artifact_id","locator","start_frame","end_frame")}
        review=dict(content_sha256=s,scope={"audio_access":"NOT_USED"},findings=[dict(id="f",evidence=[ref])],acceptedClaims=0)
        adapt=dict(content_sha256=s,plans=[dict(id="p",evidence=[ref],changes=[dict(scope=ref)])],acceptedClaims=0)
        children={"review":c.canonical(review),"adaptation":c.canonical(adapt),"raw":c.canonical(dict(review=review,adaptation=adapt))}
        def receipt(ch):return c.canonical(dict(format="audio-kg-p06-retained-text-import/1",source_sha256=s,task_sha256=q.sha(task),seal_sha256=seal,audio_access="NOT_USED",provider_attestation="UNRESOLVED",response_sha256=q.sha(ch["raw"]),review_sha256=q.sha(ch["review"]),adaptation_sha256=q.sha(ch["adaptation"]),references=2,findings=1,plans=1,acceptedClaims=0))
        def run(ch=children,resolver=lambda a,b:(a,b)==("old",h)):return json.loads(q.legacy_text_map(s,self.clock,brief,task,receipt(ch),ch,resolve_artifact=resolver))
        z=run();self.assertEqual(z["direct_references"],2);self.assertEqual(len(z["references"]),3);self.assertFalse(z["later_evidence_can_replace"])
        with self.assertRaisesRegex(ValueError,"artifact bytes"):run(resolver=lambda *a:False)
        review["findings"][0]["evidence"]=[dict(ref,locator="later")]
        ch=dict(children,review=c.canonical(review),raw=c.canonical(dict(review=review,adaptation=adapt)))
        with self.assertRaisesRegex(ValueError,"unsupplied historical reference"):run(ch)
if __name__=="__main__":unittest.main()
