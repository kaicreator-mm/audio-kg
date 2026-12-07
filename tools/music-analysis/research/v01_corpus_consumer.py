"""V01 explicit six-source membership and multi-root private consumer.

No scanning for latest build, no data copying, no assertion of missing song
knowledge. K02 remains the query implementation. Runtime permission is separate.
"""
from pathlib import Path
import sap
import k02_corpus_consume as k
import k02_library as lib
import s04_final_evidence as final
DIMENSIONS=("composition","harmony","rhythm","lyrics","lyric_melody","vocal","arrangement","structure","production","style","overall")
def report(cohort,entries,*,authorize):
    sap.need(isinstance(cohort,list) and len(cohort)==6 and all(sap.pin(s) for s in cohort) and len(set(cohort))==6,"V01 exact six sources")
    sap.need(callable(authorize) and isinstance(entries,list) and 1<=len(entries)<=6,"V01 consumer scope")
    by={}
    for e in entries:
        a=e["anchor"];s=a["source_sha256"]
        sap.need(s in cohort and s not in by and set(a)=={"source_sha256","build_id","seal_sha256"} and all(sap.pin(h) for h in a.values()),"V01 source membership")
        root=Path(e["root"])
        sap.need(root.is_dir() and not root.is_symlink() and authorize(a,root) is True,"V01 publication root authority")
        by[s]=(a,root)
    def auth(s,b,h):
        entry=by.get(s)
        return entry is not None and entry[0]==dict(source_sha256=s,build_id=b,seal_sha256=h) and authorize(entry[0],entry[1]) is True
    def resolve(a):
        sap.need(auth(a["source_sha256"],a["build_id"],a["seal_sha256"]),"V01 current root authority")
        return by[a["source_sha256"]][1]
    members=[x[0] for x in by.values()]
    view=k.query(resolve,members,authorize=auth);library=lib.library(resolve,members,authorize=auth)
    sap.need(library["query_sha256"]==view["query_sha256"],"V01 consistent consumer")
    professional={p["anchor"]["source_sha256"]:p for p in view["professional"]};rows=[]
    for ordinal,s in enumerate(cohort,1):
        if s not in by:
            rows.append(dict(ordinal=ordinal,source_sha256=s,status="NOT_DELIVERED",knowledge_records=None,professional=None,plans=None,playable_references=None));continue
        a,root=by[s];m=k.Member(resolve,a,authorize=auth)
        v=final.open_result(m.path,s,a["build_id"],a["seal_sha256"],authorize=auth)
        p=professional[s];sap.need(set(p["dimensions"])==set(DIMENSIONS),"V01 eleven dimensions")
        dimensions={d:p["dimensions"][d]["value"]["state"] for d in DIMENSIONS}
        refs=[ref for r,ref in m.records.values() if r["kind"]=="mix_reference"]
        nonmissing=sum(r["state"]!="MISSING" for r,ref in m.records.values())
        sap.need(nonmissing>0,"V01 nonempty knowledge")
        rows.append(dict(ordinal=ordinal,source_sha256=s,anchor=a,status=v["status"],knowledge_records=len(m.records),nonmissing_records=nonmissing,professional=dimensions,plans=len(p["plans"]),playable_references=len(refs),roles={role:x["status"] for role,x in v["roles"].items()}))
    out=dict(format="audio-kg-v01-consumption/1",cohort_count=6,delivered_count=len(by),missing_count=6-len(by),rows=rows,query_sha256=view["query_sha256"],library_sha256=library["library_sha256"],observed_denominator=len(by),independent_accuracy="NOT_ASSESSED",playback="REFERENCES_ONLY_NOT_NEW_RENDER",acceptedClaims=0)
    return dict(out,report_sha256=sap.digest(sap.canonical(out)))
def readback(cohort,entries,view,*,authorize):
    actual=report(cohort,entries,authorize=authorize);sap.need(actual==view,"V01 consumption drift");return actual
