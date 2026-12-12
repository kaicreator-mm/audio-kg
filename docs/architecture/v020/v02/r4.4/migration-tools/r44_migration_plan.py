"""Offline R4.4 migration planner. No network, subprocess or mutation APIs.
Input: exported R4.3 DAG, reviewed R4.4 DAG, and separately admitted snapshot.
Output: proposed operation list, never an execution or activation receipt.
"""
import argparse
import json
from pathlib import Path


def graph(doc):
    ts = doc['tasks']
    ids = [t['id'] for t in ts]
    if len(ids) != len(set(ids)):
        raise ValueError('duplicate task ID')
    nodes = {t['id']: t for t in ts}
    edges = {(p, t['id']) for t in ts for p in t['depends_on']}
    if len(edges) != sum(len(t['depends_on']) for t in ts):
        raise ValueError('duplicate dependency')
    if any(a not in nodes or b not in nodes or a == b for a, b in edges):
        raise ValueError('invalid dependency')
    remain = set(nodes)
    while remain:
        ready = {n for n in remain if not any(b == n and a in remain for a,b in edges)}
        if not ready:
            raise ValueError('dependency cycle')
        remain -= ready
    return nodes, edges


def plan(old, new, snapshot, *, strict=True):
    a, ae = graph(old)
    b, be = graph(new)
    if not a.keys() <= b.keys():
        raise ValueError('historical task removed')
    mapping = {k: t['native_issue'] for k,t in a.items()}
    if any(type(v) is not int or v <= 0 for v in mapping.values()) or len(set(mapping.values())) != len(mapping):
        raise ValueError('invalid historical native mapping')
    if any(b[k].get('native_issue') != v for k,v in mapping.items()):
        raise ValueError('historical mapping changed')
    added = sorted(b.keys() - a.keys())
    if any(b[k].get('native_issue') is not None for k in added):
        raise ValueError('unreconciled new native mapping')
    plus, minus = sorted(be-ae), sorted(ae-be)
    if strict and (len(a),len(b),len(ae),len(be),len(plus),len(minus),added) != (34,40,90,109,31,12,[f'P0{i}' for i in range(1,7)]):
        raise ValueError('unexpected reviewed R4.4 graph delta')
    rows = snapshot['issues']
    by = {r['number']: r for r in rows}
    if len(rows) != len(by) or set(by) != set(mapping.values()):
        raise ValueError('incomplete or duplicate native snapshot')
    rev = {v:k for k,v in mapping.items()}
    actual = set()
    for num,r in by.items():
        if r['state'] not in {'open','closed'} or len(r['blocked_by']) != len(set(r['blocked_by'])):
            raise ValueError('invalid issue snapshot')
        for p in r['blocked_by']:
            if p not in rev:
                raise ValueError('unmapped native dependency')
            actual.add((rev[p],rev[num]))
    if actual != ae:
        raise ValueError('native dependency drift')
    closed = sum(r['state']=='closed' for r in rows)
    if strict and closed != 20:
        raise ValueError('historical closure count drift')
    return {'status':'PLAN_ONLY_NOT_ACTIVATION', 'write_authority':False,
            'preconditions':['fresh exact reviewed head/tree and base','owner-exclusive all-role fence','complete claim frontier reconciliation','PR478 parked or separately accepted','journaled native writes and final readback'],
            'existing_mapping':mapping,'create_tasks':added,
            'add_edges':plus,'remove_edges':minus,
            'update_open_contracts':sorted(k for k,v in mapping.items() if by[v]['state']=='open'),
            'preserve_closed':sorted(k for k,v in mapping.items() if by[v]['state']=='closed'),
            'policy_selectors':['minimum_profiles','unit_gates','slice_freeze','mandatory_frontier_objectives'],
            'counts':{'old_nodes':len(a),'new_nodes':len(b),'old_edges':len(ae),'new_edges':len(be),'closed':closed},
            'next_stage':'external controller must independently verify all preconditions; never execute from this plan alone'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('old_dag',type=Path);p.add_argument('new_dag',type=Path);p.add_argument('snapshot',type=Path)
    args=p.parse_args()
    try:
        result=plan(*(json.loads(x.read_text(encoding='utf-8')) for x in (args.old_dag,args.new_dag,args.snapshot)))
    except (KeyError,TypeError,ValueError,OSError) as e:
        p.exit(2,f'HOLD: {e}\n')
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__': main()
