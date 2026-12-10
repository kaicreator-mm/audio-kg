"""A03 historical receipt-only timing ACU adapter. No audio or executor."""
import copy
import hashlib
import json
import acu_contract as acu
import sap_v2_contract as sap
import technical_registry as registry
import r4_r5_consumption as old

BASE="75700c67a77628ec0f0bef6b74438531eb01e343"
BASE_INDEX="b101a2783695efd35c38826816e33e8f9b0a095f"
A01="c3f7d72bd1a7a4ae0dd38f64338e59434e17b4d0"
X49="5f94aabece300d8421d722eaccb12ef8620e32a6"
X48="EXPANDED-TIMING-BASELINE-DEV-ACTUAL-RESULT.json"
MANIFEST="c9ce3ea81d82bef0f7cc81154b4f10d3c37877a0d39239f649a815478eee344f"
CAP="CAP-R41-TIMING-EDIT@1"
ALIAS="vocal.timing.edit"
PREFIX="pipelines/music-analysis/music_algorithms/"
SOURCE={"wsola":(PREFIX+"vocal_local_timing.py","83b13dec3ce582b596270300cc42503ba91d521d","edit_local_timing"),
        "atempo":(PREFIX+"vocal_timing_baseline.py","2422999b833b7c9ed3ae1f502e0f1703ec337f5f","atempo_local")}
IMPL={k:"IMPL-R41-TIMING-"+k.upper()+"@1" for k in SOURCE}
BINARY="bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6"
BUDGET=dict(cpu_threads=1,gpu_bytes=0,memory_bytes=33554432,disk_bytes=0,timeout_seconds=5)
SCOPE=old.SCOPE


def require(ok,msg):
    sap.need(ok,msg)


def sha(b):return hashlib.sha256(b).hexdigest()


def _doc(raw,pin):
    require(type(raw) is bytes and old.blob(raw)==pin,"immutable source pin")
    return json.loads(raw)


def _request(entry):
    return dict(consumer=entry["consumers"][0],route=entry["route"],
                source_sha256=entry["source_sha256"],input_pcm_sha256=entry["input_pcm_sha256"],
                candidate_pcm_sha256=entry["candidate_pcm_sha256"],scope=SCOPE,rights_receipt_sha256=MANIFEST)


def _flags(q):
    return all(q.get(k) is False for k in ("execution_authority","production_adoption","publication","r5_activation")) and q.get("acceptedClaims")==0


def fragment_for(implementation_bytes, evidence_raw, historical_raw):
    """Build the sole A03 registry fragment; the existing builder owns validation."""
    require(set(implementation_bytes)=={x[0] for x in SOURCE.values()},"implementation source set")
    old.catalog(evidence_raw)
    _doc(historical_raw,X49)
    records=[]
    for route,(path,pin,entry) in SOURCE.items():
        require(old.blob(implementation_bytes[path])==pin,"implementation bytes")
        alg="ALG-R41-TIMING-"+route.upper()
        records.append(dict(id=alg,version=1,kind="ALGORITHM",title=route,state="DISCOVERED",
                            scope="Explicit nominal local timing, historical DEV only",refs={"papers":[]}))
        records.append(dict(id=IMPL[route].split("@")[0],version=1,kind="IMPLEMENTATION",
                            title=route,state="LIMITED",scope=SCOPE,
                            reason="Historical receipt only; no independent natural timing or new execution rights",
                            assets=[dict(path=path,commit=BASE,blob=pin)],entry=entry,
                            refs={"algorithms":[alg+"@1"]},evidence=["A03:X48","A03:X49"],
                            license_state="UNRESOLVED_FOR_NEW_ADOPTION",runtime_state="HISTORICAL_ONLY",
                            historical_binary_sha256=BINARY if route=="atempo" else None))
    records.append(dict(id=CAP.split("@")[0],version=1,kind="CAPABILITY",title=ALIAS,state="LIMITED",
                        scope=SCOPE,reason="Two retained comparators, no automatic winner or execution",
                        roles=["production"],refs={"implementations":list(IMPL.values())},evidence=["A03:X48","A03:X49"]))
    return dict(format=registry.FORMAT,owner="A03",records=records,
                roles={"production":{"capabilities":[CAP],"gap":"Historical readback only, not SAP production fitness"}},
                evaluations=[dict(id="A03:X48",receipt_sha256=sha(evidence_raw[X48]),scope=SCOPE,result="LIMITED"),
                             dict(id="A03:X49",receipt_sha256=sha(historical_raw),scope=SCOPE,result="LIMITED")])


class Readback:
    """Replays already accepted metadata decisions, never resolves fresh audio rights."""
    def __init__(self, *, index_raw, inventory_raw, fragment_raw, implementation_bytes, evidence_raw, historical_raw, integrated_registry=False):
        base=_doc(index_raw,BASE_INDEX)
        require(base["format"]==registry.FORMAT and "production" in base["roles"],"existing index")
        inventory=_doc(inventory_raw,A01)
        require(any(x["id"]==ALIAS and x["disposition"]=="ADAPT" for x in inventory["units"]),"A01 unit")
        local=inventory["local"]["timing"]["implementation"]
        require(all(any(x["path"]==path and x["blob_sha"]==pin for x in local) for path,pin,_ in SOURCE.values()),"A01 implementation")
        self._raw=dict(evidence_raw)
        self._historical=_doc(historical_raw,X49)
        self._x48=_doc(self._raw[X48],old.PINS[X48])
        require(self._x48["exit"]==0 and self._historical["exit"]==0,"historical exit")
        expected=fragment_for(implementation_bytes,self._raw,historical_raw)
        fragment=json.loads(fragment_raw)
        require(fragment==expected,"registry fragment drift")
        require(not set(base["records"]) & {registry.key(r) for r in fragment["records"]},"registry collision")
        # Build a scoped discovery projection with existing registry implementation.
        # It is not a persisted alternative registry or a consumer production binding.
        require(type(integrated_registry) is bool,"registry mode")
        self.integrated_registry=integrated_registry
        resolvers=dict(verify_git=lambda a:a["commit"]==BASE and a["path"] in implementation_bytes
                and old.blob(implementation_bytes[a["path"]])==a["blob"],
            verify_evidence=lambda *args:False,verify_qualification=lambda *args:False)
        if integrated_registry:
            self._index=registry.extend_index(base,fragment,base_sha256=registry.sha(registry.canonical(base)),**resolvers)
        else:
            self._index=registry.build([fragment],{"production"},base["evaluations"],**resolvers)
        self._index_sha=registry.sha(registry.canonical(self._index))
        self._fragment_sha=sha(fragment_raw)
        self._historical_sha=sha(historical_raw)
        self._rows={x["source_sha256"]:x for x in self._x48["actual"]["rows"]}
        require(len(self._rows)==4 and {x["ordinal"] for x in self._rows.values()}=={31,41,61,71},"fixed source denominator")
        self._entries=old.catalog(self._raw)
        self._decisions={}
        for q in self._historical["actual"]["decisions"]:
            e=q["entry"];key=(e["route"],e["source_sha256"])
            require(key not in self._decisions and e==self._entries[key] and _flags(q),"X49 exact entry")
            require(q["request_sha256"]==acu.digest(_request(e)),"X49 historical manifest request")
            require(q["state"]==("EVALUATION_ONLY" if e["state"]=="CANDIDATE" else e["state"]),"X49 state")
            self._decisions[key]=q
        require(set(self._decisions)==set(self._entries),"X49 denominator")

    def historical_sources(self):
        return [dict(source_sha256=s,ordinal=r["ordinal"],scope=SCOPE)
                for s,r in sorted(self._rows.items(),key=lambda x:x[1]["ordinal"])]

    def discover(self):
        closure=registry.query(self._index,CAP)
        require(closure[CAP]["refs"]["implementations"]==list(IMPL.values()),"registry candidates")
        return dict(capability=ALIAS,registry_record=CAP,registry_sha256=self._index_sha,
                    candidates=[dict(route=k,record=IMPL[k],state=closure[IMPL[k]]["state"]) for k in SOURCE],
                    scope=SCOPE,execution_authority=False)

    def describe(self,route):
        require(route in SOURCE,"unknown route")
        path,pin,entry=SOURCE[route]
        closure=registry.query(self._index,CAP)
        record=closure[IMPL[route]]
        require(record["assets"]==[dict(path=path,commit=BASE,blob=pin)] and record["state"]=="LIMITED","registry route")
        return dict(format=acu.FORMAT,capability_id=ALIAS,contract_version="0.1.0",
            implementation_id=IMPL[route],implementation_version="1.0.0",
            implementation_pin=acu.digest(record),registry_sha256=self._index_sha,
            qualification_ref="A03:X49",qualification_state="LIMITED",
            problem="Explicit nominal timing edit",when="Exact retained X48/X49 receipt only",
            not_when="New rendering, natural timing inference or cross-route candidate",
            input_roles=["source","target"],output_kind="audio",
            parameters={"shift_frames":dict(unit="frames",minimum=1920,maximum=1920,default=1920),
                        "fade_frames":dict(unit="frames",minimum=960,maximum=960,default=960)},
            applicability_refs=["A03:X48"],license_ref="A03:historical-private-rd-only",
            requirements_ref="A03:receipt-metadata-only",evidence_refs=["A03:X48","A03:X49"],
            experience_refs=["X47","X48","X49"],latency_policy="MEASURED",clock_policy="EXPLICIT_MAP",
            budget_limits=copy.deepcopy(BUDGET),bypass_policy="NO_CHANGE")

    def _bound(self,route,source):
        require(route in SOURCE and source in self._rows,"route/source")
        row=self._rows[source];q=row["routes"][route];receipt=q["receipt"]
        entry=self._entries[("timing_"+route,source)]
        historical=self._decisions[("timing_"+route,source)]
        s,t=row["source_anchors"],row["target_anchors"];n=row["frames"]
        require(type(n) is int and len(s)==len(t)==3 and all(type(x) is int for x in s+t),"anchor shape")
        require(0<=s[0]<s[1]<s[2]<=n and s[0]==t[0] and s[2]==t[2] and t[1]-s[1]==1920
                and min(s[1]-s[0],s[2]-s[1],t[1]-t[0],t[2]-t[1])>=9600,"anchor geometry")
        require(receipt["source_anchors"]==s and receipt["target_anchors"]==t
                and receipt["start"]==s[0] and receipt["stop"]==s[2] and receipt["fade_frames"]==960,"route receipt map")
        require(receipt["input_sha256"]==row["reference_pcm_sha256"]==entry["input_pcm_sha256"]
                and receipt["output_sha256"]==entry["candidate_pcm_sha256"]
                and q["wav_sha256"]==entry["wav_sha256"],"route artifact lineage")
        if route=="atempo":
            require(receipt["frames"]==n and receipt["ffmpeg_sha256"]==BINARY,"historical atempo")
        else:
            require(receipt["input_frames"]==receipt["output_frames"]==n and receipt["nominal_map_only"] is True,"historical wsola")
        clock=dict(sample_rate_hz=48000,frame_count=n,source_channels=1)
        pcm=entry["input_pcm_sha256"];cid=acu.clock_id(source,pcm,clock)
        ref="A03:X49"
        common=dict(source_sha256=source,pcm_sha256=pcm,clock=clock,clock_id=cid,start_frame=s[0],end_frame=s[2],authority_ref=ref)
        src=dict(role="source",kind="audio",artifact_sha256=source,lineage_sha256=self._historical_sha,**common)
        target=dict(role="target",kind="control",artifact_sha256=acu.digest(dict(route=route,source_anchors=s,target_anchors=t)),
                    lineage_sha256=acu.digest(receipt),**common)
        return row,q,entry,historical,{"source":src,"target":target}

    def request(self,route,source):
        d=self.describe(route);row,q,e,h,handles=self._bound(route,source)
        return dict(descriptor_sha256=acu.descriptor(d),implementation_pin=d["implementation_pin"],
                    registry_sha256=d["registry_sha256"],route=d["implementation_id"],mode="EVALUATION_ONLY",
                    scope=SCOPE,artifacts=copy.deepcopy(handles),parameters={"shift_frames":dict(unit="frames",value=1920),
                    "fade_frames":dict(unit="frames",value=960)},evidence_refs=d["evidence_refs"],
                    authority_ref="A03:X49",resources=copy.deepcopy(BUDGET))

    def plan(self,route=None,source=None,request=None):
        if request is None:return acu.plan(None)
        try:
            d=self.describe(route);row,q,e,h,handles=self._bound(route,source)
            expected=self.request(route,source)
        except (ValueError,KeyError,TypeError):
            return dict(state="REJECTED",reason="unknown or invalid route/source",execution_authority=False)
        # Match the prior receipt, not a fresh authorization or current artifact check.
        # Request equality also binds the selected source and nominal map even if a
        # caller recomputes clock/descriptor digests after substitution.
        return acu.plan(d,request,
            verify_registry=lambda x:x==d and registry.sha(registry.canonical(self._index))==self._index_sha,
            verify_artifact=lambda role,x:x==handles[role],
            verify_evidence=lambda x,r:h["entry"]==e and h["request_sha256"]==acu.digest(_request(e)),
            check_applicability=lambda x,r:r==expected,
            authorize=lambda x,r:r==expected and h["state"]=="EVALUATION_ONLY" and _flags(h))

    def evaluate(self,route=None,source=None,request=None):
        p=self.plan(route,source,request)
        result=dict(plan=p,readback_scope="PINNED_HISTORICAL_METADATA_ONLY",new_render=False,
                    current_artifact_availability="NOT_CHECKED",current_audio_authority=False,
                    execution_authority=False,production_adoption=False,publication=False,
                    engineering_status="NOT_ASSESSED",natural_timing="NOT_ASSESSED",listening="NOT_ASSESSED")
        if p["state"]!="EVALUATION_ONLY":return result
        row,q,e,h,handles=self._bound(route,source)
        # X49 pure decision replay using verified prior metadata; these callbacks
        # are deliberately restricted to the exact past request and entry.
        req=_request(e)
        replay=old.decide(self._raw,req,
            authorize=lambda source,scope,manifest:(source,scope,manifest)==(e["source_sha256"],SCOPE,MANIFEST)
                and h["request_sha256"]==acu.digest(req) and h["state"]=="EVALUATION_ONLY",
            verify_artifact=lambda x:x==e and h["entry"]==x and h["state"]=="EVALUATION_ONLY")
        require(replay==h,"X49 decision readback drift")
        reduction=1-q["log_rms_mae"]/row["bypass_log_rms_mae"]
        require(abs(reduction-q["relative_reduction"])<1e-12,"historical metric arithmetic")
        thresholds=self._x48["thresholds"]
        engineering=(reduction>=thresholds["real_log_rms_mae_reduction_min"]
            and q["median_mapped_pitch_error_cents"]<=thresholds["real_mapped_pitch_error_cents_max"]
            and q["paired_frames"]==row["reference_frames"])
        require(engineering==q["gate_pass"],"historic engineering gate")
        result.update(ordinal=row["ordinal"],route=route,entry=copy.deepcopy(e),
            engineering_status="HISTORICAL_PASS" if engineering else "HISTORICAL_FAIL",
            prior_request_sha256=h["request_sha256"],candidate_receipt_sha256=acu.digest(q["receipt"]),
            nominal_rms_reduction=reduction,mapped_pitch_error_cents=q["median_mapped_pitch_error_cents"],
            paired_frames=q["paired_frames"],historical_run="RENDERED_DEV",new_run="NOT_RUN",
            quality_status="NOT_ASSESSED",historical_rights_ref="#376/7584963728",winner=None)
        return result

    def negative_history(self):
        return [dict(route=e["route"],ordinal=e["ordinal"],state=q["state"],execution_authority=False)
                for k,e in self._entries.items() if e["route"]=="pitch_envelope_timing"
                for q in [self._decisions[k]]]
