"""Bind the canonical independent admission of #214 as a private review receipt.

Fetches the actual GitHub comment (never a pasted copy), verifies the decision,
plan and script pins it contains, and writes the receipt that
residency_probe.authority() requires plus the provenance an auditor needs.

Usage: bind_review_receipt.py --comment 7283518536 --issue 214 --plan-sha H --script-sha H \
          --validity-comment 7284631119 --out review.private.json [--repo kaicreator-mm/audio-kg]
"""
import argparse,hashlib,json,os,pathlib,subprocess
P=pathlib.Path
def api(path):
    raw=subprocess.run(['gh','api',path],check=True,stdout=subprocess.PIPE,timeout=60).stdout
    return json.loads(raw)
def main():
    os.umask(0o077);a=argparse.ArgumentParser()
    a.add_argument('--comment',type=int,required=True);a.add_argument('--issue',type=int,required=True)
    a.add_argument('--plan-sha',required=True);a.add_argument('--script-sha',required=True)
    a.add_argument('--validity-comment',type=int,required=True);a.add_argument('--out',type=P,required=True)
    a.add_argument('--repo',default='kaicreator-mm/audio-kg');a.add_argument('--bound-by',required=True);x=a.parse_args()
    c=api(f'repos/{x.repo}/issues/comments/{x.comment}');v=api(f'repos/{x.repo}/issues/comments/{x.validity_comment}')
    body=c['body'];vb=v['body']
    need=f'C_DECISION=ADMIT_SYNTHETIC_WHISPER_RESIDENCY_ONLY'
    for token in (need,f'PLAN_SHA256={x.plan_sha}',f'SCRIPT_SHA256={x.script_sha}'):
        if token not in body:raise SystemExit('admission token missing from actual comment: '+token)
    if 'remains valid' not in vb or 'C_DECISION=ADMIT_SYNTHETIC_WHISPER_RESIDENCY_ONLY' not in vb:raise SystemExit('validity confirmation comment lacks expected statement')
    if not c['body'] or c['issue_url'].rsplit('/',1)[-1]!=str(x.issue):raise SystemExit('comment/issue mismatch')
    receipt={'format':'canonical-review-receipt/1','decision':'ADMIT_SYNTHETIC_WHISPER_RESIDENCY_ONLY','plan_sha256':x.plan_sha,'script_sha256':x.script_sha,
             'issue':x.issue,'issue_comment_id':c['id'],'comment_url':c['html_url'],'comment_author':c['user']['login'],'comment_created_at':c['created_at'],
             'comment_body_sha256':hashlib.sha256(body.encode()).hexdigest(),
             'validity_confirmed_comment_id':v['id'],'validity_confirmed_at':v['created_at'],'validity_body_sha256':hashlib.sha256(vb.encode()).hexdigest(),
             'scope':'one bounded synthetic-only parent run: 2 synthetic 4s inputs, 2 alternating rounds, <=6 children / 8 inference calls / 300s per child, single GPU owner, common lock; no real corpus, labels, training, resident production service or claims',
             'bound_by':x.bound_by,'bound_utc':__import__('datetime').datetime.now(__import__('datetime').timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')}
    if x.out.exists():raise SystemExit('refusing to overwrite existing receipt')
    x.out.parent.mkdir(parents=True,exist_ok=True)
    with x.out.open('x',encoding='utf-8') as f:json.dump(receipt,f,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    print(json.dumps({'receipt_sha256':hashlib.sha256(x.out.read_bytes()).hexdigest(),'comment_id':c['id'],'comment_body_sha256':receipt['comment_body_sha256'],'author':receipt['comment_author']}))
if __name__=='__main__':main()
