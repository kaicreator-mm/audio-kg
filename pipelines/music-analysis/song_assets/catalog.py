"""Derived discovery index in the existing producer SQLite DB.
No new service, no duplicate waveform/feature data, no change to original stage
or completion authority. Reconcile after package publication, not before.
"""
from pathlib import Path
import json
import sap
SELECTED_KINDS={"VOCAL_REFERENCE","VOCAL_PHRASE","INSTRUMENT_PHRASE","BASS_LINE","DRUM_LOOP","ACCOMPANIMENT_LOOP","MOTIF","REPEATED_PASSAGE","SECTION","TRANSITION","NOTE_SAMPLE","DRUM_HIT","TRANSFERABLE_PATTERN","COVER","CROSS_LANGUAGE_COVER","REARRANGEMENT","STYLE_TRANSFER","REHARMONIZATION","DUET_CHOIR","INSTRUMENTAL","ACOUSTIC","REMIX","LOCAL_IMPROVEMENT"}
V2_KINDS={"song_knowledge"}
def create(db):
    with db:
        db.execute("""CREATE TABLE IF NOT EXISTS sap_build (
           content_sha256 TEXT NOT NULL, build_id TEXT NOT NULL, path TEXT NOT NULL,
           seal_sha256 TEXT NOT NULL, plan_sha256 TEXT NOT NULL, status TEXT NOT NULL,
           title TEXT, artist TEXT, language TEXT, summary_json TEXT NOT NULL,
           PRIMARY KEY(content_sha256,build_id))""")
        db.execute("""CREATE TABLE IF NOT EXISTS sap_part (
           content_sha256 TEXT NOT NULL, build_id TEXT NOT NULL, part_id TEXT NOT NULL,
           kind TEXT NOT NULL, start_frame INTEGER, end_frame INTEGER,
           target_language TEXT, target_style TEXT, state TEXT NOT NULL,
           PRIMARY KEY(content_sha256,build_id,part_id),
           FOREIGN KEY(content_sha256,build_id) REFERENCES sap_build(content_sha256,build_id))""")
        db.execute("CREATE INDEX IF NOT EXISTS sap_part_kind_lang ON sap_part(kind,target_language,target_style)")
def register(db,package,*,max_parts=256,require_complete=False):
    """Register an existing sealed package only; same build's seal is immutable.
    Full readback on register; existing identical entry is safe to reconcile.
    """
    sap.need(type(max_parts) is int and 1<=max_parts<=20000 and type(require_complete) is bool,"catalog registration bound")
    root=Path(package)
    sap.need(root.is_dir() and not root.is_symlink() and not root.parent.is_symlink(),"catalog package path")
    bid=sap.verify(root);seal=sap.file_sha(root/"seal.json")
    index=sap.ro(root/"manifest.sqlite")
    try:
        p=index.execute("select content_sha256,build_id,plan_sha256,status,title,artist,language,summary_json from package").fetchone()
        sap.need(p is not None and (root.parent.name,root.name)==(p[0],bid) and p[1]==bid,"catalog directory identity")
        parts=[]
        v2=sap.read_json(root/"seal.json")["format"]=="audio-kg-sap-seal/2"
        for row in index.execute("select id,kind,start_frame,end_frame,state,summary_json from part order by kind,id"):
            if row[1] not in SELECTED_KINDS and not (v2 and row[1] in V2_KINDS):continue
            j=json.loads(row[5]);lang,style=j.get("target_language"),j.get("target_style")
            sap.need((lang is None or isinstance(lang,str)) and (style is None or isinstance(style,str)),"catalog part summary")
            if len(parts)>=max_parts:
                sap.need(not require_complete,"catalog complete registration capacity")
                break
            parts.append((p[0],bid,row[0],row[1],row[2],row[3],lang,style,row[4]))
    finally:index.close()
    create(db)
    with db:
        old=db.execute("select seal_sha256 from sap_build where content_sha256=? and build_id=?",p[:2]).fetchone()
        sap.need(old is None or old[0]==seal,"catalog immutable seal conflict")
        db.execute("""INSERT INTO sap_build VALUES(?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(content_sha256,build_id) DO UPDATE SET path=excluded.path""",
            (p[0],bid,str(root.resolve()),seal,*p[2:]))
        db.execute("delete from sap_part where content_sha256=? and build_id=?",p[:2])
        db.executemany("insert into sap_part values(?,?,?,?,?,?,?,?,?)",parts)
    return {"content_sha256":p[0],"build_id":bid,"indexed_parts":len(parts),"status":p[3]}
def reconcile(db,root,*,limit=50):
    """Bounded discovery of published package dirs; interrupted/unindexed
    packages recover without rerunning analysis. Invalid packages reported,
    never silently repaired or indexed.
    """
    sap.need(type(limit) is int and 1<=limit<=1000,"reconcile limit")
    root=Path(root);results=[]
    for content in sorted(root.iterdir()):
        if not sap.pin(content.name) or not content.is_dir() or content.is_symlink():continue
        for build in sorted(content.iterdir()):
            if not sap.pin(build.name) or not build.is_dir() or build.is_symlink():continue
            if len(results)>=limit:return results
            try:results.append(register(db,build))
            except (ValueError,OSError,KeyError) as e:
                results.append({"content_sha256":content.name,"build_id":build.name,"status":"REJECTED","error_type":type(e).__name__})
    return results
def lookup(db,kind,*,target_language=None,limit=50,after=None):
    sap.need(kind in SELECTED_KINDS|V2_KINDS and type(limit) is int and 1<=limit<=200,"catalog lookup scope")
    sap.need(after is None or (isinstance(after,tuple) and len(after)==3 and all(isinstance(x,str) and x for x in after)),"catalog cursor")
    create(db)
    return [dict(zip(("content_sha256","build_id","part_id","status","state","path","seal_sha256"),r))
        for r in db.execute("""select p.content_sha256,p.build_id,p.part_id,b.status,p.state,b.path,b.seal_sha256
          from sap_part p join sap_build b using(content_sha256,build_id)
          where p.kind=? and (? is null or p.target_language=?)
            and (? is null or (p.content_sha256,p.build_id,p.part_id)>(?,?,?))
          order by p.content_sha256,p.build_id,p.part_id limit ?""",(kind,target_language,target_language,
            None if after is None else after[0],*(after or ("","","")),limit))]

def verify_complete_kind(db,package,kind,*,max_parts=4096):
    """Page the current exact sealed build and verify every ID and anchor.
    Single private delivery catalog only. No new authoritative storage.
    """
    root=Path(package);sap.need(kind in SELECTED_KINDS|V2_KINDS and type(max_parts) is int and 1<=max_parts<=20000,"catalog complete verification scope")
    bid=sap.verify(root);seal=sap.file_sha(root/"seal.json");content=root.parent.name
    index=sap.ro(root/"manifest.sqlite")
    try:
        expected={r[0]:r[1] for r in index.execute("select id,state from part where kind=?",(kind,))}
        sap.need(len(expected)<=max_parts,"catalog complete read bound")
    finally:index.close()
    # This function is intentionally limited to the per-build private catalog.
    sap.need(db.execute("select count(*) from sap_build").fetchone()==(1,),"catalog single build scope")
    found={};after=None
    while True:
        rows=lookup(db,kind,limit=200,after=after)
        if not rows:break
        for x in rows:
            key=x["part_id"]
            sap.need((x["content_sha256"],x["build_id"],x["seal_sha256"])==(content,bid,seal)
                     and Path(x["path"])==root.resolve() and key not in found,"catalog complete row binding")
            found[key]=x["state"]
            sap.need(len(found)<=max_parts,"catalog complete query bound")
        last=rows[-1];after=tuple(last[k] for k in ("content_sha256","build_id","part_id"))
    sap.need(found==expected,"catalog complete part drift")
    return len(found)
def resolve(db,content_sha256,build_id,part_id):
    """Verify actual package, expected seal and exact part before consumer use."""
    row=db.execute("""select b.path,b.seal_sha256 from sap_build b join sap_part p using(content_sha256,build_id)
        where b.content_sha256=? and b.build_id=? and p.part_id=?""",(content_sha256,build_id,part_id)).fetchone()
    sap.need(row is not None,"catalog part missing")
    root=Path(row[0]);sap.need(sap.verify(root,expected_seal=row[1])==build_id,"catalog result identity")
    index=sap.ro(root/"manifest.sqlite")
    try:
        p=index.execute("select content_sha256 from package").fetchone()
        sap.need(p is not None and p[0]==content_sha256 and index.execute("select 1 from part where id=?",(part_id,)).fetchone() is not None,"catalog part drift")
    finally:index.close()
    return root
