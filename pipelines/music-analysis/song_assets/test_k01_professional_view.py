import unittest
import k01_professional_view as p
class Professional(unittest.TestCase):
    def chord(self,i,a,b,label="C:maj",state="CANDIDATE",oid="o",vocab="triads"):
        return dict(id=i,kind="chord",track="mix",observation_id=oid,start_frame=a,end_frame=b,state=state,
            value=dict(label=label,label_state="LABEL" if label else "AMBIGUOUS",vocabulary=vocab))
    def test_adjacent_only(self):
        a=self.chord("a",0,10);b=self.chord("b",10,20,"G:maj")
        z=p.sequence([b,a]);self.assertEqual(len(z),1);self.assertEqual(z[0]["value"]["to_label"],"G:maj")
        b["start_frame"]=11;self.assertEqual(p.sequence([a,b]),[])
        b["start_frame"]=9;self.assertEqual(p.sequence([a,b]),[])
    def test_abstention_barrier(self):
        a=self.chord("a",0,10);b=self.chord("b",10,20,None,"AMBIGUOUS");d=self.chord("d",20,30,"G:maj")
        self.assertEqual(p.sequence([a,b,d]),[])
    def test_different_observation_and_vocabulary(self):
        a=self.chord("a",0,10)
        self.assertEqual(p.sequence([a,self.chord("b",10,20,oid="other")]),[])
        self.assertEqual(p.sequence([a,self.chord("b",10,20,vocab="other")]),[])
    def test_note_transition(self):
        def note(i,a,b,m):return dict(id=i,kind="note",track="vocals",observation_id="o",start_frame=a,end_frame=b,state="CANDIDATE",value=dict(midi=m))
        self.assertEqual(p.sequence([note("a",0,10,62),note("b",10,20,60)])[0]["value"]["delta_semitones"],-2)
        self.assertEqual(p.sequence([note("a",0,10,None),note("b",10,20,60)]),[])
    def test_proposal_not_execution(self):
        finding=dict(id="f",dimension="harmony",kind="EXPLANATION",epistemic="INTERPRETATION",statement="candidate",limitations=[])
        plan=dict(id="p",kind="CROSS_LANGUAGE_COVER",target_language="zh",readiness="PROPOSED",required_inputs=[],review_finding_ids=["f"],controls={},changes=[])
        def row(i,k,o):return dict(id=i,kind=k,value=dict(original=o,original_cards=[]))
        z=dict(source_sha256="a"*64,acceptedClaims=0,status="PARTIAL",rights="UNKNOWN",knowledge_admission="NONE",
            records=[row("kf","historical_finding",finding),row("kp","historical_plan",plan)])
        out=p.professional(z);q=out["plans"][0]
        self.assertEqual(q["execution_state"],"BLOCKED_UNQUALIFIED");self.assertEqual(q["finding_record_ids"],["kf"])
        self.assertIn("VERIFIED_SOURCE_TEXT",q["missing_current_requirements"])
        self.assertEqual(out["dimensions"]["lyrics"]["state"],"NO_RETAINED_FINDING")
        plan["review_finding_ids"]=["foreign"]
        with self.assertRaisesRegex(ValueError,"finding links"):p.professional(z)
if __name__=="__main__":unittest.main()
