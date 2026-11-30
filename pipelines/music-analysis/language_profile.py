"""Strict per-corpus configuration; no network or language detection implicit."""
import json, pathlib, re
from zoneinfo import ZoneInfo
from datetime import datetime
LANGUAGES={'my':('my','mya_Mymr','Mymr'),'zh':('zh','cmn_Hans','Hans'),'en':('en','eng_Latn','Latn'),'ja':('ja','jpn_Jpan','Jpan')}
FIELDS={'id','remote','language','culture','timezone','start_hour','end_hour','namespace','knowledge','asr_backends'}
ANALYSIS_TARGETS={
    'harmony_structure':('triad_candidate','native_tuning'),
    'production':('level_proxies','calibrated_loudness'),
    'vocal_pitch':('pitch_candidate','verified_voicing'),
    'asr':('text_candidate','word_alignment'),
    'association':('chunk_association','syllable_alignment'),
}
def validate(p):
    if not isinstance(p,dict) or not FIELDS<=set(p)<=FIELDS|{'analysis_targets','source_kind'}:raise ValueError('profile fields')
    targets=p.get('analysis_targets',{})
    if not isinstance(targets,dict) or any(k not in ANALYSIS_TARGETS or v not in ANALYSIS_TARGETS[k] for k,v in targets.items()):raise ValueError('analysis target')
    if targets and not p['knowledge']:raise ValueError('analysis targets require knowledge gate')
    if not isinstance(p['id'],str) or not re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,63}',p['id']):raise ValueError('profile id')
    if p['language'] not in LANGUAGES:raise ValueError('unsupported language adapter')
    if not isinstance(p['remote'],str) or not re.fullmatch(r'[A-Za-z0-9_][A-Za-z0-9_-]*:[^\x00-\x1f]+',p['remote']) or '..' in pathlib.PurePosixPath(p['remote'].split(':',1)[1]).parts:raise ValueError('remote')
    kind=p.get('source_kind','rclone')
    if kind not in ('rclone','local'):raise ValueError('source kind')
    if kind=='local':
        raw=p['remote'].removeprefix('localdisk:');q=pathlib.PurePosixPath(raw)
        if not p['remote'].startswith('localdisk:') or not q.is_absolute() or q==pathlib.PurePosixPath('/') or raw.startswith('//') or str(q)!=raw or '..' in q.parts:raise ValueError('local source root')
    elif p['remote'].startswith('localdisk:'):raise ValueError('local source kind required')
    if not isinstance(p['culture'],str) or not p['culture'].strip() or len(p['culture'])>100:raise ValueError('culture')
    if not isinstance(p['namespace'],str) or not re.fullmatch(r'music\.[a-z0-9_.-]+',p['namespace']):raise ValueError('namespace')
    ZoneInfo(p['timezone'])
    a,b=p['start_hour'],p['end_hour']
    if type(a)!=int or type(b)!=int or not 0<=a<b<=24:raise ValueError('window')
    a=p['asr_backends']
    if not isinstance(a,list) or any(x not in ('omni','whisper') for x in a) or len(set(a))!=len(a):raise ValueError('ASR backend set')
    if type(p['knowledge'])!=bool:raise ValueError('knowledge flag')
    return dict(p)
def load(path):return validate(json.loads(pathlib.Path(path).read_text(encoding='utf-8')))
def language(p):
    w,o,s=LANGUAGES[p['language']];return {'code':p['language'],'whisper':w,'omni':o,'script':s}
def open_window(p,day,now=None):
    if not day:return True
    now=now or datetime.now(ZoneInfo(p['timezone']))
    now=now.astimezone(ZoneInfo(p['timezone']))
    return now.date().isoformat()==day and p['start_hour']<=now.hour<p['end_hour']
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('profile');a.add_argument('field',choices=['remote','window']);a.add_argument('date',nargs='?');x=a.parse_args();p=load(x.profile)
    if x.field=='remote':print(p['remote'])
    else:raise SystemExit(0 if open_window(p,x.date) else 3)
