"""Gemini direct-audio candidate adapter. Requires explicit owner scope approval.

Never send held-out clips, model predictions, source identities or mapping.
Provider processing must be configured with appropriate data-use terms.
No external request in unit tests; no automatic retries. Candidate only.
"""
import argparse,base64,hashlib,json,os,pathlib,re,time,urllib.request,urllib.error
from assisted_reference import require,valid_value
from collect_human_returns import resolve_context
from build_human_package import sha
P=pathlib.Path
PROMPT="""Analyze ONLY this 20-second audio excerpt. Return one JSON object with keys lyrics and music. Lyrics: {"state":"TEXT","text":"verbatim audible Burmese lyrics"}; if no audible singing use NO_SINGING and empty string, if unclear use UNINTELLIGIBLE and null, if mixed language cannot faithfully represent use MIXED_LANGUAGE and null. Do not infer missing words from song identity, translate, or invent lyrics. Music: {"intervals":[{"start_ms":0,"end_ms":20000,"state":"AMBIGUOUS","label":null}]}. Partition exactly 0..20000 milliseconds using integer boundaries. Use TRIAD only when the heard root and major/minor quality are sufficiently clear; label C:maj, C#:min etc. Use NO_CHORD, OUTSIDE_VOCAB, AMBIGUOUS or NOT_APPLICABLE with null otherwise. If music is unclear, abstain, not guess. These are unverified candidate annotations, not ground truth. Return JSON only."""
def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
def request_body(raw):
    require(0<len(raw)<=8*1024*1024,'bounded inline WAV')
    return {"contents":[{"role":"user","parts":[{"text":PROMPT},{"inlineData":{"mimeType":"audio/wav","data":base64.b64encode(raw).decode("ascii")}}]}],"generationConfig":{"responseMimeType":"application/json","temperature":0,"maxOutputTokens":4096}}
def extract(response):
    rows=response.get('candidates',[])
    require(len(rows)==1 and rows[0].get('finishReason')=='STOP','no complete model response')
    parts=rows[0].get('content',{}).get('parts',[])
    text=''.join(p.get('text','') for p in parts if not p.get('thought',False))
    require(0<len(text)<=100000,'bounded nonempty result')
    obj=json.loads(text)
    require(set(obj)=={'lyrics','music'},'output shape')
    for role in obj:
        valid_value(role,obj[role])
        states=[obj[role]['state']] if role=='lyrics' else [r['state'] for r in obj[role]['intervals']]
        require('UNANNOTATED' not in states,'model cannot author reference states')
    return obj
class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):return None
def call(model,key,body):
    require(re.fullmatch(r'gemini-[a-zA-Z0-9][a-zA-Z0-9.-]{0,100}',model),'exact model ID')
    req=urllib.request.Request('https://generativelanguage.googleapis.com/v1beta/models/'+model+':generateContent',data=canonical(body),headers={'Content-Type':'application/json','x-goog-api-key':key},method='POST')
    with urllib.request.build_opener(NoRedirect).open(req,timeout=120) as resp:
        raw=resp.read(2*1024*1024+1)
        require(len(raw)<=2*1024*1024,'response budget')
    return raw,json.loads(raw)
def write(p,x):
    with p.open('xb') as f:f.write(canonical(x))
def main():
    os.umask(0o077)
    p=argparse.ArgumentParser()
    for k in ('root','scope','out'):p.add_argument('--'+k,type=P,required=True)
    p.add_argument('--scope-pin',required=True);p.add_argument('--model',required=True)
    p.add_argument('--count',type=int,choices=(1,32),default=1)
    p.add_argument('--approved-paid-data-processing',action='store_true')
    a=p.parse_args()
    require(a.approved_paid_data_processing,'confirm appropriate account data-use terms before request')
    key=os.environ.get('GEMINI_API_KEY','');require(bool(key),'Gemini credential required')
    require(a.out.parent.is_dir() and a.out.parent.stat().st_mode&0o077==0 and not a.out.exists(),'fresh private output')
    scope,rows,bindings=resolve_context(a.root,a.scope,a.scope_pin)
    a.out.mkdir(mode=0o700);(a.out/'raw').mkdir(mode=0o700)
    vals={'lyrics':[],'music':[]};versions=set();receipts=[];run=hashlib.sha256(canonical({'scope':a.scope_pin,'model':a.model,'prompt_sha256':hashlib.sha256(PROMPT.encode()).hexdigest(),'start_ns':time.time_ns()})).hexdigest()
    for i,u in enumerate(scope['units'][:a.count],1):
        row=rows[u];wav=a.root/'operator/reference-clips-204/clips'/row['filename'];raw=wav.read_bytes()
        require(hashlib.sha256(raw).hexdigest()==row['clip_sha256'],'source drift')
        body=request_body(raw);t=time.monotonic()
        try:r,response=call(a.model,key,body)
        except urllib.error.HTTPError as e:
            write(a.out/'failure.private.json',{'http_status':e.code,'completed':i-1,'acceptedClaims':0})
            raise SystemExit('provider HTTP status '+str(e.code))
        except (OSError,ValueError):
            write(a.out/'failure.private.json',{'status':'TRANSPORT_OR_RESPONSE_ERROR','completed':i-1,'acceptedClaims':0})
            raise SystemExit('provider transport/response failed')
        f=a.out/'raw'/f'{i:02d}.json'
        with f.open('xb') as w:w.write(r)
        try:v=extract(response)
        except (ValueError,KeyError,TypeError):
            write(a.out/'failure.private.json',{'status':'INVALID_CANDIDATE','completed':i-1,'raw_sha256':sha(f),'acceptedClaims':0})
            raise SystemExit('invalid model candidate; no retry')
        version=response.get('modelVersion')
        require(isinstance(version,str) and bool(version),'model version missing')
        versions.add(version);require(len(versions)==1,'model version drift')
        receipts.append(dict(unit=u,clip_sha256=row['clip_sha256'],raw_sha256=sha(f),response_id=response.get('responseId'),model_version=version,elapsed_s=round(time.monotonic()-t,3),usage=response.get('usageMetadata')))
        for role in vals:vals[role].append(dict(unit=u,clip_sha256=row['clip_sha256'],value=v[role]))
        print(json.dumps({'completed':i,'total':a.count}),flush=True)
    outputs={}
    for role,rows_ in vals.items():
        path=a.out/(role+'-candidate.private.json')
        write(path,dict(format='independent-candidate/1',role=role,manifest_sha256=scope['manifest_sha256'],provider='gemini-direct-audio',model=next(iter(versions)),run_id=run,units=rows_))
        outputs[role]=sha(path)
    path=a.out/'receipt.private.json';write(path,dict(format='external-audio-candidate-receipt/1',scope_sha256=a.scope_pin,requested_model=a.model,model_version=next(iter(versions)),prompt_sha256=hashlib.sha256(PROMPT.encode()).hexdigest(),run_id=run,rows=receipts,outputs=outputs,acceptedClaims=0))
    print(json.dumps(dict(status='EXTERNAL_AUDIO_CANDIDATES_ONLY',clips=a.count,rows=a.count*2,outputs=outputs,receipt_sha256=sha(path),acceptedClaims=0),sort_keys=True))
if __name__=='__main__':main()
