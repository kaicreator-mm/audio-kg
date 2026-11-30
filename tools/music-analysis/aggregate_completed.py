"""Read-only exact-manifest completed-plan aggregation; separate from pinned producer runtime."""
import argparse, collections, contextlib, hashlib, json, os, pathlib, re, sqlite3, sys
P=pathlib.Path
MANIFESTS={'2644fee324e6eeb20c16df808f903896a342fc0e47a0269084601b9178c9738a','39efcf1b730a22ac35bbe3fe0c148d11a4729c0a938d579d36e6bbb626c94364','fc6757e561fab8c171dfccd8d8e038390745ff435bc4a51970dd692d4a2d6f8e'}
MANIFESTS.add('5fc7a57d02a0fc8462ac1674684883a439dfec69578234a406dee14c25d84687')
MANIFESTS.add('9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa')
HEX=re.compile(r'[0-9a-f]{64}\Z')
def hexid(x):return isinstance(x,str) and HEX.fullmatch(x) is not None
def load_runtime(path):
    p=P(path).resolve()
    if hashlib.sha256((p/'SHA256SUMS').read_bytes()).hexdigest() not in MANIFESTS:raise ValueError('unqualified runtime manifest')
    for line in (p/'SHA256SUMS').read_text().splitlines():
        h,n=line.split('  ',1);f=(p/n).resolve()
        if not f.is_relative_to(p) or hashlib.sha256(f.read_bytes()).hexdigest()!=h:raise ValueError('runtime file mismatch')
    sys.path.insert(0,str(p))
    import unified
    if P(unified.__file__).resolve()!=p/'unified.py':raise ValueError('runtime import mismatch')
    return unified
def summarize(db,profile,plan,source_ids):
    import unified
    from knowledge_consumption import integrity, replay, runtime
    if not hexid(plan) or not isinstance(source_ids,list) or not 1<=len(source_ids)<=10000 or any(not hexid(x) for x in source_ids) or len(set(source_ids))!=len(source_ids):raise ValueError('invalid explicit plan/source selection')
    if not profile['knowledge']:raise ValueError('knowledge-enabled runtime required')
    bundle=runtime.load(); by={}; cfg0=None
    for sid in sorted(source_ids):
        c=db.execute('SELECT content_sha FROM completion WHERE source_id=? AND plan=?',(sid,plan)).fetchone()
        b=db.execute('SELECT content_sha,context_identity FROM completion_binding WHERE source_id=? AND plan=?',(sid,plan)).fetchone()
        if not c or not b or c[0]!=b[0] or not all(hexid(x) for x in b):raise ValueError('missing or inconsistent completion')
        h,ci=b;integrity.check_source(db,sid,h)
        _,inputs=integrity.read(db,h,'knowledge_context',ci,unified.identity)
        cfg=inputs['config']
        if unified.identity('plan',cfg)!=plan or cfg.get('profile')!=profile or cfg.get('mode')!=inputs['mode'] or cfg.get('asr')!=inputs['backends'] or cfg.get('knowledge_bundle_sha256')!=bundle['sha256']:raise ValueError('plan config mismatch')
        if cfg0 is not None and cfg!=cfg0:raise ValueError('mixed configuration')
        cfg0=cfg
        snap,_,obs=replay.snapshot(db,bundle,profile,h,ci,expected_mode=cfg['mode'],expected_backends=cfg['asr'],expected_config=cfg)
        stage=obs['harmony_structure'];entry=(ci,stage['identity'],integrity.digest(stage['payload']))
        if h in by and by[h][0]!=entry:raise ValueError('ambiguous same-content stage')
        by[h]=(entry,stage['payload'])
    return by,cfg0
def report(db,profile,plan,source_ids,k=5):
    import numpy as np
    from sklearn.cluster import KMeans
    from sklearn.preprocessing import StandardScaler
    if type(k)!=int or not 2<=k<=20:raise ValueError('clusters 2..20')
    rows,cfg=summarize(db,profile,plan,source_ids)
    chords=collections.Counter();vectors=[];diagnostics=[];bindings=[]
    for h,(entry,v) in sorted(rows.items()):
        bindings.append({'content_sha':h,'context_identity':entry[0],'harmony_identity':entry[1],'payload_sha256':entry[2]})
        reasons=collections.Counter()
        for w in v['chord_windows']:
            chords[w['label'] or 'UNKNOWN']+=1
            if w['label'] is None:
                low=w['similarity']<.65; narrow=w['margin']<.035
                reasons['both' if low and narrow else 'low_similarity' if low else 'narrow_margin' if narrow else 'unexplained']+=1
        diagnostics.append({'content_sha':h,'windows':len(v['chord_windows']),'unknown_reasons':dict(sorted(reasons.items()))})
        vec=v.get('vector')
        if vec is not None:
            if len(vec)!=40 or not np.isfinite(vec).all() or v.get('embedding_kind')!='handcrafted_mfcc_chroma_v1':raise ValueError('descriptor drift')
            vectors.append(vec)
    clusters=None
    if len(vectors)>=max(k,3):
        X=StandardScaler().fit_transform(np.array(vectors))
        if len(np.unique(X,axis=0))>=k:
            m=KMeans(n_clusters=k,random_state=42,n_init=10).fit(X);clusters=[{'cluster':i,'tracks':int((m.labels_==i).sum())} for i in range(k)]
    total=sum(chords.values());unknown=chords['UNKNOWN']
    return {'format':'completed-plan-aggregate/1','status':'PRIVATE_DESCRIPTIVE_CANDIDATE','plan':plan,'selected_sources':len(source_ids),'unique_contents':len(rows),'descriptor_tracks':len(vectors),'chord_windows':total,'unknown_windows':unknown,'identified_candidate_windows':total-unknown,'chord_candidates':dict(sorted(chords.items())),'diagnostics':diagnostics,'bindings':bindings,'cluster_sizes':clusters,'acceptedClaims':0,'limitations':['candidate labels not ground truth','no cross-plan/profile mixing','nonrepresentative selection; no population inference','no style label from clustering']}
def main():
    os.umask(0o077)
    a=argparse.ArgumentParser();a.add_argument('--runtime',required=True);a.add_argument('--db',required=True);a.add_argument('--profile',required=True);a.add_argument('--plan',required=True);a.add_argument('--sources',required=True);a.add_argument('--out',required=True);a.add_argument('--clusters',type=int,default=5);x=a.parse_args()
    load_runtime(x.runtime)
    import language_profile
    db=P(x.db).resolve();out=P(x.out).resolve()
    if out==db or out.exists():raise ValueError('fresh separate output required')
    with contextlib.closing(sqlite3.connect(db.as_uri()+'?mode=ro',uri=True)) as c:
        c.execute('PRAGMA query_only=ON');c.execute('BEGIN')
        result=report(c,language_profile.load(x.profile),x.plan,json.loads(P(x.sources).read_text()),x.clusters)
    with out.open('x',encoding='utf8') as f:json.dump(result,f,ensure_ascii=False,allow_nan=False,sort_keys=True)
if __name__=='__main__':main()
