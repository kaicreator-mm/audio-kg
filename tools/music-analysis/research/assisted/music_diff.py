"""Common-time-grid triage of correlated chord candidates, not accuracy."""
import argparse,collections,hashlib,json,os,pathlib
from assisted_reference import valid_value,require
P=pathlib.Path
def compare(candidates):
    require(len(candidates)>=2,'at least two methods')
    seq=[valid_value('music',c['value'])['intervals'] for c in candidates]
    bounds=sorted({x for s in seq for i in s for x in (i['start_ms'],i['end_ms'])})
    out=[];tot=collections.Counter()
    indices=[0]*len(seq)
    for a,b in zip(bounds,bounds[1:]):
        vals=[]
        for j,s in enumerate(seq):
            while s[indices[j]]['end_ms']<=a:indices[j]+=1
            row=s[indices[j]];vals.append(row['label'] if row['state']=='TRIAD' else None)
        status='ALL_ABSTAIN' if all(x is None for x in vals) else 'SAME_TRIAD' if len(set(vals))==1 else 'DISAGREE'
        tot[status]+=b-a
        if out and out[-1]['status']==status and out[-1]['labels']==vals:out[-1]['end_ms']=b
        else:out.append(dict(start_ms=a,end_ms=b,status=status,labels=vals))
    require(sum(tot.values())==20000,'time accounting')
    return dict(methods=[c['provider'] for c in candidates],ms=dict(tot),spans=out)
def enrich(bundle):
    require(bundle['format']=='assisted-bundle/1' and bundle['role']=='music' and len(bundle['units'])==32 and bundle['acceptedClaims']==0,'bundle scope')
    total=collections.Counter()
    for u in bundle['units']:
        u['triage']=compare(u['candidates']);total.update(u['triage']['ms'])
    require(sum(total.values())==640000,'cohort time')
    return bundle,dict(total)
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser();p.add_argument('--bundle',type=P,required=True);p.add_argument('--pin',required=True);p.add_argument('--out',type=P,required=True);a=p.parse_args()
    raw=a.bundle.read_bytes();require(hashlib.sha256(raw).hexdigest()==a.pin,'source bundle pin')
    require(a.out.parent.stat().st_mode&0o077==0,'private output')
    b,t=enrich(json.loads(raw))
    with a.out.open('x',encoding='utf8') as f:json.dump(b,f,ensure_ascii=False,sort_keys=True,separators=(',',':'))
    print(json.dumps({'status':'TRIAGE_ONLY_NOT_ACCURACY','ms':t,'bundle_sha256':hashlib.sha256(a.out.read_bytes()).hexdigest(),'acceptedClaims':0}))
if __name__=='__main__':main()
