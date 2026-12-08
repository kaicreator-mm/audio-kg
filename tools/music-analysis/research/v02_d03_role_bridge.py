"""Read-only E08 source-bound role evidence, not canonical role promotion."""
import json,pathlib,sys,sqlite3,unittest
from fractions import Fraction
import numpy as np
import sap,unified
import v02_durable_job as j
from knowledge_consumption import integrity
from v02_d03_successor_controller import WAVES
P=pathlib.Path
CUM="db35374e0ec7d26f2244f7df6a60ebe450d6e4ea22283998c280f34be6106969"
FULL="1b9925c0bba15810b16ef7ca9ea01783023eb6305f5c519d57da37d93fe6f3d4"
ROLES=("vocals","bass","drums","other")
def pin(p,h):
    j.need(p.is_file() and not p.is_symlink() and j.digest(p)==h,"exact receipt")
    return json.loads(p.read_bytes())
def region(N,R,M):
    j.need(type(N) is int and R in (44100,48000) and N>=4*R and M==round(Fraction(N*44100,R)),"whole model geometry")
    a=(N//(2*R))*R;b=a+2*R
    u=round(Fraction(a*44100,R));v=round(Fraction(b*44100,R))
    j.need(0<=a<b<=N and 0<=u<v<=M and v-u==88200,"bounded nominal region")
    return [a,b],[u,v]
def structure(s,N):
    j.need(s["section_truth"]=="NOT_ASSESSED" and len(s["repetition_pairs"])<=40,"structure candidate scope")
    def bounds(v):return len(v)==2 and all(type(x) is int for x in v) and 0<=v[0]<v[1]<=N
    b=s["boundaries"];p=s["repetition_pairs"]
    j.need(all(type(x["frame"]) is int and 0<x["frame"]<N and np.isfinite(x["novelty"]) for x in b) and len({x["frame"] for x in b})==len(b),"boundary geometry")
    j.need(all(bounds(x["a"]) and bounds(x["b"]) and x["a"][1]<=x["b"][0] and np.isfinite(x["similarity"]) and -1<=x["similarity"]<=1 for x in p),"recurrence geometry")
    j.need(all(bounds(x["interval"]) for x in s["blocks"]),"structure block support")
    return dict(boundaries=b,repetition_pairs=p,blocks=s["blocks"],analysis_rate_hz=s["analysis_rate_hz"],analysis_block_frames=s["analysis_block_frames"],novelty_threshold=s["novelty_threshold"],boundary_state="CANDIDATE" if b else "NO_RETAINED_BOUNDARY",pair_limit_reached=len(p)==40,section_truth="NOT_ASSESSED",canonical_sections="NOT_RUN")
def main(w,out):
    cum=pin(w/"v02-r1-e08-d03-successor-data03-315-72f2c858/cumulative-all18.private.json",CUM)
    mixroot=w/"v02-r1-e08-full-mix-315-75a37560";mix=pin(mixroot/"result.private.json",FULL)
    j.need(cum["actual"]==mix["actual_mix"]==18,"fixed valid cohort")
    roots={1:w/"v02-r1-e08-d03-successor-315-67c9e01a/delivery",4:w/"v02-r1-e08-d03-successor-geometry-315-6e071a97/04",12:w/"v02-r1-e08-d03-successor-recovery-315-012d6381/12"}
    for wave,ns in (("data01-315-3b4d363e",(10,2,8)),("data02-315-72f2c858",(3,7,9,13,18,11)),("data03-315-72f2c858",(16,19,17,14,5,15))):
        for n in ns:roots[n]=w/("v02-r1-e08-d03-successor-"+wave)/("%02d"%n)
    d=w/"v02-r1-e08-d03-full-315-2feebe39"
    prod={1:(d/"job",pin(d/"result.private.json","d9e516320ab93aee6ef0254e1ea864c01f34d8993bcd4431778b009823712e81"))}
    d=w/"v02-r1-e08-d03-batch-315-0771052c"
    for x in pin(d/"result.private.json","435640a2ae263676ca703a9e46830aecec68835509f53870278fa92c102e2346")["rows"]:prod[x["ordinal"]]=(d/("job-%02d"%x["ordinal"]),x)
    for wave,folder,h,ch,ns in WAVES:
        d=w/folder;z=pin(d/"result.private.json",h);j.need([x["ordinal"] for x in z["rows"]]==ns,"wave membership")
        for x in z["rows"]:prod[x["ordinal"]]=(d/("job-%02d"%x["ordinal"]),x)
    j.need(set(roots)==set(prod)=={x["ordinal"] for x in cum["rows"]},"source set")
    rows=[]
    for row in cum["rows"]:
        n=row["ordinal"];p=roots[n];z=pin(p/"result.private.json",row["checkpoint_sha256"])
        v=json.loads((p/"profile.json").read_bytes());vh=v.pop("profile_sha256");j.need(vh==row["profile_sha256"]==j.sha(sap.canonical(v)),"profile identity")
        source=v["anchor"]["source_sha256"];j.need(v["anchor"]["seal_sha256"]==z["seal_sha256"]==row["seal_sha256"],"successor binding")
        sealed=p/"published"/source/z["build_id"];j.need(sap.verify(sealed,expected_seal=z["seal_sha256"])==z["build_id"],"current seal")
        job,x=prod[n];key="d03-full-%02d"%n;j.need(j.status(job,x["plan_sha256"])["states"]=={key:"DONE"},"producer terminal")
        d=job/key/"1";t=pin(d/"terminal.json",x["terminal_sha256"]);s=pin(d/"outputs/result.json",x["result_sha256"])
        j.need(t["worker_exit"]==t["validator_exit"]==s["acceptedClaims"]==0 and s["source_sha256"]==source and s["clock"]==v["clock"] and s["reference_quality"]==s["individual_stem_alignment"]=="NOT_ASSESSED","stem source binding")
        N,R=s["clock"]["frame_count"],s["clock"]["sample_rate_hz"];M=s["stem_model_interval"][1];native,model=region(N,R,M)
        j.need(s["stem_model_interval"]==[0,M] and s["clock"]["source_channels"]==2 and set(s["stem_assets"])==set(ROLES),"stem roles")
        stems={}
        for k in ROLES:
            name=k+".model.npy";a=s["stem_assets"][k];q=sap.safe(d/"outputs",name);ref=t["artifacts"][name]
            j.need(q.stat().st_size==a["bytes"]==ref["bytes"] and j.digest(q)==a["sha256"]==ref["sha256"] and (a["frames"],a["rate"],a["channels"])==(M,44100,2),"exact retained waveform")
            y=np.load(q,mmap_mode="r",allow_pickle=False);j.need(y.shape==(M,2) and y.dtype==np.dtype("<f4"),"model waveform geometry")
            clip=np.ascontiguousarray(y[model[0]:model[1]],dtype="<f4");j.need(clip.shape==(88200,2) and np.isfinite(clip).all(),"bounded region")
            stems[k]=dict(asset_sha256=a["sha256"],bytes=a["bytes"],model_rate_hz=44100,model_frames=M,model_interval=model,native_nominal_interval=native,region_sha256=j.sha(clip.tobytes()),rms=float(np.sqrt(np.mean(clip.astype(np.float64)**2))),mapping="NOMINAL_RATIONAL_CLOCK_NOT_ACOUSTIC_ALIGNMENT",canonical_role="NOT_RUN")
        mr=next(a for a in mix["rows"] if a["ordinal"]==n);d=mixroot/"job"/("full-mix-%02d"%n)/"1";mt=pin(d/"terminal.json",mr["terminal_sha256"]);m=pin(d/"outputs/result.json",mr["result_sha256"])
        db=sqlite3.connect((d/"outputs/unified.sqlite").as_uri()+"?mode=ro&immutable=1",uri=True)
        try:
            mm,mi=integrity.read(db,source,"v02-r1:retained-full-mix-candidate",m["stage_identity"],unified.identity)
            integrity.check_history(db,source,"v02-r1:retained-full-mix-candidate",m["stage_identity"],mm,unified.identity)
        finally:db.close()
        o=mm["observation"];j.need(mt["state"]=="DONE" and mt["worker_exit"]==mt["validator_exit"]==0 and j.sha(sap.canonical(mm))==m["payload_sha256"]==mr["payload_sha256"] and o["source_sha256"]==source and o["clock"]==s["clock"] and o["interval"]==[0,N],"structure source and ledger")
        st=structure(o["structure"],N);j.need(len(st["boundaries"])==mr["structure_boundaries"] and len(st["repetition_pairs"])==mr["repetition_pairs"],"structure counts")
        missing={a["kind"].removeprefix("missing_"):a for a in v["missing_records"]}
        j.need(len(missing)==12 and all(a["state"]=="MISSING" for a in missing.values()),"original missingness")
        disposition={k:("RETAINED_MODEL_RATE_WAVEFORM_NOT_CANONICAL" if k.startswith("stem_") else "RETAINED_STRUCTURE_CANDIDATE_NOT_SEMANTIC_SECTIONS" if k=="sections" else "LINEAGE_EXISTS_NOT_STAGE_LINK_ROLE" if k=="stage_links" else "NO_QUALIFIED_ROLE_EVIDENCE") for k in missing}
        evidence=dict(format="audio-kg-e08-role-evidence-bridge/1",ordinal=n,anchor=v["anchor"],parent_seal_sha256=z["parent_seal_sha256"],profile_sha256=vh,clock=s["clock"],producer_terminal_sha256=x["terminal_sha256"],producer_result_sha256=x["result_sha256"],mix_terminal_sha256=mr["terminal_sha256"],mix_payload_sha256=mr["payload_sha256"],stem_assets=stems,structure=st,missing_disposition=disposition,canonical_roles_unchanged=True,rights="UNKNOWN",acceptedClaims=0)
        f=out/("%02d.json"%n);j.atomic(f,evidence)
        rows.append(dict(ordinal=n,receipt_sha256=j.digest(f),stems=len(stems),region_reads=len(stems),stem_rate=44100,native_rate=R,boundaries=len(st["boundaries"]),pairs=len(st["repetition_pairs"]),pair_limit_reached=st["pair_limit_reached"],missing=disposition,original_seal_unchanged=True))
        print("ROLE_BRIDGE_MEMBER",n,flush=True)
    result=dict(format="audio-kg-e08-role-evidence-bridge-cumulative/1",actual=len(rows),rows=rows,source_decode_calls=0,model_calls=0,new_audio_files=0,canonical_promotions=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",result);print("ROLE_BRIDGE_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result),sort_keys=True),flush=True)
class Tests(unittest.TestCase):
    def test_regions(self):
        self.assertEqual(region(480000,48000,441000),([240000,336000],[220500,308700]))
        self.assertEqual(region(441000,44100,441000),([220500,308700],[220500,308700]))
    def test_bad_geometry(self):
        for z in [(480000,48000,441001),(100,48000,92),(480000,22050,960000)]:
            with self.assertRaises(ValueError):region(*z)
    def test_structure(self):
        s=dict(section_truth="NOT_ASSESSED",repetition_pairs=[],boundaries=[],blocks=[dict(interval=[0,10])],analysis_rate_hz=22050,analysis_block_frames=4,novelty_threshold=0.1)
        self.assertEqual(structure(s,10)["boundary_state"],"NO_RETAINED_BOUNDARY")
        s["boundaries"]=[dict(frame=10,novelty=.4)]
        with self.assertRaises(ValueError):structure(s,10)
if __name__=="__main__":main(P(sys.argv[1]),P(sys.argv[2]))
