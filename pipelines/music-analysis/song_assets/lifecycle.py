"""Native track lifecycle seam, using existing unified.track, not another
producer. Opt-in local resolved-input API, not a new GPU admission/CLI path.
Caller owns source authorization, producer deployment, locks, and guards.
"""
import contextlib,os,shutil,tempfile,time
from pathlib import Path
import unified
import sap,projection,catalog
from source_clock import NativeClock

class TrackAssets:
    def __init__(self,source,expected_sha,source_ref,contract,producer_head,producer_manifest,root,*,duration="standard-120",profile="generation-assets",max_stem_bytes=512*1024**2,resume_package=None):
        self.source=Path(source);self.root=Path(root)
        sap.need(sap.pin(expected_sha) and len(producer_head)==40 and sap.pin(producer_manifest),"producer/source pins")
        sap.need(sap.file_sha(Path(unified.__file__).parent/"SHA256SUMS")==producer_manifest,"producer manifest drift")
        self.content=expected_sha;self.ref=source_ref;self.contract=Path(contract)
        self.producer_head=producer_head;self.manifest=producer_manifest
        self.started_ns=time.monotonic_ns()
        self.clock=NativeClock(self.source,self.content,duration=duration,measure_quality=True)
        self.clock_ns=time.monotonic_ns()-self.started_ns
        self.profile=profile;self.max_stem_bytes=max_stem_bytes;self.ids={}
        self.root.mkdir(mode=0o700,parents=True,exist_ok=False)
        self.stems=None;self.alignment=None;self.stage_major_origin=None;self.alignment_scope=None
        self.active_stage=None;self.resume_package=Path(resume_package) if resume_package is not None else None
        self.reused_separation_identity=None
        self.stage_started_ns=None;self.stage_elapsed_ns={};self.retention_ns=None
    def begin(self,name):
        # Separation has an early callback before the worker and a second
        # callback before committing the observation. Include the worker.
        if self.active_stage==name and self.stage_started_ns is not None:return
        sap.need(self.active_stage is None,"overlapping native stage callbacks")
        self.active_stage=name;self.stage_started_ns=time.monotonic_ns()
    def check_stage(self,name,key):
        if name=="separation" and self.reused_separation_identity is not None:
            sap.need(key==self.reused_separation_identity,"resume separation identity mismatch")
    def reuse_stems(self,db,inp,config):
        """Reuse only a catalog-anchored, sealed exact successor package.
        Requested but mismatched resume fails closed; no GPU dispatch."""
        if self.resume_package is None:return None
        p=self.resume_package
        row=db.execute("select seal_sha256,path from sap_build where content_sha256=? and build_id=?",(self.content,p.name)).fetchone()
        sap.need(row is not None and Path(row[1]).resolve()==p.resolve(),"resume package not catalog anchored")
        sap.need(sap.verify(p,expected_seal=row[0])==p.name,"resume seal")
        plan=sap.read_json(p/"evidence/build-plan.json")
        sap.need(plan["producer_manifest_sha256"]==self.manifest and plan["source"]["content_sha256"]==self.content,"resume producer/source mismatch")
        q=sap.read_json(p/"quality.json")["alignment_recipe"]
        sap.need(q["source_sha256"]==self.content and q["separation_input_sha256"]==sap.file_sha(Path(inp)) and q["producer_config_sha256"]==sap.digest(sap.canonical(config)),"resume input/config mismatch")
        key=q["separation_identity"]
        from knowledge_consumption import integrity
        payload,inputs=integrity.read(db,self.content,"separation",key,unified.identity)
        sap.need(payload["stems"]==q["stems"] and inputs["model"]==config["models"]["demucs_whisper_receipt"],"resume separation evidence")
        paths={}
        for k in sorted(sap.TRACKS):
            f=sap.safe(p,"audio/"+k+".wav")
            sap.need(sap.file_sha(f)==q["stems"][k],"resume stem drift")
            paths[k]=f
        self.reused_separation_identity=key
        return paths
    def record(self,name,key):
        sap.need(name in projection.STAGES and sap.pin(key) and name not in self.ids,"native stage callback")
        sap.need(self.active_stage==name and self.stage_started_ns is not None,"native stage timing scope")
        self.stage_elapsed_ns[name]=time.monotonic_ns()-self.stage_started_ns
        self.ids[name]=key;self.active_stage=None;self.stage_started_ns=None
    def retain_stems(self,inp,stems,hashes,config):
        """Copy immediately after the exact native separation row is committed,
        before later ASR or temporary cleanup. No length-only alignment claim."""
        retention_started_ns=time.monotonic_ns()
        sap.need(self.stems is None and "separation" in self.ids and set(stems)==set(hashes)==sap.TRACKS,"retention callback")
        inp=Path(inp);inp_sha=sap.file_sha(inp)
        paths={k:Path(p) for k,p in stems.items()}
        sap.need(all(p.is_file() and not p.is_symlink() and sap.file_sha(p)==hashes[k] for k,p in paths.items()),"retention source hash")
        size=sum(p.stat().st_size for p in paths.values())
        sap.need(0<size<=self.max_stem_bytes and shutil.disk_usage(self.root).free>=size*2,"stem retention budget")
        stage=self.root/"retained";stage.mkdir(mode=0o700)
        copied={}
        for k,p in sorted(paths.items()):
            dest=stage/(k+".wav")
            with p.open("rb") as fi,dest.open("xb") as fo:
                shutil.copyfileobj(fi,fo);fo.flush();os.fsync(fo.fileno())
            sap.need(sap.file_sha(dest)==hashes[k],"retained waveform drift")
            copied[k]=dest
        self.alignment={"kind":"UNQUALIFIED_NATIVE_STEM_ALIGNMENT","source_sha256":self.content,"stems":dict(hashes),"separation_identity":self.ids["separation"],"separation_input_sha256":inp_sha,"producer_config_sha256":sap.digest(sap.canonical(config))}
        self.stems=copied
        # Geometry and actual waveform comparisons are diagnostic only.
        # Failure to diagnose must not delete already retained audio bytes.
        from alignment import diagnose
        try:self.alignment["diagnostic"]=diagnose(self.clock,self.source,inp,copied)
        except Exception as e:self.alignment["diagnostic"]={"qualification":"UNQUALIFIED","reason":"DIAGNOSTIC_FAILED","error_type":type(e).__name__}
        sap.put_json(stage/"receipt.json",self.alignment)
        fd=os.open(stage,os.O_RDONLY);os.fsync(fd);os.close(fd)
        self.retention_ns=time.monotonic_ns()-retention_started_ns
    def finish(self,db,x,*,failure=None,dest,semantic_runner=None):
        self.clock.check_source(self.source)
        if not self.ids:return None
        ci=getattr(x,"last_context_identity",None)
        if ci is not None and failure is None:
            native=projection.NativeStages.from_context(db,self.content,ci,x.knowledge,x.profile)
            sap.need(native.ids==self.ids,"native completion context callback drift")
        else:native=projection.NativeStages(db,self.content,self.ids,unified.identity)
        b=projection.Builder(self.root/"package",self.source,self.ref,self.contract,self.producer_head,self.manifest,native,self.profile,source_clock=self.clock)
        # Wall durations include native guards, worker startup and IO; do not
        # label these as GPU kernel/inference time. Package publication latency
        # is measured by the caller outside the immutable package.
        b.quality["runtime_measurements"]={"clock_capture_wall_ns":self.clock_ns,
            "stage_wall_ns":dict(self.stage_elapsed_ns),
            "failed_stage_wall_ns":time.monotonic_ns()-self.stage_started_ns if failure is not None and self.stage_started_ns is not None else None,
            "retention_and_alignment_diagnostic_wall_ns":self.retention_ns,
            "elapsed_before_projection_wall_ns":time.monotonic_ns()-self.started_ns,
            "scope":"NATIVE_WALL_CLOCK_NOT_GPU_KERNEL_TIME"}
        b.quality["producer_terminal"]={"status":"FAILED" if failure else "RETURNED","failure_type":type(failure).__name__ if failure else None,"committed_stages":sorted(self.ids),"failed_stage":self.active_stage if failure else None,"reused_separation_identity":self.reused_separation_identity}
        if self.stage_major_origin is not None:b.quality["stage_major_origin"]=self.stage_major_origin
        b.meta["language"]=x.profile["language"] if getattr(x,"profile",None) else None
        if self.stems is not None:
            qualified=None
            if self.alignment_scope is not None and failure is None:
                try:qualified=self.alignment_scope.qualify(native,self.clock,self.source,self.stems,self.alignment)
                except (ValueError,OSError,KeyError,TypeError,RuntimeError) as error:
                    b.quality["alignment_qualification_attempt"]={"status":"UNQUALIFIED","error_type":type(error).__name__,"reason":str(error)[:160]}
            if qualified is not None:b.retain(self.stems,qualified.recipe,qualification=qualified)
            else:b.retain(self.stems,self.alignment)
        b.project()
        b.vocal_material()
        if failure is not None:
            comp={"acoustic":"acoustic","harmony_structure":"harmony","production":"production","separation":"stems","arrangement":"arrangement","vocal_pitch":"melody","asr_omni":"lyrics","asr_whisper":"lyrics"}.get(self.active_stage)
            if comp is not None:
                c=b.desc["components"][comp]
                c.update(status="PARTIAL" if c["artifacts"] else "FAILED",reason="native stage "+self.active_stage+" failed: "+type(failure).__name__)
        final=b.finish(dest,semantic_runner=semantic_runner)
        registered=catalog.register(db,final)
        # Only remove this additional copy after full verified package+catalog
        # registration. On packaging/indexing failure the durable spool remains.
        if self.stems is not None:shutil.rmtree(self.root/"retained")
        return {"package":final,"catalog":registered,"producer_error":type(failure).__name__ if failure else None}

def run_track(db,source_id,source,work,x,config,assets,*,dest,semantic_runner=None):
    """Preserve native terminal error separately from valid partial outputs.
    Never insert legacy completion or pretend a failed track succeeded.
    """
    failure=None
    try:
        result=unified.track(db,source_id,source,work,x,config,lifecycle=assets)
        sap.need(result==assets.content,"producer source drift")
    except Exception as e:
        failure=e
    out=assets.finish(db,x,failure=failure,dest=dest,semantic_runner=semantic_runner)
    if out is None:
        if failure is not None:raise failure
        raise ValueError("native track produced no committed stages")
    return out
