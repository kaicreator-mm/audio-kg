"""Compare two independent blind drafts without selecting truth.
No model output, automatic adjudication or acceptance.
"""
import argparse,collections,hashlib,json,pathlib,os
from blind_authoring import load_manifest,validate,sha
from paired_contracts import check,digest
from reference_metrics import normalize
P=pathlib.Path
def compare(a,b,units,manifest,role):
    validate(a,units,manifest,role);validate(b,units,manifest,role)
    check(a['author']['identifier'] and b['author']['identifier'] and a['author']['identifier']!=b['author']['identifier'],'distinct declared authors')
    aa={x['unit']:x for x in a['units']};bb={x['unit']:x for x in b['units']}
    queue=[];counts=collections.Counter()
    for u in sorted(units):
        x,y=aa[u],bb[u];reason=[]
        if not x['listened'] or not y['listened']:reason.append('LISTENING_INCOMPLETE')
        if x['uncertain'] or y['uncertain']:reason.append('UNCERTAIN')
        if role=='lyrics':
            if x['state']=='UNANNOTATED' or y['state']=='UNANNOTATED':reason.append('UNANNOTATED')
            if x['state']!=y['state']:reason.append('STATE_DISAGREEMENT')
            if x['state']==y['state']=='TEXT' and normalize(x['text'])!=normalize(y['text']):reason.append('TEXT_DISAGREEMENT')
            if x['state'] in ('UNINTELLIGIBLE','MIXED_LANGUAGE') or y['state'] in ('UNINTELLIGIBLE','MIXED_LANGUAGE'):reason.append('APPLICABILITY_REVIEW')
        else:
            # A common partition compares state/label by time, not interval row count.
            i=j=0;agree=disagree=0
            while i<len(x['intervals']) and j<len(y['intervals']):
                l,r=x['intervals'][i],y['intervals'][j]
                ms=min(l['end_ms'],r['end_ms'])-max(l['start_ms'],r['start_ms'])
                check(ms>0,'partition')
                if (l['state'],l['label'])==(r['state'],r['label']):agree+=ms
                else:disagree+=ms
                if l['end_ms']<=r['end_ms']:i+=1
                if r['end_ms']<=l['end_ms']:j+=1
            check(agree+disagree==20000,'complete time accounting')
            if disagree:reason.append('INTERVAL_DISAGREEMENT')
            if any(i['state'] in ('UNANNOTATED','AMBIGUOUS','NOT_APPLICABLE') for i in x['intervals']+y['intervals']):reason.append('APPLICABILITY_REVIEW')
        if reason:counts.update(reason)
        else:counts['AGREEMENT_REQUIRES_ADJUDICATION']+=1
        queue.append({'unit':u,'clip_sha256':units[u],'reasons':reason or ['AGREEMENT_REQUIRES_ADJUDICATION'],'status':'NOT_ADMITTED'})
    return {'status':'DECLARED_AUTHOR_COMPARISON_ONLY','role':role,'units':len(units),'counts':dict(counts),'tasks':queue,'reference_verified':False,'acceptedClaims':0}
def main():
    os.umask(0o077);p=argparse.ArgumentParser()
    p.add_argument('--manifest',type=P,required=True);p.add_argument('--manifest-sha',required=True);p.add_argument('--first',type=P,required=True);p.add_argument('--first-sha',required=True);p.add_argument('--second',type=P,required=True);p.add_argument('--second-sha',required=True);p.add_argument('--role',choices=['lyrics','music'],required=True);p.add_argument('--out',type=P,required=True);a=p.parse_args()
    units=load_manifest(a.manifest,a.manifest_sha)
    check(digest(a.first_sha) and digest(a.second_sha) and sha(a.first)==a.first_sha and sha(a.second)==a.second_sha and a.first_sha!=a.second_sha,'draft pins')
    x=compare(json.loads(a.first.read_text()),json.loads(a.second.read_text()),units,a.manifest_sha,a.role)
    check(a.out.parent.stat().st_mode&0o077==0,'private output')
    x['manifest_sha256']=a.manifest_sha;x['draft_sha256']=[a.first_sha,a.second_sha]
    with a.out.open('x') as f:json.dump(x,f,sort_keys=True)
    print(json.dumps({'status':x['status'],'units':x['units'],'counts':x['counts'],'sha256':sha(a.out),'acceptedClaims':0},sort_keys=True))
if __name__=='__main__':main()
