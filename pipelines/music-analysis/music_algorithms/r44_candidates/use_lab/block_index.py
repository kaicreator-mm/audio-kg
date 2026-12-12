"""Read-only advisory experience from the exact bounded block-chain run."""
import argparse,json
import block_chain as c
import workflows as w

def read(n):return json.loads((c.HERE/n).read_text())
def build():
    r=read('BLOCK-RESULTS.json');p=read('BLOCK-PERFORMANCE.json')
    if (r['base_head'],r['scope'],r['execution_authority'],r['quality'])!=(c.BASE,'GENERATED_FIXTURES_ONLY',False,'NOT_ASSESSED'):raise ValueError('scope')
    for k,path in [('source_sha256',c.HERE/'block_chain.py'),('catalog_sha256',w.ROOT/'CAPABILITIES.json'),('association_sha256',w.ROOT/'ASSOCIATIONS.json')]:
        if r[k]!=w.sha(path.read_bytes()):raise ValueError('stale '+k)
    if r['bindings']!=c.pins() or p['source_sha256']!=r['source_sha256'] or p['exact_pcm'] is not True or p['execution_authority'] is not False:raise ValueError('binding')
    if [q['case'] for q in r['cases']]!=list(range(4)):raise ValueError('coverage')
    for q in r['cases'][:3]:
        if q['receipt']['status']!='RENDERED' or q['receipt']['selected'] is not True or q['reset_receipt']['selected'] is not False or q['rmse']>2e-8 or q['reset_seam_rmse']<=q['seam_rmse'] or q['alternate_rmse']>2e-8:raise ValueError('parity/negative')
    q=r['cases'][3]
    if q['exact_rollback'] is not True or q['receipt']['selected'] is not False or q['receipt']['completed_blocks']<1 or q['receipt']['input']!=q['receipt']['output']:raise ValueError('rollback')
    entries={
        'continuous-state':dict(rule='For causal highpass, sample-envelope compression and causal FIR room composition, carry SOS state, squared-envelope state and input history across chunk boundaries. Preserve float32 between processors, zero state only at whole-stream start; crop IR tail to original length.',limits='Three generated mono cases, one 12s; numerical parity not exact for differing FFT partitions; no real song or generic statefulness of other algorithms. Input and output retained in memory, not a file/stream API.'),
        'atomic-late-refusal':dict(rule='Stage the full result; if a downstream processor exceeds normalized range after earlier blocks, refuse the complete candidate and return original PCM, not a partial artifact.',limits='In-memory rollback tested; does not imply durable file publication, cancellation, arbitrary resource bounds, or real-source authorization.'),
        'ir-spectrum-reuse':dict(rule='Reuse immutable IR spectrum for the same FFT size and IR across blocks; recompute if either changes. Validate actual full-chain parity and measure whole cost.',limits='36 to 1 IR transforms in one case; modest full-chain improvement; no guaranteed general speedup; no per-route RSS attribution.')}
    for e in entries.values():e.update(execution_authority=False,quality='NOT_ASSESSED')
    return dict(format='audio-kg-r44-block-experience/1',receipt_sha256=w.sha((c.HERE/'BLOCK-RESULTS.json').read_bytes()),performance_sha256=w.sha((c.HERE/'BLOCK-PERFORMANCE.json').read_bytes()),entries=entries)
def query(name):
    idx=read('BLOCK-EXPERIENCE.json')
    if idx!=build():raise ValueError('experience drift')
    return dict(idx['entries'][name],measurements=read('BLOCK-PERFORMANCE.json') if name=='ir-spectrum-reuse' else read('BLOCK-RESULTS.json')['cases'])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=['continuous-state','atomic-late-refusal','ir-spectrum-reuse']);a=p.parse_args();print(json.dumps(build() if a.action=='build' else query(a.name),indent=2,allow_nan=False))
