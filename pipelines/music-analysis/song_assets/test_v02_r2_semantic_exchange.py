import copy,json,unittest
from r03q_combined import sha
from v02_r2_semantic_exchange import FORMAT,MODULES,DIMENSIONS,inspect,schema,migrate_legacy

CLOCK={"kind":"DECODED_SOURCE_FRAME","interval_semantics":"HALF_OPEN","frame_count":1000,"sample_rate_hz":100}
SOURCE="a"*64;REQUEST="b"*64;TASK="fixture"
def raw(x):return json.dumps(x,sort_keys=True,allow_nan=False).encode()
def fixture():
    f=dict(id="F1",claim="candidate",kind="AUDIO_OBSERVATION",interval_s=[1,2],evidence_ids=["E1"],
           audio_cue="sound",confidence="LOW",limitations=["not verified"],alternative=None)
    dims={d:dict(status="NOT_ASSESSED",summary="",findings=[],missing=["not assessed"]) for d in DIMENSIONS}
    dims["rhythm"]=dict(status="OBSERVED",summary="candidate",findings=[f],missing=[])
    return dict(format=FORMAT,pilot_id=TASK,source_sha256=SOURCE,request_sha256=REQUEST,
        status="COMPLETE_CANDIDATE",access=dict(audio="FULL_AUDIO_ANALYZED",analyzed_intervals_s=[[0,10]],files_read=[],limitations=[]),
        model_reported=None,language=dict(language=None,confidence="UNASSESSED",notes=""),dimensions=dims,
        sections=[],lyrics=[],adaptation=[],candidate_relations=[],conflicts=[],
        feedback={k:dict(status="NOT_ASSESSED",items=[],reason="not requested") for k in MODULES},
        quality=dict(independent_accuracy="NOT_ASSESSED",rights="UNKNOWN",acceptedClaims=0,limitations=[]))
def check(z):
    b=raw(z);return inspect(b,task_id=TASK,source_sha=SOURCE,request_sha=REQUEST,clock=CLOCK,evidence_ids=["E1"],expected_sha=sha(b),max_bytes=300000)
class Exchange(unittest.TestCase):
    def test_full(self):self.assertEqual(check(fixture())["findings"],1)
    def test_partial(self):
        z=fixture();z["status"]="PARTIAL_CANDIDATE";z["access"].update(audio="PARTIAL_AUDIO_ANALYZED",analyzed_intervals_s=[[0,3]])
        self.assertEqual(check(z)["declared_coverage_frames"],[[0,300]])
    def test_blocked(self):
        z=fixture();z["status"]="BLOCKED_SOURCE_ACCESS";z["dimensions"]={};z["access"].update(audio="NOT_ACCESSED",analyzed_intervals_s=[])
        self.assertEqual(check(z)["findings"],0)
    def test_typed_feedback(self):
        z=fixture();z["feedback"]["FeatureRequest"]=dict(status="CANDIDATE",reason=None,items=[dict(id="Q1",target="beat",issue="uncertain",evidence_ids=["E1"],interval_s=[1,2],proposal="compare",priority="P1",test="paired",finding_ids=["F1"],limitations=["not truth"])])
        self.assertEqual(check(z)["feedback_items"],1)
    def reject(self,change):
        z=fixture();change(z)
        with self.assertRaises(ValueError):check(z)
    def test_wrong_source(self):self.reject(lambda z:z.update(source_sha256="c"*64))
    def test_wrong_request(self):self.reject(lambda z:z.update(request_sha256="c"*64))
    def test_claim(self):self.reject(lambda z:z["quality"].update(acceptedClaims=1))
    def test_rights(self):self.reject(lambda z:z["quality"].update(rights="GRANTED"))
    def test_extra(self):self.reject(lambda z:z.update(extra=1))
    def test_bad_ref(self):self.reject(lambda z:z["dimensions"]["rhythm"]["findings"][0].update(evidence_ids=["bad"]))
    def test_bad_time(self):self.reject(lambda z:z["dimensions"]["rhythm"]["findings"][0].update(interval_s=[2,1]))
    def test_subframe(self):self.reject(lambda z:z["dimensions"]["rhythm"]["findings"][0].update(interval_s=[1,1.000001]))
    def test_gap(self):self.reject(lambda z:z["access"].update(analyzed_intervals_s=[[0,3],[4,10]]))
    def test_duplicate_id(self):self.reject(lambda z:z["conflicts"].append(copy.deepcopy(z["dimensions"]["rhythm"]["findings"][0])))
    def test_unassessed(self):self.reject(lambda z:z["dimensions"]["rhythm"].update(status="NOT_ASSESSED"))
    def test_unbound_relation(self):self.reject(lambda z:z["candidate_relations"].append(dict(subject="a",predicate="p",object="b",finding_ids=[],evidence_ids=[],status="CANDIDATE",limitations=[])))
    def test_bad_feedback(self):self.reject(lambda z:z["feedback"]["FeatureRequest"].update(status="CANDIDATE",reason=None))
    def test_duplicate_json(self):
        b=b'{"format":1,"format":2}'
        with self.assertRaises(ValueError):inspect(b,task_id=TASK,source_sha=SOURCE,request_sha=REQUEST,clock=CLOCK,evidence_ids=[],expected_sha=sha(b),max_bytes=300000)
    def test_byte_bound(self):
        b=raw(fixture())
        with self.assertRaises(ValueError):inspect(b,task_id=TASK,source_sha=SOURCE,request_sha=REQUEST,clock=CLOCK,evidence_ids=[],expected_sha=sha(b),max_bytes=10)
if __name__=="__main__":unittest.main()
