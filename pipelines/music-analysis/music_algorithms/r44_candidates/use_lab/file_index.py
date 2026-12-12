"""Evidence-bound generated-file workflow advice; no execution authority."""
import argparse,json
import file_chain as m
import workflows as w

def read(n):return json.loads((m.HERE/n).read_text())
def build():
    r=read('FILE-RESULTS.json');p=read('FILE-PERFORMANCE.json')
    if (r['base_head'],r['scope'],r['execution_authority'],r['quality'])!=(m.BASE,'GENERATED_FIXTURES_ONLY',False,'NOT_ASSESSED'):raise ValueError('scope')
    if r['source_sha256']!=w.sha((m.HERE/'file_chain.py').read_bytes()) or r['linked_sha256']!=w.sha((m.HERE/'linked_block.py').read_bytes()):raise ValueError('source drift')
    if p['source_sha256']!=r['source_sha256'] or p['execution_authority'] is not False or p['exact_pcm'] is not True:raise ValueError('performance scope')
    rows=r['cases']
    if [x['case'] for x in rows]!=['mono-tail','stereo-24s','stereo-60s','late-range','wrong-hash','cancel']:raise ValueError('coverage')
    if not all(x['input_unchanged'] and x['stage_clean'] for x in rows):raise ValueError('integrity')
    if not all(x['receipt']['selected'] and x['output_exists'] and x['exact_pcm'] and x['rmse']==0 for x in rows[:2]):raise ValueError('same-partition parity')
    if not rows[2]['receipt']['selected'] or not rows[2]['output_exists'] or rows[2]['alternate_rmse']>2e-8:raise ValueError('long parity')
    if [x['receipt']['reason'] for x in rows[3:]]!=['STAGE_OUTPUT_RANGE','INPUT_FINGERPRINT_MISMATCH','CANCELLED'] or any(x['receipt']['selected'] or x['output_exists'] for x in rows[3:]):raise ValueError('transaction')
    if len(p['rows'])!=5 or any(x['stream']['output']!=x['memory']['output'] for x in p['rows']):raise ValueError('performance parity')
    entries={
      'file-state':dict(rule='Use the same block geometry, continuous SOS and linked envelope, and FIR input history for bounded float WAV; read, process and write blocks without accumulating the full PCM. Verify same-partition parity and independently compare partitions.',limits='Generated 48k float WAV only, mono/stereo diagonal IR, 180s design cap tested 60s. No arbitrary file decoder, true-peak certification or admitted real-audio dispatcher.'),
      'staged-publication':dict(rule='Stage output in private same-filesystem scratch, verify complete input fingerprint and staged output readback, fsync the staged file and publish via no-overwrite hard link. On range, identity or cooperative cancellation failure, do not select an output.',limits='No directory fsync/crash recovery claim, no security isolation against hostile directory races, no durable job cancellation or source authorization from a hash. Requires hard-link support.'),
      'file-memory':dict(rule='Measure per-route fresh-process RSS and full file processing time separately. Use file blocks for bounded working-set growth rather than assuming higher throughput.',limits='Five 24s scalar paired trials, one 60s stream measurement, imports in RSS and out of timer, cache uncontrolled, memory control lacks atomic staging, not production benchmark.')}
    for e in entries.values():e.update(execution_authority=False,quality='NOT_ASSESSED')
    return dict(format='audio-kg-r44-file-experience/1',receipt_sha256=w.sha((m.HERE/'FILE-RESULTS.json').read_bytes()),performance_sha256=w.sha((m.HERE/'FILE-PERFORMANCE.json').read_bytes()),entries=entries)
def query(name):
    idx=read('FILE-EXPERIENCE.json')
    if idx!=build():raise ValueError('experience drift')
    return dict(idx['entries'][name],measurements=read('FILE-PERFORMANCE.json') if name=='file-memory' else read('FILE-RESULTS.json')['cases'])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['build','query']);p.add_argument('name',nargs='?',choices=['file-state','staged-publication','file-memory']);a=p.parse_args();print(json.dumps(build() if a.action=='build' else query(a.name),indent=2,allow_nan=False))
