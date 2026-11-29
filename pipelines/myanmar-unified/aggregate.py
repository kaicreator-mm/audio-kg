"""Private corpus summaries only. Explicit one selected stage identity; no auto claim."""
import argparse,json,sqlite3,pathlib
import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

def summarize(db,identity,k):
    rows=db.execute('SELECT content_sha,payload FROM stage WHERE name=? AND identity=? ORDER BY content_sha',('harmony_structure',identity)).fetchall(); vectors=[];chords={};ids=[]
    for h,p in rows:
        v=json.loads(p);vec=v.get('vector')
        if vec is None:continue
        if len(vec)!=40 or not np.isfinite(vec).all():raise ValueError('descriptor drift')
        vectors.append(vec);ids.append(h)
        for w in v['chord_windows']:
            key=w['label'] or 'UNKNOWN';chords[key]=chords.get(key,0)+1
    clusters=None
    if len(vectors)>=max(k,3):
        X=StandardScaler().fit_transform(np.array(vectors));count=len(np.unique(X,axis=0))
        if count>=k:
            m=KMeans(n_clusters=k,random_state=42,n_init=10).fit(X);clusters=[{'cluster':int(i),'tracks':int((m.labels_==i).sum())} for i in range(k)]
    return {'status':'PRIVATE_DESCRIPTIVE_CANDIDATE','stage_identity':identity,'unique_content_rows':len(rows),'descriptor_tracks':len(vectors),'chord_window_candidates':chords,'cluster_sizes':clusters,'limitations':['non-independent corpus selection; no generalization','cluster labels not musical styles','unverified chords; cannot be admitted as facts']}
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--db',required=True);a.add_argument('--identity',required=True);a.add_argument('--out',required=True);a.add_argument('--clusters',type=int,default=5);x=a.parse_args();import os;os.umask(0o077)
    if not 2<=x.clusters<=20:a.error('clusters 2..20')
    with sqlite3.connect('file:'+str(pathlib.Path(x.db).resolve())+'?mode=ro',uri=True) as db:out=summarize(db,x.identity,x.clusters)
    pathlib.Path(x.out).write_text(json.dumps(out,ensure_ascii=False,allow_nan=False))
