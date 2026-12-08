"""Only the regression driver contains historical E08 fixture locators."""
import json,pathlib,sys
import v02_durable_job as j
from v02_retained_input_adapter import resolve,dispatch_gate
P=pathlib.Path
def main(w,out,recipe):
    cohort=dict(rel="v02-r1-e08-sap-cumulative-244-a9ab9245.json",h="57606f1933f8a38384adce5c5f199547f0e1ad483c5944c57f52c39607546a2a")
    census=dict(rel="v02-r1-e08-d03-capacity-census-all-315-5fa9cae9/result.private.json",h="0da60fcd4d19d154fc73877715af76b84e74198f9710887cdeb93668c18920e6")
    waves=[("data01-315-3b4d363e","e99cb812b8e04bd2e1495a57f24d0843e216c2f3b863ad197b9f8eab0fca7fb0"),("data02-315-72f2c858","35abcf30449a8b0cbe32a8f75384dce56dee2aeb180eecb02cce77d5ab7c0722"),("data03-315-72f2c858","4aea33322c03d8e175e709e488c7357e70a5490da11bd864552e92f0714594ea")]
    results=[];sources=set()
    for name,h in waves:
        d=dict(format="audio-kg-v02-retained-input-binding/1",purpose="READ_ONLY_REGRESSION",execution_authorized=False,acceptedClaims=0,cohort=cohort,census=census,wave=dict(rel="v02-r1-e08-d03-successor-"+name+"/admission.json",h=h))
        raw=j.canonical(d);dh=j.sha(raw);z=resolve(w,raw,dh,authorize=lambda x:x==raw)
        for x in z["rows"]:
            ss=x["parent"]["source_sha256"];j.need(ss not in sources,"cross-wave duplicate");sources.add(ss)
        j.atomic(out/(name+".json"),z)
        results.append(dict(wave=name,descriptor_sha256=dh,checkpoint_sha256=j.digest(out/(name+".json")),actual=z["actual"],ordinals=[x["ordinal"] for x in z["rows"]]))
        print("ADAPTER_WAVE",name,z["actual"],flush=True)
    j.need(len(sources)==15,"regression cohort")
    try:dispatch_gate(json.loads(recipe.read_bytes()),authorize=lambda x:True)
    except ValueError:gate="CLOSED"
    else:raise ValueError("E09 candidate incorrectly admitted")
    result=dict(format="audio-kg-v02-retained-input-regression/1",actual=15,waves=results,e09_gate=gate,source_decode_calls=0,model_calls=0,new_sources=0,acceptedClaims=0)
    j.atomic(out/"result.private.json",result);print("ADAPTER_RESULT "+json.dumps(dict(checkpoint_sha256=j.digest(out/"result.private.json"),**result),sort_keys=True),flush=True)
if __name__=="__main__":main(*map(P,sys.argv[1:]))
