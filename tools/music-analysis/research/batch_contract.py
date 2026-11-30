"""Offline batch lifecycle contract; no subprocess, CUDA or model access."""
import hashlib,math
from paired_contracts import check,digest
def sha(b):return hashlib.sha256(b).hexdigest()
class Batch:
    """One model/session, fixed ordered inputs, max two; no retry after error."""
    def __init__(self,model,config,requests):
        check(digest(model) and digest(config) and 1<=len(requests)<=2,'batch bound')
        check(all(isinstance(r,dict) and set(r)=={'id','input_sha256'} and digest(r['id']) and digest(r['input_sha256']) for r in requests),'request schema')
        check(len({r['id'] for r in requests})==len(requests),'duplicate request')
        self.model=model;self.config=config;self.requests=tuple((r['id'],r['input_sha256']) for r in requests);self.results=[];self.state='READY'
    def consume(self,request_id,data,model,config,operation):
        check(self.state=='READY','session unavailable')
        self.state='BUSY'
        try:
            i=len(self.results)
            check(i<len(self.requests) and isinstance(data,bytes) and len(data)<=64*1024**2,'request bound')
            check((request_id,sha(data))==self.requests[i] and model==self.model and config==self.config,'input/model/config drift')
            result=operation(data)
            check(isinstance(result,bytes) and len(result)<=16*1024**2,'result bound')
            r={'id':request_id,'input_sha256':sha(data),'output_sha256':sha(result),'model_sha256':model,'config_sha256':config}
            self.results.append(r);self.state='COMPLETE' if len(self.results)==len(self.requests) else 'READY'
            return dict(r)
        except Exception:
            self.state='FAILED';raise
    def receipt(self):
        check(self.state=='COMPLETE','incomplete batch')
        return {'status':'SYNTHETIC_BATCH_CONTRACT_ONLY','results':[dict(r) for r in self.results],'adoption_authorized':False}
