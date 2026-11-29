"""Bounded v0.1.0 closure readback. No LLM calls, no private data or release effects."""
import json,hashlib,pathlib,subprocess,datetime,concurrent.futures
BASE='c5dd0ab756192b1f5389d79df022734757ac3f02'
TREE='acec7983aba9ed7d2f32a7113315b1c3a12d3d91'
T07='9fa824fd854e840ae94689393de64dc0218f6a00'
E03='86b7c6cf73b5591d2b8a7b3c543468fe44010acb'
KG='7d4068980b750af2beaa97665219e2d950b3cc9e'
MAIN='b6d6263f43792e4b348558cfa317bf9833643264'
REPO='kaicreator-mm/audio-kg'
def git(*a):return subprocess.check_output(['git',*a],text=True).strip()
def api(p):return json.loads(subprocess.check_output(['gh','api','repos/'+REPO+'/'+p]))
def read(p):return json.loads(pathlib.Path(p).read_bytes())
def sha(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def blob(c,p):return git('rev-parse',c+':'+p)
def diff(a,b):return git('diff','--name-only',a,b).splitlines()
assert git('rev-parse',BASE+'^{tree}')==TREE
assert git('rev-parse',T07+'^{tree}')==git('rev-parse',E03+'^{tree}')=='3a57d552e712a457b9fcfc3128d363c39a3579be'
assert diff(T07,BASE)==['README.md','docs/README.md']
assert git('rev-parse',BASE+'^1')==T07
assert git('rev-parse',BASE+'^2')=='2e17c10a7d4c98b755837170c0c6b0bc7d8153d2'
assert git('rev-parse',T07+'^1')==KG and git('rev-parse',T07+'^2')==E03
assert blob(BASE,'docs/implementation/v0.1.0/TASK_PACKS.json')=='1960c56436a37004031d84f9b8dd4646330f5fcd'
assert blob(BASE,'docs/product/calibration/l1-freeze-record.md')=='b037d2d871be7c67cbcde404e2b12ed866026007'
assert blob(BASE,'docs/architecture/l2-freeze-record.md')=='34fbb87eb4d4bdb5f63841fd7830fbf4eda9f9ca'
for p in diff(KG,BASE):
 assert p in ('README.md','docs/README.md') or p.startswith(('docs/validation/integration/','docs/research/llm-evaluation/','tests/integration/','queries/integration/')),p
for p in diff(BASE,'HEAD'):
 assert p.startswith(('docs/release/','docs/validation/closure/')),p
cov=read('queries/integration/coverage.json');score=read('docs/validation/integration/independent-score-summary.json');run=read('docs/validation/integration/actual-run-receipt.json');reg=read('docs/validation/integration/t07-cumulative-regression.json');chain=read('docs/validation/integration/review-chain-readback.json')
assert cov['counts']=={'records':8750,'claims':1024,'edges':3196,'bindings':6088,'inventory':1084,'owners':19,'sources':470,'views':4156,'activeD2':159,'activeCells':1113,'historicalCells':35,'cq':26,'historicalFindings':36,'openSplits':28,'crossOwnerRequired':89,'crossOwnerOptional':242}
assert cov['acceptedClaims']==0 and len(cov['unresolvedInventory'])==60
no_direct=[x for x in cov['capabilities'] if x['status']=='ACTIVE' and not x['claimRefs']]
assert len(no_direct)==22 and all(x['qualification']=='EXPLICIT_NO_DIRECT_CLAIM_REVIEW_REQUIRED' for x in no_direct)
assert len(cov['historical'])==36 and len(cov['splits'])==28 and all(x['equivalence'] is False for x in cov['splits'])
assert sha('docs/validation/integration/independent-score-summary.json')=='d51b8ea8b665d781390a2fb939a8324ce83c5fb81ef3d4843108c275293b0b41'
assert score['validGraded']==100 and score['excluded']==4 and score['totalSlots']==104
assert [score['perArm'][a]['meanNormalized'] for a in 'ABCD']==[.724,.744,.736,.776]
assert [score['perArm'][a]['hardFailureResponses'] for a in 'ABCD']==[1,1,1,0]
assert run['attempts']==run['valid']==100 and run['stop'] is None
assert run['observedPromptTokens']==158079 and run['observedCompletionTokens']==62667
assert reg['checks']==reg['passed']==8616 and reg['suiteCount']==reg['passedSuites']==28 and reg['previousRawBytesIdentical']==28
assert len(chain['reviewedMerges'])==21 and chain['currentReviewedPaths']==790 and not chain['uncoveredActivePaths']
for r in chain['reviewedMerges']:
 assert git('rev-parse',r['reviewedHead']+'^{tree}')==r['reviewedTree']
 assert git('rev-parse',r['merge']+'^{tree}')==r['mergeTree']
 for p in r['changedPaths']:
  # exact reviewed contribution, including removal
  def get(c):
   v=subprocess.run(['git','rev-parse',c+':'+p],capture_output=True,text=True)
   return v.stdout.strip() if v.returncode==0 else None
  assert get(r['reviewedHead'])==get(r['merge']),p
frozen=read('docs/implementation/v0.1.0/native-materialization-receipt.json')['actual']['evidence']
historical=sorted({r['issue'] for r in cov['historical']})
assert len(frozen)==22 and len(historical)==15
def task(r):
 n=r['number'];i=api('issues/'+str(n));d=api('issues/'+str(n)+'/dependencies/blocked_by?per_page=100')
 expect={x['number'] for x in r['blocked_by']}
 assert expect<={x['number'] for x in d},n
 assert i['state']==('open' if n==107 else 'closed'),n
 assert all(x['state']=='closed' for x in d),n
 return {'task':r['task'],'number':n,'state':i['state'],'nativeDependencies':[{'number':x['number'],'state':x['state']} for x in d],'originalEdgesPreserved':True}
def old(n):
 i=api('issues/'+str(n));assert i['state']=='open',n
 return {'number':n,'state':i['state'],'title':i['title']}
def review(r):
 c=api('issues/comments/'+str(r['reviewComment']));assert hashlib.sha256(c['body'].encode()).hexdigest()==r['reviewBodySha256']
 p=api('pulls/'+str(r['pr']));assert p['merged'] and p['head']['sha']==r['reviewedHead'] and p['merge_commit_sha']==r['merge']
 return {'pr':r['pr'],'comment':r['reviewComment'],'head':r['reviewedHead'],'merge':r['merge'],'type':r['reviewType'],'exactBodyVerified':True}
with concurrent.futures.ThreadPoolExecutor(max_workers=4) as e:
 tasks=list(e.map(task,frozen));hist=list(e.map(old,historical));reviews=list(e.map(review,chain['reviewedMerges']))
for n,expected in [(147,'closed'),(148,'closed'),(150,'closed'),(151,'closed')]:
 assert api('issues/'+str(n))['state']==expected
for n,h,m in [(149,E03,T07),(152,'2e17c10a7d4c98b755837170c0c6b0bc7d8153d2',BASE)]:
 p=api('pulls/'+str(n));assert p['merged'] and p['head']['sha']==h and p['merge_commit_sha']==m
for n in (131,132,134):
 p=api('pulls/'+str(n));assert p['state']=='closed' and not p['merged']
verdict=api('issues/comments/7249802562')['body'];assert 'RESULT=ACCEPT_SCOPED' in verdict and E03 in verdict
assert api('branches/version%2Fv0.1.0')['commit']['sha']==BASE
assert api('branches/main')['commit']['sha']==MAIN
mb=git('merge-base',MAIN,BASE)
assert diff(mb,MAIN)==['README.md'] and git('rev-list','--count',BASE+'..'+MAIN)=='1'
assert '#1](https://github.com/kaicreator-mm/audio-kg/issues/1)' in pathlib.Path('README.md').read_text()
assert not api('releases?per_page=100')
doc={'status':'BUILDER_CLOSURE_READBACK_ONLY','base':BASE,'tree':TREE,'actualReadAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'T07':{'head':E03,'merge':T07,'reviewComment':7249802562,'scoreSha256':sha('docs/validation/integration/independent-score-summary.json')},'originalTasks':tasks,'closedOriginalTasks':21,'historicalIssues':hist,'reviewedContributions':reviews,'counts':cov['counts'],'noDirectClaimCells':[x['id'] for x in no_direct],'unresolvedInventoryCount':60,'historicalFindingCount':36,'openSplitCount':28,'main':{'sha':MAIN,'mergeBase':mb,'mainOnlyPaths':['README.md'],'mainOnlyCommits':1,'normalMergeConflict':'README.md','requiredFinalTree':'EXACT_QUALIFIED_CANDIDATE_TREE','integrationNotExecuted':True},'actualLLM':{'valid':100,'slots':104,'graded':100,'hardFailureResponses':3,'meanScores':{a:score['perArm'][a]['meanNormalized'] for a in 'ABCD'},'noNewCalls':True},'regression':{'checks':8616,'suites':28,'actualPriorTestedSha':reg['testedHead'],'noImpactReason':'T07 independent score metadata and current navigation only, no executable inputs or frozen KG/contract changes'},'acceptedClaims':0,'releaseVerdict':'BLOCKED_PENDING_T08_REQUIRED_INDEPENDENT_REVIEW_AND_RELEASE_QUALIFICATION'}
print(json.dumps(doc,ensure_ascii=False,indent=2))
