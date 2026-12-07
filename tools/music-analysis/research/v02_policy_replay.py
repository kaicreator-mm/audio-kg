"""Read-only B3 policy replay on pinned candidate rows, not new audio execution."""
import argparse,json,math,pathlib,unittest
from fractions import Fraction
from v02_candidate_fusion import fuse,need
from v02_cost_policy import RAW,ALL,plan,compare


def evaluate(items):
    need(items and len({tuple(r['key']) for r in items})==len(items),'unique replay intervals')
    def group(xs):
        if not xs:return None
        total=sum(Fraction(r['hi']-r['lo'],r['rate']) for r in xs)
        def sec(r,n):return float(Fraction(n,r['rate']))
        ranked=[];raw=[]
        for r in xs:
            need(type(r['rate']) is int and r['rate']>0 and r['hi']-r['lo']==20*r['rate'],'20s native clock')
            need(type(r['supplement_seconds']) in (int,float) and math.isfinite(r['supplement_seconds']) and r['supplement_seconds']>=0,'component timing')
            z=fuse({k:r['routes'][k] for k in RAW},r['lo'],r['hi'])
            ranked.append(dict(key=r['key'],total_frames=z['total_frames'],abstain_frames=z['state_frames'].get('ABSTAIN',0)))
            raw.append(compare(r['routes'],r['lo'],r['hi'],selected=True))
        baseline=sum(sec(r,z['raw_candidate_frames']) for r,z in zip(xs,raw))
        full=sum(sec(r,z['full_candidate_frames']) for r,z in zip(xs,raw))
        all_cost=sum(r['supplement_seconds'] for r in xs)
        variants=[]
        for label,budget in [('NONE',0),('HALF_INTERVAL_BUDGET',len(xs)//2),('ALL_GAPS',len(xs))]:
            p=plan(ranked,budget);chosen=set(p['selected']);selected=[(r,z) for r,z in zip(xs,raw) if tuple(r['key']) in chosen]
            gain=sum(sec(r,z['added_candidate_frames']) for r,z in selected)
            contradiction=sum(sec(r,z['supplemental_contradiction_frames']) for r,z in selected)
            cost=sum(r['supplement_seconds'] for r,z in selected)
            variants.append(dict(policy=label,budget=budget,selected=p['selected'],eligible=p['eligible'],calls=p['calls'],candidate_seconds=baseline+gain,coverage=(baseline+gain)/float(total),added_candidate_seconds=gain,observed_supplemental_contradiction_seconds=contradiction,counterfactual_component_seconds=cost,counterfactual_avoided_component_seconds=all_cost-cost))
        max_gain=variants[-1]['added_candidate_seconds']
        for v in variants:v['missed_gap_fill_seconds']=max_gain-v['added_candidate_seconds']
        return dict(intervals=len(xs),seconds=float(total),raw_candidate_seconds=baseline,full_candidate_seconds=full,raw_coverage=baseline/float(total),full_coverage=full/float(total),all_supplement_component_seconds=all_cost,variants=variants,accuracy='NOT_ASSESSED')
    return dict(format='audio-kg-r82-r3-policy-replay/1',first=group([r for r in items if r['key'][1]==0]),representative=group([r for r in items if r['key'][1]!=0]),acceptedClaims=0,scope='RETAINED_CANDIDATE_ROW_COUNTERFACTUAL_NOT_RUNTIME_SAVINGS')


def load_wave(path,head,start,bpin,cpin):
    from v02_batch3_feedback import load_wave as verify_wave,read
    verified=verify_wave(path,head,start,bpin,cpin)
    cand=read(path/'candidate-tools/result.private.json',cpin)
    need(len(verified)==len(cand['rows']),'verified replay count')
    out=[]
    for v,item in zip(verified,cand['rows']):
        r=item['result'];need((r['ordinal'],r['section'])==(v['ordinal'],v['section']),'verified interval identity')
        out.append(dict(key=[r['ordinal'],r['section']],lo=r['interval'][0],hi=r['interval'][1],rate=v['rate'],routes={k:r['candidate_rows'][k] for k in ALL},supplement_seconds=sum(r['seconds'][k] for k in ('hpss','hpss_cqt','hpss_stft'))))
    return out


class Tests(unittest.TestCase):
    def test_budget(self):
        def make(n,k,gap):
            r=lambda a,b,v:dict(start_frame=a,end_frame=b,label=v)
            a=[0,'maj'];raw=[r(0,20,None)] if gap else [r(0,20,a)]
            return dict(key=[n,k],lo=0,hi=20,rate=1,routes=dict(raw_cqt=raw,raw_stft=raw,hpss_cqt=[r(0,20,a)],hpss_stft=[r(0,20,a)]),supplement_seconds=2.)
        rows=[make(41,0,True),make(42,0,False),make(43,0,True),make(41,1,True)]
        x=evaluate(rows);v=x['first']['variants'];self.assertEqual([q['calls'] for q in v],[0,1,2]);self.assertEqual([q['candidate_seconds'] for q in v],[20,40,60]);self.assertEqual(v[1]['missed_gap_fill_seconds'],20);self.assertEqual(v[2]['counterfactual_avoided_component_seconds'],2);self.assertEqual(x['representative']['intervals'],1)
        with self.assertRaises(ValueError):evaluate(rows+[rows[0]])
    def test_empty(self):
        with self.assertRaises(ValueError):evaluate([])

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--test',action='store_true');p.add_argument('--wave',nargs=5,action='append');a=p.parse_args()
    if a.test:unittest.main(argv=['test'],verbosity=2)
    else:
        need(a.wave,'pinned candidate wave required');rows=[]
        for path,head,start,bpin,cpin in a.wave:rows+=load_wave(pathlib.Path(path),head,int(start),bpin,cpin)
        print(json.dumps(evaluate(rows),sort_keys=True,allow_nan=False))
