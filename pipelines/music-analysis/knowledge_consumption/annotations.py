"""Reviewable classifications; multiple facets, never infer an actual observation."""
import re
GROUPS={
 "THEORY": "K01-CL-02-04-01 K01-CL-02-04-02 K01-CL-05-11-01 K07-CL-AC05 K07-CL-AC32 K05-CL-VS08 K05-CL-VS11 K05-CL-VS19 K05-CL-VS20 K05-CL-VS21",
 "METHOD": "K01-CL-02-06-01 K01-CL-05-05-01 K02-CL-CO-04 K02-CL-CO-35 K03-CL-AR23 K08-CL-DA22 K08-CL-DA23 K09-CL-MP01 K09-CL-MP08 K09-CL-MP16 K09-CL-MP25 K09-CL-MP40 K10-CL-EV03 K10-CL-EV07 K10-CL-EV10 K10-CL-EV11 K10-CL-EV12 K10-CL-EV17 K11-CL-AM21 K13-CL-LA11 K13-CL-LA13 K15-CL-GV01 K15-CL-GV07 K15-CL-GV20 K15-CL-GV21 K16-CL-MU03 K16-CL-MU16",
 "DECISION": "K01-CL-05-05-01 K02-CL-CO-04 K02-CL-CO-35 K05-CL-VS20 K05-CL-VS21 K08-CL-DA22 K08-CL-DA23 K09-CL-MP40 K10-CL-EV11 K11-CL-AM21 K15-CL-GV14 K15-CL-GV17 K15-CL-GV20 K15-CL-GV21 K16-CL-MU03 K16-CL-MU16",
 "REPORTED_RESEARCH": "K02-CL-CO-36 K13-CL-LA02 K13-CL-LA03 K13-CL-LA13 K16-CL-MU22 K17-CL-MC22",
 "ILLUSTRATIVE_SCENARIO": "K10-CL-EV03 K10-CL-EV07 K10-CL-EV10 K10-CL-EV11 K10-CL-EV12 K10-CL-EV17 K13-CL-LA03 K13-CL-LA11 K13-CL-LA13 K15-CL-GV01 K15-CL-GV07 K15-CL-GV14 K15-CL-GV17 K15-CL-GV20 K15-CL-GV21 K16-CL-MU03 K16-CL-MU16",
}
GROUPS={k:{i+"@1" for i in s.split()} for k,s in GROUPS.items()}
def annotate(i,c,claims,policies):
    if i not in set().union(*GROUPS.values()):raise ValueError("unmapped claim")
    tasks=[]
    def contains(root,target,active):
        if root in active:raise ValueError("dependency cycle")
        return root==target or any(contains(j,target,active|{root}) for j in claims[root]["requires"])
    for task,roots in policies.items():
        if any(contains(r,i,set()) for r in roots):tasks.append(task)
    facets=sorted(k for k,v in GROUPS.items() if i in v)
    duplicates={}
    for name,text in (("statement",c["claim"]["statement"]),("condition",c["context"]["condition"]),("limits",c["claim"]["limits"])):
        parts=[x.strip() for x in re.split(r"[；;]",text) if len(x.strip())>=12]
        repeated=sorted({v for v in parts if parts.count(v)>1})
        if repeated:duplicates[name]=repeated
    return {"facets":facets,"tasks":sorted(tasks),"source_kind":c["claim"]["kind"],
            "status":"PROPOSED_REVIEW_REQUIRED","empirical_admission":"NONE",
            "granularity":"MIXED_REVIEW" if len(facets)>1 else "UNASSESSED_ATOMICITY",
            "source_text_unchanged":True,"exact_repeated_clauses":duplicates,"evidence_kind":"LOCATOR_NOT_OBSERVATION"}
