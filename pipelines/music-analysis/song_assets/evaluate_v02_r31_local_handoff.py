"""Actual retained two-song local handoff, no upload and no parent mutation."""
import argparse,copy,pathlib,resource,shutil,time
from v02_r31_local_handoff import *
BATCH="3975c5176613cea594f2eaf2bb1d3fa94acce665ff89a48264ce788334e94a8e"
OVERLAY="5c9a6cfa8c0200a98a803d04575bd2aeef8109a31123840d344c23b553bf02f7"
PARENTS={5:"5c0f19c8aed87c01de500fa0fb5fe46c2fc70704c17a346a2ec15d2e626f227b",8:"26b49eaa369bed8831dc052b94f2aa5a32d7d52db577f0e1955a91f42b707acd"}
def exact(p,h,limit):
    b=p.read_bytes();need(sha(b)==h,"input pin");return parse(b,limit)
def run(work,out):
    d=work/"v02-r3-cpu-models-376-7546381358"
    old=work/"v02-r2-e08-canary-336-7540309980"
    batch=exact(d/"vocal-sidecar-9f7e1589.json",BATCH,1048576)
    hist=exact(d/"vocal-overlay-17300d09.json",OVERLAY,1048576)
    out.mkdir(mode=0o700,exist_ok=False)
    try:
        rows=[];retained=[];negative=0
        for q in hist["items"]:
            i=q["ordinal"];name=f"{i:02}";p=work/q["parent_locator"]
            parent=(p/"candidate-private.json").read_bytes();need(sha(parent)==PARENTS[i],"parent pin")
            base={k:(p/"candidate"/k).read_bytes() for k in PARENT_FILES}
            prior=(old/name/"private/GEMINI_RESULT.json").read_bytes()
            sides=[x for x in batch["requests"] if x["anchor"]["source_sha256"]==q["overlay"]["anchor"]["source_sha256"]]
            t=time.process_time();m,ext=compose(parent,base,sides,q,prior,parent_sha256=PARENTS[i],batch_sha256=BATCH)
            # Local handoff keeps immutable parent bytes in place, only writes extension.
            dest=out/name;dest.mkdir(mode=0o700)
            for k,v in ext.items():
                with (dest/k).open("xb") as f:f.write(v)
            b=canonical(m)
            with (dest/"handoff.json").open("xb") as f:f.write(b)
            h=sha(b);z=readback((dest/"handoff.json").read_bytes(),(p/"candidate-private.json").read_bytes(),{k:(p/"candidate"/k).read_bytes() for k in PARENT_FILES},{k:(dest/k).read_bytes() for k in ext},expected_manifest_sha256=h)
            need(z["cards"]==sum(x["cards"] for x in q["overlay"]["anchor"]["clips"]),"coverage drift")
            for typ in ("parent","extension","missing"):
                x=base.copy();y=ext.copy()
                if typ=="parent":x["12_PROMPT.txt"]+=b"x"
                elif typ=="extension":y[EXT]+=b"x"
                else:del y[PROMPT]
                try:readback(b,parent,x,y,expected_manifest_sha256=h)
                except ValueError:negative+=1
                else:raise AssertionError("negative accepted")
            retained.append((b,parent,base,ext,h))
            rows.append({"ordinal":i,"parent_locator":q["parent_locator"],"manifest_sha256":h,"output_files":pins(ext),**z,"cpu_seconds":time.process_time()-t})
        need(len(rows)==2 and sum(x["cards"] for x in rows)==457,"pilot inventory")
        b,parent,base,ext,h=retained[0];foreign=retained[1]
        try:readback(b,foreign[1],foreign[2],ext,expected_manifest_sha256=h)
        except ValueError:negative+=1
        else:raise AssertionError("cross source accepted")
        summary={"format":"audio-kg-r31-local-handoff-pilot/1","scope":"LOCAL_ENGINEERING_WITNESS_ONLY","items":rows,"songs":2,"clips":4,"cards":457,"base_files_verified":18,"negative_rejections":negative,"peak_rss_kib":resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,"payload_bytes":sum(f.stat().st_size for f in out.rglob("*") if f.is_file()),"provider_effect":"NOT_RUN","musical_correctness":"NOT_ASSESSED","new_audio_cache_bytes":0}
        raw=canonical(summary)
        with (out/"result.json").open("xb") as f:f.write(raw)
        print("RESULT",sha(raw),len(raw),canonical(summary).decode(),flush=True)
    except BaseException:
        # Only the exclusive task-owned output directory; original sources untouched.
        shutil.rmtree(out);raise
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("work",type=pathlib.Path);p.add_argument("out",type=pathlib.Path);a=p.parse_args();run(a.work,a.out)
