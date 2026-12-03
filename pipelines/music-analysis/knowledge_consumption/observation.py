"""Strict candidate producer schema; same validator for write/reuse/replay.
This validates the emitted representation, not musical truth or a reference.
"""
import math,re
from .pitch_summary import summarize,SR
HEX=re.compile(r'[a-f0-9]{64}')
def num(x):return type(x) in (int,float) and math.isfinite(x)
def check(x,msg):
    if not x:raise ValueError('observation '+msg)
def bound(x,lo=0,hi=None):return num(x) and x>=lo and (hi is None or x<=hi)
def seq(x):return isinstance(x,list)
def fields(x,required,optional=()):
    return isinstance(x,dict) and set(required)<=set(x)<=set(required)|set(optional)
def text(x):return isinstance(x,str) and bool(x.strip()) and len(x)<=4096
def window(x,duration=None):
    return isinstance(x,dict) and bound(x.get('start_s')) and bound(x.get('end_s')) and x['start_s']<x['end_s'] and (duration is None or x['end_s']<=duration+.0002)
def dist(x):return seq(x) and len(x)==12 and all(bound(v,0,1) for v in x) and abs(sum(x)-1)<1e-4
def same(a,b):
    if num(a) and num(b):return math.isclose(a,b,rel_tol=1e-9,abs_tol=1e-9)
    if type(a)!=type(b):return False
    if isinstance(a,dict):return set(a)==set(b) and all(same(a[k],b[k]) for k in a)
    if isinstance(a,list):return len(a)==len(b) and all(same(x,y) for x,y in zip(a,b))
    return a==b
CHORD_NAMES=("C","C#","D","D#","E","F","F#","G","G#","A","A#","B")
CHORD_LABELS=frozenset(n+":"+q for n in CHORD_NAMES for q in ("maj","min"))
STEMS={'vocals','bass','drums','other'}
WHISPER_SEGMENT_FIELDS={'start','end','text','avg_logprob','no_speech_prob','compression_ratio'}
WHISPER_ABSTENTION_REASON='DECODER_TIME_OUTSIDE_SOURCE_BOUND'
def whisper_raw_segment(s):
    # Only the duration-bound failure has an abstention policy. All other
    # schema, numeric and ordering failures remain hard failures.
    check(fields(s,WHISPER_SEGMENT_FIELDS) and bound(s['start']) and bound(s['end']) and s['start']<=s['end'] and isinstance(s['text'],str),'Whisper raw segment')
    check(num(s['avg_logprob']) and bound(s['no_speech_prob'],0,1) and bound(s['compression_ratio']),'ASR diagnostics')

def validate_whisper_abstention(p,duration):
    a=p['decoder_abstention']
    check(fields(a,{'policy','source_duration_s','raw_segment_count','rejected_segments'}) and a['policy']=='whisper-duration-abstention/1' and bound(a['source_duration_s'],.5,600),'decoder abstention fields')
    d=a['source_duration_s']
    if duration is not None:check(same(d,duration),'decoder abstention duration')
    rows=a['rejected_segments'];n=a['raw_segment_count']
    check(seq(rows) and bool(rows) and type(n) is int and n==len(p['segments'])+len(rows) and n<=10000,'decoder abstention count')
    indexed={}
    for row in rows:
        check(fields(row,{'index','start','end','reason','text_codepoint_count','raw_segment_sha256'}) and type(row['index']) is int and 0<=row['index']<n and row['index'] not in indexed,'decoder abstention index')
        check(row['reason']==WHISPER_ABSTENTION_REASON and bound(row['start']) and bound(row['end']) and row['start']<=row['end'] and row['end']>d+1,'decoder abstention bounds')
        check(type(row['text_codepoint_count']) is int and row['text_codepoint_count']>=0 and isinstance(row['raw_segment_sha256'],str) and HEX.fullmatch(row['raw_segment_sha256']),'decoder abstention evidence')
        indexed[row['index']]=row
    check(list(indexed)==sorted(indexed),'decoder abstention order')
    retained=iter(p['segments']);prev=0
    for i in range(n):
        row=indexed[i] if i in indexed else next(retained)
        check(row['start']>=prev-.5,'decoder raw segment order');prev=row['start']

def validate_source_meta(meta,duration=None):
    check(fields(meta,{'duration_s','sample_rate','channels','codec'}) and bound(meta['duration_s'],.5,600) and type(meta['sample_rate']) is int and 0<meta['sample_rate']<=768000 and type(meta['channels']) is int and 0<meta['channels']<=128 and text(meta['codec']),'source metadata')
    if duration is not None:check(same(meta['duration_s'],duration),'source duration')
    return meta
def validate(stage,p,profile=None,duration=None,plan=None,source_meta=None):
    check(isinstance(p,dict),'object')
    if duration is not None:check(bound(duration,.5,600),'duration')
    lim={'limitations'}
    if 'limitations' in p:check(seq(p['limitations']) and all(text(x) for x in p['limitations']),'limitations')
    if stage=='acoustic':
        check(fields(p,{'status','profile','provenance','source_audio','decoded_seconds','analysis_sample_rate','rms_linear','peak_linear','near_full_scale_fraction','pitch_class_distribution','tempo_candidate_bpm','tonal_candidates','segments','limitations','signal_quality','beat_grid_candidate'}),'acoustic fields')
        check(p['status']=='OBSERVATION_ONLY' and p['profile']=='music-acoustic-v2' and type(p['analysis_sample_rate']) is int and p['analysis_sample_rate']==SR,'acoustic profile')
        meta=p['source_audio'];prov=p['provenance'];d=p['decoded_seconds']
        validate_source_meta(meta,duration)
        if source_meta is not None:
            validate_source_meta(source_meta,duration)
            check(meta==source_meta,'source probe metadata drift')
        check(fields(prov,{'ffmpeg','librosa','numpy','scipy'}) and all(text(v) for v in prov.values()),'provenance')
        check(bound(d,.5,600) and abs(d-meta['duration_s'])<=1 and (duration is None or abs(meta['duration_s']-duration)<=1e-6),'decoded duration')
        check(bound(p['rms_linear']) and bound(p['peak_linear']) and p['peak_linear']+1e-8>=p['rms_linear'] and bound(p['near_full_scale_fraction'],0,1),'acoustic levels')
        check(p['signal_quality']==('NEAR_SILENCE' if p['rms_linear']<1e-5 else 'ANALYZED'),'signal quality')
        check(p['tempo_candidate_bpm'] is None or bound(p['tempo_candidate_bpm'],20,300),'tempo')
        check(p['pitch_class_distribution'] is None or dist(p['pitch_class_distribution']),'pitch class')
        tones=p['tonal_candidates'];check(tones is None or seq(tones) and 1<=len(tones)<=3 and all(fields(t,{'tonic_pc','mode','correlation'}) and type(t['tonic_pc']) is int and 0<=t['tonic_pc']<=11 and t['mode'] in ('major','minor') and bound(t['correlation'],-1,1) for t in tones),'tonal candidates')
        if tones is not None:check(p['pitch_class_distribution'] is not None and len({(t['tonic_pc'],t['mode']) for t in tones})==len(tones) and all(a['correlation']>=b['correlation'] for a,b in zip(tones,tones[1:])),'tonal rank')
        check(seq(p['segments']) and all(fields(w,{'start_s','end_s','spectral_centroid_hz_mean','chroma_distribution'}) and window(w,d) and bound(w['spectral_centroid_hz_mean'],0,SR/2+.001) and (w['chroma_distribution'] is None or dist(w['chroma_distribution'])) for w in p['segments']),'acoustic segments')
        check(all(a['end_s']<=b['start_s']+.0002 for a,b in zip(p['segments'],p['segments'][1:])),'segment order')
        grid=p['beat_grid_candidate'];check(fields(grid,{'tempo_bpm','times_s','meter'}) and grid['meter'] is None and (grid['tempo_bpm'] is None or bound(grid['tempo_bpm'],1e-9,1000)) and seq(grid['times_s']) and all(bound(t,0,d) and t<d for t in grid['times_s']) and all(a<b for a,b in zip(grid['times_s'],grid['times_s'][1:])) and (not grid['times_s'] or grid['tempo_bpm'] is not None),'beat grid')
        if p['signal_quality']=='ANALYZED':check(bool(p['segments']) and abs(p['segments'][0]['start_s'])<.0002 and abs(p['segments'][-1]['end_s']-d)<=.0002,'analyzed segment coverage')
        if p['signal_quality']=='NEAR_SILENCE':check(tones is None and p['pitch_class_distribution'] is None and p['tempo_candidate_bpm'] is None and not p['segments'] and grid['tempo_bpm'] is None and not grid['times_s'],'silent acoustic')
    elif stage=='production':
        check(fields(p,{'status','crest_factor','one_second_rms_p10_p90_db','stereo'},lim) and p['status']=='MEASUREMENT_PROXY','production fields')
        check(p['crest_factor'] is None or bound(p['crest_factor'],1-1e-8),'crest factor')
        check(p['one_second_rms_p10_p90_db'] is None or bound(p['one_second_rms_p10_p90_db']),'rms spread')
        s=p['stereo']
        if s is not None:
            check(fields(s,{'left_rms','right_rms','correlation','side_to_mid_energy'}) and all(bound(s[k]) for k in ('left_rms','right_rms')),'stereo levels')
            check(s['correlation'] is None or bound(s['correlation'],-1.000001,1.000001),'correlation')
            check(s['side_to_mid_energy'] is None or bound(s['side_to_mid_energy']),'stereo ratio')
    elif stage=='harmony_structure':
        common={'status','chord_windows','boundary_candidates_s','repetition_pairs'}
        if p.get('status')=='NEAR_SILENCE':
            check(fields(p,common) and all(p[k]==[] for k in common-{'status'}),'silence contradiction');return p
        check(p.get('status')=='CANDIDATE' and fields(p,common|{'embedding_kind','vector'},lim) and p['embedding_kind']=='handcrafted_mfcc_chroma_v1','harmony fields')
        for k in common-{'status'}:check(seq(p[k]),k)
        check(bool(p['chord_windows']),'non-silent chord windows')
        for w in p['chord_windows']:
            check(fields(w,{'start_s','end_s','label','similarity','margin'}) and window(w,duration+1 if duration is not None else None) and (w['label'] is None or isinstance(w['label'],str) and w['label'] in CHORD_LABELS),'chord window')
            check(bound(w['similarity'],0,1.000001) and bound(w['margin'],0,1.000001) and w['margin']<=w['similarity']+1e-8 and (w['label'] is not None)==(w['similarity']>=.65 and w['margin']>=.035),'chord scores')
        check(all(a['end_s']<=b['start_s']+.0002 for a,b in zip(p['chord_windows'],p['chord_windows'][1:])),'chord order')
        for w in p['boundary_candidates_s']:check(fields(w,{'time_s','novelty'}) and bound(w['time_s'],0,duration+1 if duration else None) and bound(w['novelty'],0,2.000001),'boundary')
        for w in p['repetition_pairs']:check(fields(w,{'start_a_s','start_b_s','similarity'}) and bound(w['start_a_s']) and bound(w['start_b_s'],0,duration+1 if duration else None) and w['start_a_s']<w['start_b_s'] and bound(w['similarity'],.95,1.000001),'repetition')
        v=p['vector'];check(seq(v) and len(v)==40 and all(num(x) for x in v) and all(x>=0 for x in v[13:26]) and bound(v[26],0,.500001) and all(bound(x,0,1.000001) for x in v[27:]),'vector')
    elif stage in ('separation','arrangement'):
        check(fields(p,{'status','stems','duration_s'} if stage=='separation' else {'status','stems'},() if stage=='separation' else lim),'stem fields')
        s=p['stems'];check(isinstance(s,dict) and set(s)==STEMS,'stem categories')
        if stage=='separation':
            check(p['status']=='ESTIMATED_STEMS' and all(isinstance(x,str) and HEX.fullmatch(x) for x in s.values()) and bound(p['duration_s'],.5,600),'stem identity/duration')
            if duration is not None:check(abs(p['duration_s']-duration)<=.5,'stem duration drift')
        else:
            check(p['status']=='ESTIMATED_STEM_ACTIVITY','arrangement status')
            for x in s.values():
                check(fields(x,{'rms','windows'}) and bound(x['rms']) and seq(x['windows']) and bool(x['windows']),'stem activity')
                check(all(fields(w,{'start_s','end_s','rms'}) and window(w,duration+1 if duration else None) and bound(w['rms']) for w in x['windows']),'stem windows')
                check(x['windows'][0]['start_s']==0 and all(a['end_s']==b['start_s'] for a,b in zip(x['windows'],x['windows'][1:])),'stem window order')
    elif stage=='vocal_pitch':
        check(fields(p,{'status','decoded_seconds','frames','note_candidates','frame_schema','windows'},lim) and p['status']=='UNVERIFIED_F0_CANDIDATE' and p['frame_schema']==['time_s','hz','rms'],'pitch fields')
        d=p['decoded_seconds'];check(bound(d,.5,600) and (duration is None or abs(d-duration)<=1),'pitch duration')
        check(seq(p['frames']) and seq(p['note_candidates']) and seq(p['windows']),'pitch arrays')
        prev=-1
        for f in p['frames']:
            check(seq(f) and len(f)==3 and bound(f[0],0,d) and f[0]<d and bound(f[1],65,1200) and bound(f[2],.005) and f[0]>prev,'pitch frame')
            prev=f[0]
        check(all(fields(n,{'midi','start_s','end_s','frames'}) and type(n['midi']) is int and type(n['frames']) is int and window(n,d) and n['frames']>=5 for n in p['note_candidates']),'note fields')
        check(all(fields(w,{'start_s','end_s','median_hz','span_semitones','samples'}) and window(w,d) and type(w['samples']) is int and w['samples']>0 and bound(w['median_hz'],65,1200) and bound(w['span_semitones']) for w in p['windows']),'pitch window fields')
        notes,windows=summarize(p['frames'],d)
        check(same(p['note_candidates'],notes) and same(p['windows'],windows),'pitch summary/source frame drift')
    elif stage.startswith('asr_'):
        backend=stage.split('_',1)[1];check(backend in ('whisper','omni'),'backend')
        required={'status','model','language','time_kind','segments'}|({'target_language'} if backend=='omni' else set())
        check(fields(p,required,{'decoder_abstention'} if backend=='whisper' else ()) and p['status']=='UNVERIFIED_SINGING_ASR_CANDIDATE','ASR fields')
        check(p['model']==('whisper-large-v3' if backend=='whisper' else 'omniASR_CTC_1B_v2') and p['time_kind']==('decoder_segment_candidate' if backend=='whisper' else 'input_chunk_only'),'model/time kind')
        import language_profile as lp
        if profile:
            lang=lp.language(profile);check(backend in profile['asr_backends'],'profile backend')
            check(p['language']==lang['whisper'] if backend=='whisper' else p['language']=='UNCONDITIONED' and p['target_language']==lang['omni'],'language/backend')
        else:
            check(p['language'] in {v[0] for v in lp.LANGUAGES.values()} if backend=='whisper' else p['language']=='UNCONDITIONED' and p['target_language'] in {v[1] for v in lp.LANGUAGES.values()},'language')
        check(seq(p['segments']),'segments');prev=0;end=0
        for s in p['segments']:
            common={'start','end','text'}
            check(fields(s,common|({'avg_logprob','no_speech_prob','compression_ratio'} if backend=='whisper' else set()),{'status'} if backend=='omni' else ()) and bound(s['start'],0,duration+1 if duration else 601) and bound(s['end'],0,duration+1 if duration else 601) and s['start']<=s['end'] and s['start']>=prev-.5 and isinstance(s['text'],str),'segment')
            if backend=='omni':
                check(s['start']>=end-1e-7 and 0<s['end']-s['start']<=20.000001,'CTC chunk time')
                if 'status' in s:check(s['status']=='SKIPPED_SHORT_OR_SILENT' and not s['text'].strip(),'silent ASR contradiction')
            else:check(num(s['avg_logprob']) and bound(s['no_speech_prob'],0,1) and bound(s['compression_ratio']),'ASR diagnostics')
            prev=s['start'];end=s['end']
        if 'decoder_abstention' in p:validate_whisper_abstention(p,duration)
    elif stage.startswith('association_'):
        check(seq(p.get('segments')) and 'syllable_alignment' in p and p['syllable_alignment'] is None,'association schema')
        if plan:check(p['status']==('DEFERRED_MISSING_CANDIDATE_INPUT' if plan['route']=='DEFERRED_MISSING_CANDIDATE_INPUT' else 'CHUNK_ASSOCIATION_ONLY'),'association route')
        if p['status']=='DEFERRED_MISSING_CANDIDATE_INPUT':
            check(fields(p,{'status','reason','segments','syllable_alignment'}) and not p['segments'] and p['reason'] in ('NO_NONEMPTY_TRANSCRIPT','NO_PITCH_CANDIDATE_FRAMES','NO_TEXT_PITCH_OVERLAP'),'deferred result')
            if plan:check(p['reason']==plan['reason'],'deferred reason')
        else:
            check(p['status']=='CHUNK_ASSOCIATION_ONLY' and fields(p,{'status','segments','syllable_alignment'},lim) and bool(p['segments']) and any(isinstance(s,dict) and type(s.get('pitch_samples')) is int and s['pitch_samples']>0 for s in p['segments']),'association requires actual overlap')
            for s in p['segments']:
                check(fields(s,{'start_s','end_s','text_codepoint_count','language_declared','pitch_samples','median_hz','span_semitones'}) and window(s,duration+1 if duration else None) and type(s['text_codepoint_count']) is int and s['text_codepoint_count']>0 and type(s['pitch_samples']) is int and s['pitch_samples']>=0,'association segment')
                if profile:check(s['language_declared']==profile['language'],'association language')
                if s['pitch_samples']:check(bound(s['median_hz'],65,1200) and bound(s['span_semitones']),'association pitch')
                else:check(s['median_hz'] is None and s['span_semitones'] is None,'association absent pitch')
    else:raise ValueError('unknown observation stage')
    return p

def validate_cross(stage,p,observations):
    # All three CPU analyzers use the same mono decode. Anti-phase stereo can
    # legitimately be silent in mono, and separated stems are NOT constrained by it.
    if 'acoustic' in observations:
        a=observations['acoustic']['payload']
        if stage=='harmony_structure':
            check((p['status']=='NEAR_SILENCE')==(a['signal_quality']=='NEAR_SILENCE') or abs(a['rms_linear']-1e-5)<1e-10,'cross-stage silence')
        if stage=='production':
            expected=a['peak_linear']/a['rms_linear'] if a['rms_linear']>1e-9 else None
            check(same(p['crest_factor'],expected),'cross-stage crest')
            check((p['stereo'] is not None)==(a['source_audio']['channels']==2),'source channels')
            if a['rms_linear']==0:check(p['one_second_rms_p10_p90_db'] is None,'silent level spread')
    validate_association_sources(stage,p,observations)

def validate_association_sources(stage,p,observations):
    """Cross-check reported chunk proxy against exact already validated source frames and text.
    No syllable alignment or actual pronunciation inference.
    """
    if not stage.startswith('association_'):return
    if p['status']=='DEFERRED_MISSING_CANDIDATE_INPUT':return
    import bisect,statistics,unicodedata
    backend=stage.split('_',1)[1]
    frames=observations['vocal_pitch']['payload']['frames']
    text=observations['asr_'+backend]['payload']['segments']
    times=[v[0] for v in frames]
    spans=[s for s in text if unicodedata.normalize('NFC',s['text']).strip() and s['end']>s['start']]
    check(len(spans)==len(p['segments']),'association source segment count')
    for s,r in zip(spans,p['segments']):
        check((s['start'],s['end'])==(r['start_s'],r['end_s']) and r['text_codepoint_count']==len(unicodedata.normalize('NFC',s['text'])),'association source span/text')
        values=[f[1] for f in frames[bisect.bisect_left(times,s['start']):bisect.bisect_left(times,s['end'])]]
        check(r['pitch_samples']==len(values),'association source frame count')
        if values:
            check(math.isclose(r['median_hz'],statistics.median(values),rel_tol=1e-9,abs_tol=1e-9),'association source median')
            check(math.isclose(r['span_semitones'],12*math.log2(max(values)/min(values)),rel_tol=1e-9,abs_tol=1e-9),'association source excursion')
