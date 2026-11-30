"""Bounded in-process immutable PCM reuse candidate, not production caching."""
import hashlib,json,collections
from paired_contracts import check,digest
def key(source,decoder,recipe):
    check(digest(source) and digest(decoder),'identity')
    # Exact integer types only: bool is an int subclass and 1.0 == 1, so membership
    # alone would let True/1.0/2.0 share the identity of 1/2 (#216 P2-01).
    check(isinstance(recipe,dict) and set(recipe)=={'stream','sample_rate','channels','format'} and type(recipe['stream']) is int and recipe['stream']>=0 and type(recipe['sample_rate']) is int and 8000<=recipe['sample_rate']<=192000 and type(recipe['channels']) is int and recipe['channels'] in (1,2) and recipe['format'] in ('s16le','f32le'),'recipe')
    return hashlib.sha256(json.dumps([source,decoder,recipe],sort_keys=True,separators=(',',':')).encode()).hexdigest()
class Cache:
    def __init__(self,budget):
        check(type(budget) is int and 0<budget<=256*1024**2,'budget')
        self.budget=budget;self.size=0;self.data=collections.OrderedDict()
    def get(self,source,decoder,recipe,produce):
        k=key(source,decoder,recipe)
        if k in self.data:
            self.data.move_to_end(k);return self.data[k],True
        b=produce()
        frame=recipe['channels']*(2 if recipe['format']=='s16le' else 4)
        check(type(b) is bytes and 0<len(b)<=self.budget and len(b)%frame==0,'PCM size/type')
        while self.size+len(b)>self.budget:
            _,old=self.data.popitem(last=False);self.size-=len(old)
        self.data[k]=b;self.size+=len(b)
        return b,False
