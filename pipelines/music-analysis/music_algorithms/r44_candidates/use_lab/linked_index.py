"""Advisory rules bound to generated use receipts, not an execution authority."""
import argparse,json
import linked_block as m
import block_chain as c
import workflows as w

def read(n):return json.loads((m.HERE/n).read_text())
def build():
    r=read('LINKED-RESULTS.json');p=read('LINKED-PERFORMANCE.json')
    if (r['base_head'],r['scope'],r['execution_authority'],r['quality'])!=(m.BASE,'GENERATED_FIXTURES_ONLY',False,'NOT_ASSESSED'):raise ValueError('scope')
    if r['source_sha256']!=w.sha((m.HERE/'linked_block.py').read_bytes()) or r['prior_source_sha256']!=w.sha((m.HERE/'block_chain.py').read_bytes()) or r['bindings']!=c.pins():raise ValueError('source drift')
    if p['source_sha256']!=r['source_sha256'] or p['exact_pcm'] is not True or p['execution_authority'] is not False:raise ValueError('performance binding')
    if [x['case'] for x in r['cases']]!=[0,1,2,3]:raise ValueError('coverage')
    for x in r['cases'][:3]:
        if x['exact_jit_scalar'] is not True or x['receipt']['output']!=x['scalar']['output'] or x['rmse']>2e-8 or x['alternate_rmse']>2e-8 or x['reset_rmse']<=x['rmse']:raise ValueError('parity')
    for x in r['cases'][1:3]:
        if x['linked_balance_error']>1e-8 or x['unlinked_balance_error']<=x['linked_balance_error']:raise ValueError('linked gain control')
    x=r['cases'][3]
    if x['exact_rollback'] is not True or x['receipt']['selected'] is not False or x['receipt']['completed_blocks']<1:raise ValueError('rollback')
    entries={
      'linked-stereo':dict(rule='For the causal sample-envelope compressor when instantaneous stereo balance must be retained, derive one squared max-channel power detector and apply the identical gain to both channels. Carry one envelope and independent SOS/FIR histories over chunks.',limits='Two generated stereo fixtures, mono backward parity; weak channel is additionally attenuated. Not proof of stereo perception or desired mix, nor arbitrary multichannel/IR routing.'),
      'optional-jit':dict(rule='Use explicit warmed JIT backend for repeated envelope recurrence only when available and exact-law parity is established. Retain scalar for cold/short work; compare total chain and compilation overhead separately.',limits='Numba/llvmlite versions pinned in receipt, no automatic installation/fallback; compilation cost may dominate, no real-time guarantee. Combined RSS only.'),
      'stereo-rollback':dict(rule='Validate all channels and stage the entire candidate output; if either channel violates normalized range, reject both and return original PCM.',limits='In-memory bounded generated arrays; no file streaming, durable publication or cancellation qualification.')}
    for e in entries.values():e.update(execution_authority=False,quality='NOT_ASSESSED')
    return dict(format='audio-kg-r44-linked-block-experience/1',receipt_sha256=w.sha((m.HERE/'LINKED-RESULTS.json').read_bytes()),performance_sha256=w.sha((m.HERE/'LINKED-PERFORMANCE.json').read_bytes()),entries=entries)
def query(name):
    idx=read('LINKED-EXPERIENCE.json')
    if idx!=build():raise ValueError('experience drift')
    return dict(idx['entries'][name],measurements=read('LINKED-PERFORMANCE.json') if name=='optional-jit' else read('LINKED-RESULTS.json')['cases'])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=['linked-stereo','optional-jit','stereo-rollback']);a=p.parse_args();print(json.dumps(build() if a.action=='build' else query(a.name),indent=2,allow_nan=False))
