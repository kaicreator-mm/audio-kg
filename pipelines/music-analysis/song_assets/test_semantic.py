import copy,unittest,pathlib
import sap,semantic
CONTRACT=pathlib.Path(__file__).resolve().parents[3]/"docs/architecture/v020/song-assets"
class TestSemantic(unittest.TestCase):
    def fixture(self):
        card=dict(artifact_id="beat",artifact_sha256="3"*64,locator="record:beat-1",start_frame=100,end_frame=None,facts={"record_id":"beat-1","kind":"beat","value":{"bpm":120}})
        ev=dict(content_sha256="a"*64,cards=[card])
        ref={k:card[k] for k in ("artifact_id","locator","start_frame","end_frame")}
        dims={k:dict(status="UNASSESSED",reason="fixture") for k in ("composition","harmony","rhythm","lyrics","lyric_melody","vocal","arrangement","structure","production","style","overall")}
        finding=dict(id="f",dimension="rhythm",kind="STRENGTH",epistemic="INTERPRETATION",statement="Candidate pulse interpretation",rationale="reference to supplied beat",context=None,alternative=None,evidence=[dict(ref,role="SUPPORT")],related_finding_ids=[],limitations=["not listened"],transfer=None)
        review=dict(format="audio-kg-song-review/1",content_sha256="a"*64,review_profile_sha256="b"*64,run_provenance_id="run",status="PARTIAL",scope=dict(mode="TEXT_LLM_EVIDENCE",audio_access="NOT_USED",coverage=[],limitations=["fixture"]),dimensions=dims,summary=dict(distinctive="candidate",strengths="candidate",limitations="fixture",creative_takeaways="candidate"),findings=[finding],acceptedClaims=0)
        plan=dict(id="p",kind="CROSS_LANGUAGE_COVER",title="Language fit",goal="phrase shape",target_style=None,source_language="my",target_language="zh",rationale="candidate",readiness="NEEDS_INPUT",preserve=["rhythm"],changes=[dict(dimension="LYRICS",description="assess phrasing",scope=None,expected_effect="possible fit",risk="unknown text")],controls=dict(transpose_semitones=None,target_bpm=None,target_key=None,vocal_range_hz=None),language_adaptation=dict(source="my",target="zh",source_text_state="UNKNOWN",alignment_state="UNKNOWN",strategy="BALANCED",fit_notes="unassessed",issues=[],required_inputs=["lyrics"],phrase_notes=[]),asset_ids=["beat-1"],review_finding_ids=["f"],evidence=[ref],required_inputs=["lyrics"],constraints=["fixture"],evaluation=["check phrasing"],rights_check="REQUIRED_BEFORE_EXECUTION")
        adapt=dict(format="audio-kg-creative-adaptation/1",content_sha256="a"*64,profile_sha256="b"*64,run_provenance_id="run",status="PARTIAL",summary="candidate",limitations=["fixture"],plans=[plan],acceptedClaims=0)
        return ev,dict(review=review,adaptation=adapt)
    def test_one_bounded_callback_and_grounding(self):
        ev,out=self.fixture();calls=[]
        def call(raw):calls.append(raw);return sap.canonical(out)
        self.assertEqual(semantic.request_text_pair(call,ev,CONTRACT,"b"*64,"run",["zh"]),out)
        self.assertEqual(len(calls),1)
        with self.assertRaises(ValueError):semantic.request_text_pair(call,ev,CONTRACT,"b"*64,"run",["zh"],max_input_bytes=1)
        self.assertEqual(len(calls),1)
    def test_bad_refs_language_measurement(self):
        ev,out=self.fixture()
        for mutation in ("ref","language","measurement","verified"):
            x=copy.deepcopy(out)
            if mutation=="ref":x["review"]["findings"][0]["evidence"][0]["locator"]="record:invented"
            if mutation=="language":x["adaptation"]["plans"][0]["language_adaptation"]["target"]="en"
            if mutation=="measurement":x["review"]["findings"][0].update(kind="OBSERVATION",epistemic="MEASUREMENT")
            if mutation=="verified":x["adaptation"]["plans"][0]["language_adaptation"].update(source_text_state="VERIFIED",alignment_state="QUALIFIED")
            with self.assertRaises(ValueError):semantic.validate_text_pair(x,ev,CONTRACT,"b"*64,"run",["zh"])

    def test_full_event_summary_overlap_and_privacy(self):
        def lyric(a,b,text):
            return dict(record_type="event",kind="lyric",state="CANDIDATE",start_frame=a,end_frame=b,value=dict(alignment="INPUT_CHUNK",text_state="TEXT",text=text))
        rows=[lyric(0,40,"PRIVATE"),lyric(20,70,"SECRET")]
        result=semantic.event_summary(rows,100)
        self.assertEqual(result["candidate_frames"],70)
        self.assertEqual(result["record_count"],2)
        self.assertNotIn("PRIVATE",str(result))
        self.assertNotIn("SECRET",str(result))
        self.assertIsNone(semantic.event_summary([],100))

    def test_full_chord_summary_abstains(self):
        def chord(a,b,label,state):
            return dict(record_type="event",kind="chord",state=state,start_frame=a,end_frame=b,value=dict(label=label))
        result=semantic.event_summary([chord(0,20,"C:maj","CANDIDATE"),chord(20,100,None,"AMBIGUOUS")],100)
        self.assertEqual(result["labeled_frames"],20)
        self.assertEqual(result["analyzed_frames"],100)
        self.assertEqual(result["label_counts"],{"C:maj":1})
        self.assertEqual(result["state_counts"],{"AMBIGUOUS":1,"CANDIDATE":1})

    def test_prompt_includes_frozen_schema_and_epistemic_scope(self):
        import json
        ev,out=self.fixture();captured=[]
        def callback(raw):
            captured.append(json.loads(raw))
            return sap.canonical(out)
        semantic.request_text_pair(callback,ev,CONTRACT,"b"*64,"run",["zh"])
        p=captured[0]
        self.assertEqual(p["prompt_version"],semantic.TEXT_PAIR_PROMPT_VERSION)
        self.assertEqual(p["evidence"],ev)
        self.assertEqual(p["response_schema"]["properties"]["review"],sap.read_json(CONTRACT/"song-review.schema.json"))
        self.assertEqual(p["response_schema"]["properties"]["adaptation"],sap.read_json(CONTRACT/"creative-adaptation.schema.json"))
        self.assertIn("You have NOT listened",p["task"])
        self.assertIn("ASR interval union is not text accuracy",p["task"])
        self.assertIn("Do not mistake analysis defects for defects in the song",p["task"])
        self.assertIn("NEEDS_INPUT",p["task"])


    def test_global_bpm_not_independent_estimates(self):
        rows=[dict(record_type="event",kind="beat",state="CANDIDATE",start_frame=f,end_frame=None,value={"bpm":136}) for f in [0,43,86,128,171]]
        result=semantic.event_summary(rows,200,100)
        self.assertEqual(result["bpm_candidate_quantiles"]["median"],136)
        self.assertIn("NOT_INDEPENDENT",result["bpm_value_semantics"])
        self.assertAlmostEqual(result["candidate_span_rate_bpm"],240/1.71)
        self.assertGreater(result["median_candidate_interval_bpm"],139)

    def test_tempo_comparison_preserves_conflict_and_octave(self):
        def card(a,l,f):
            return dict(artifact_id=a,locator=l,start_frame=None,end_frame=None,facts=f)
        beat=card("beats","whole",{"kind":"beat","bpm_candidate_quantiles":{"median":136.0},"candidate_span_rate_bpm":138.996,"median_candidate_interval_bpm":136.0})
        pulse=card("quality","json:/decoded_acoustic_qa/pulse_periodicity",{"candidates":[{"bpm":69.837,"autocorrelation":.53},{"bpm":139.675,"autocorrelation":.438}]})
        result=semantic.tempo_comparison([beat,pulse])
        self.assertEqual(result["comparisons"]["native_global_copied"]["status"],"OUTSIDE_2_PERCENT")
        self.assertEqual(result["comparisons"]["native_grid_span"]["status"],"WITHIN_2_PERCENT")
        self.assertTrue(result["native_estimates_share_producer"])
        self.assertEqual(len(result["source_refs"]),2)
        self.assertIsNone(semantic.tempo_comparison([beat]))
        pulse["facts"]["candidates"]=[]
        self.assertEqual(semantic.tempo_comparison([beat,pulse])["comparisons"]["native_global_copied"]["status"],"NO_PERIODICITY_CANDIDATE")
        pulse["facts"]["candidates"]=[{"bpm":68.0,"autocorrelation":.5}]
        row=semantic.tempo_comparison([beat,pulse])["comparisons"]["native_global_copied"]
        self.assertEqual(row["status"],"WITHIN_2_PERCENT")
        self.assertEqual(row["periodicity_multiplier"],2)
