"""Read-only application view of the six actual historical advisory reviews.

No new DB, no model invocation, no reference or claim approval.
Use original packet and both version-specific result receipts.
"""
import argparse,collections,json,os,pathlib
from consume_ab_compat import select,PACKET,PREVIOUS,B_HEAD
from prepare_ab_replay import canonical,write
from resolve_scope import read_pinned,require
from build_human_package import sha
P=pathlib.Path
RESULT='66b2d735319d44775d4193f9689116768678b875f0f578e4467d51fa56298d4c'
CONTRACT='b8f578c6e57f52f66813bf7e9d50a18f5d0c67cde89b38b7794bacde59746b92'
ORIGINAL_B_HEAD='a2747e4d2514c249766599df206a434dd21530ee'
POLICIES={'lyrics':{'asr'},'music':{'harmony_structure'}}
def load_view(packet,previous,result):
    inherited,failed=select(packet,previous)
    require(result['format']=='ab-compat-replay-result/1' and result['contract_sha256']==CONTRACT and result['packet_sha256']==PACKET and result['previous_result_sha256']==PREVIOUS and result['b_head']==B_HEAD and result['acceptedClaims']==0 and result['producer_reexecution'] is False and result['original_stage_identity_preserved'] is True,'result binding')
    require(result['inherited_rows']==inherited and len(result['replayed_rows'])==3 and {r['content_sha'] for r in result['replayed_rows']}==set(failed),'result subset')
    by={}
    for h,rows in ((ORIGINAL_B_HEAD,inherited),(B_HEAD,result['replayed_rows'])):
        for r in rows:
            c=packet['contexts'][r['content_sha']]
            require(r['status']=='B_ADVISORY_REVIEW_COMPLETED' and r['semantic_equal'] is True and r['acceptedClaims']==0 and r['review']==c['original_review'] and r['original_context_identity']==c['binding']['context_identity'],'actual advisory result')
            by[r['content_sha']]=dict(context=c,review=r['review'],consumer_head=h,links=[])
    for l in packet['clip_links']:
        require(l['content_sha'] in by and l['authority']=='NOT_ADMITTED' and l['acceptedClaims']==0 and l['relationship']=='RELATED_WHOLE_SONG_CONTEXT_NOT_SAME_STAGE_OUTPUT','related context only')
        by[l['content_sha']]['links'].append(l)
    require(len(by)==6 and all(len(v['links'])==28 and len({l['unit'] for l in v['links']})==4 for v in by.values()),'view scope')
    return by
def query(view,content,role):
    require(content in view and role in POLICIES,'unknown content or role')
    x=view[content];c=x['context'];r=x['review']
    rules=[v for v in r['review_rules'] if v['policy'] in POLICIES[role]]
    require(bool(rules) and all(v['reference_verified'] is False for v in rules),'advisory rules only')
    links=[l for l in x['links'] if l['role']==role]
    require(len(links)==(12 if role=='lyrics' else 16),'role coverage')
    return dict(format='audio-kg-historical-candidate-view/1',content_sha=content,role=role,original_plan=c['plan'],original_context_identity=c['binding']['context_identity'],consumer_head=x['consumer_head'],overlay_sha256=c['binding']['overlay_sha256'],review_rules=rules,clip_candidates=links,relationship='RELATED_CONTEXT_NOT_STAGE_EQUIVALENCE',authority='NOT_ADMITTED',reference_verified=False,acceptedClaims=0)
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser()
    for n in ('packet','previous','result','out'):a.add_argument('--'+n,type=P,required=True)
    a.add_argument('--content');a.add_argument('--role',choices=tuple(POLICIES));p=a.parse_args()
    require((p.content is None)==(p.role is None),'content and role pair')
    view=load_view(read_pinned(p.packet,PACKET),read_pinned(p.previous,PREVIOUS),read_pinned(p.result,RESULT))
    require(p.out.parent.stat().st_mode&0o077==0 and not p.out.exists(),'private fresh output')
    rows=[query(view,p.content,p.role)] if p.content else [query(view,h,r) for h in sorted(view) for r in POLICIES]
    out=dict(format='audio-kg-historical-candidate-views/1',source_result_sha256=RESULT,views=rows,acceptedClaims=0)
    write(p.out,out)
    print(canonical(dict(status='READ_ONLY_APPLICATION_VIEWS',songs=len({r['content_sha'] for r in rows}),views=len(rows),candidate_rows=sum(len(r['clip_candidates']) for r in rows),rule_occurrences=sum(len(r['review_rules']) for r in rows),sha256=sha(p.out),acceptedClaims=0)))
if __name__=='__main__':main()
