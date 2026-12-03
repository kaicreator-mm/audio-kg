"""Native track lifecycle seam, using existing unified.track, not another
producer. Opt-in local resolved-input API, not a new GPU admission/CLI path.
Caller owns source authorization, producer deployment, locks, and guards.
"""
import contextlib,os,shutil,tempfile
from pathlib import Path
import unified
import sap,projection,catalog
from source_clock import NativeClock

class TrackAssets:
    def __init__(self,source,expected_sha,source_ref,contract,producer_head,producer_manifest,root,*,duration="standard-120",profile="generation-assets",max_stem_bytes=512*1024**2):
        self.source=Path(source);self.root=Path(root)
        sap.need(sap.pin(expected_sha) and len(producer_head)==40 and sap.pin(producer_manifest),"producer/source pins")
        sap.need(sap.file_sha(Path(unified.__file__).parent/"SHA256SUMS")==producer_manifest,"producer manifest drift")
        self.content=expected_sha;self.ref=source_ref;self.contract=Path(contract)
        self.producer_head=producer_head;self.manifest=producer_manifest
        self.clock=NativeClock(self.source,self.content,duration=duration)
        self.profile=profile;self.max_stem_bytes=max_stem_bytes;self.ids={}
        self.root.mkdir(mode=0o700,parents=True,exist_ok=False)
        self.stems=None;self.alignment=None
    def record(self,name,key):
        sap.need(name in projection.STAGES and sap.pin(key) and name not in self.ids,"native stage callback")
        self.ids[name]=key
    def retain_stems(self,inp,stems,hashes):
        """Copy immediately after the exact native separation row is committed,
        before later ASR or temporary cleanup. No length-only alignment claim."""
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
        self.alignment={"kind":"UNQUALIFIED_NATIVE_STEM_ALIGNMENT","source_sha256":self.content,"stems":dict(hashes),"separation_identity":self.ids["separation"],"separation_input_sha256":inp_sha}
        self.stems=copied
        sap.put_json(stage/"receipt.json",self.alignment)
        fd=os.open(stage,os.O_RDONLY);os.fsync(fd);os.close(fd)
    def finish(self,db,x,*,failure=None,dest):
        self.clock.check_source(self.source)
        if not self.ids:return None
        ci=getattr(x,"last_context_identity",None)
        if ci is not None and failure is None:
            native=projection.NativeStages.from_context(db,self.content,ci,x.knowledge,x.profile)
            sap.need(native.ids==self.ids,"native completion context callback drift")
        else:native=projection.NativeStages(db,self.content,self.ids,unified.identity)
        b=projection.Builder(self.root/"package",self.source,self.ref,self.contract,self.producer_head,self.manifest,native,self.profile,source_clock=self.clock)
        b.quality["producer_terminal"]={"status":"FAILED" if failure else "RETURNED","failure_type":type(failure).__name__ if failure else None,"committed_stages":sorted(self.ids)}
        b.meta["language"]=x.profile["language"] if getattr(x,"profile",None) else None
        b.project()
        if self.stems is not None:b.retain(self.stems,self.alignment)
        b.vocal_material()
        final=b.finish(dest)
        registered=catalog.register(db,final)
        # Only remove this additional copy after full verified package+catalog
        # registration. On packaging/indexing failure the durable spool remains.
        if self.stems is not None:shutil.rmtree(self.root/"retained")
        return {"package":final,"catalog":registered,"producer_error":type(failure).__name__ if failure else None}

def run_track(db,source_id,source,work,x,config,assets,*,dest):
    """Preserve native terminal error separately from valid partial outputs.
    Never insert legacy completion or pretend a failed track succeeded.
    """
    failure=None
    try:
        result=unified.track(db,source_id,source,work,x,config,lifecycle=assets)
        sap.need(result==assets.content,"producer source drift")
    except Exception as e:
        failure=e
    out=assets.finish(db,x,failure=failure,dest=dest)
    if out is None:
        if failure is not None:raise failure
        raise ValueError("native track produced no committed stages")
    return out
