"""Stage-specific candidate validation, used at new write, reuse and replay.
Not a musical correctness or authorization verifier.
"""
import math,re
HEX=re.compile(r'[a-f0-9]{64}')
def num(x):return type(x) in (int,float) and math.isfinite(x)
def check(x,msg):
    if not x:raise ValueError('observation '+msg)
def bound(x,lo=0,hi=None):return num(x) and x>=lo and (hi is None or x<=hi)
def seq(x):return isinstance(x,list)
def window(x,duration=None):
    return isinstance(x,dict) and bound(x.get('start_s')) and bound(x.get('end_s')) and x['start_s']<x['end_s'] and (duration is None or x['end_s']<=duration+1)

FIELDS={
 'acoustic':{'status','profile','provenance','source_audio','decoded_seconds','analysis_sample_rate','rms_linear','peak_linear','near_full_scale_fraction','pitch_class_distribution','tempo_candidate_bpm','tonal_candidates','segments','limitations','signal_quality','beat_grid_candidate'},
 'production':{'status','crest_factor','one_second_rms_p10_p90_db','stereo','limitations'},
 'harmony_structure':{'status','chord_windows','boundary_candidates_s','repetition_pairs','embedding_kind','vector','limitations'},
 'separation':{'status','stems','duration_s'},
 'arrangement':{'status','stems','limitations'},
 'vocal_pitch':{'status','note_candidates','frame_schema','frames','windows','limitations'},
 'asr':{'status','model','language','target_language','time_kind','segments'},
 'association':{'status','reason','segments','syllable_alignment','limitations'}
}
def validate(stage,p,profile=None,duration=None,plan=None):
    kind='asr' if stage.startswith('asr_') else 'association' if stage.startswith('association_') else stage
    check(set(p)<=FIELDS[kind],'unknown field')
    if 'limitations' in p:check(seq(p['limitations']) and all(isinstance(x,str) for x in p['limitations']),'limitations')
    if stage=='acoustic':
        check(bound(p.get('rms_linear')) and bound(p.get('peak_linear')) and bound(p.get('decoded_seconds'),0,600.1) and p['decoded_seconds']>0,'acoustic levels/duration')
        check(p['peak_linear']+1e-8>=p['rms_linear'],'acoustic peak/rms')
        if duration is not None:check(abs(p['decoded_seconds']-duration)<=1,'decoded duration')
        if p.get('signal_quality')=='NEAR_SILENCE':check(p['rms_linear']<1e-5 and p.get('tonal_candidates') is None and p.get('pitch_class_distribution') is None and not p.get('segments'),'silent acoustic')
        if p.get('pitch_class_distribution') is not None:check(seq(p['pitch_class_distribution']) and len(p['pitch_class_distribution'])==12 and all(bound(x,0,1) for x in p['pitch_class_distribution']) and abs(sum(p['pitch_class_distribution'])-1)<1e-4,'pitch class')
        if 'segments' in p:check(seq(p['segments']) and all(window(x,duration) and bound(x.get('spectral_centroid_hz_mean')) for x in p['segments']),'acoustic segments')
        if 'near_full_scale_fraction' in p:check(bound(p['near_full_scale_fraction'],0,1),'full scale fraction')
    elif stage=='production':
        check(all(k in p for k in ('crest_factor','one_second_rms_p10_p90_db','stereo')),'production fields')
        check(p['crest_factor'] is None or bound(p['crest_factor'],1-1e-8),'crest factor')
        check(p['one_second_rms_p10_p90_db'] is None or bound(p['one_second_rms_p10_p90_db']),'rms spread')
        s=p['stereo']
        if s is not None:
            check(isinstance(s,dict) and all(bound(s.get(k)) for k in ('left_rms','right_rms')),'stereo levels')
            check(s.get('correlation') is None or bound(s['correlation'],-1.000001,1.000001),'correlation')
            check(s.get('side_to_mid_energy') is None or bound(s['side_to_mid_energy']),'stereo ratio')
    elif stage=='harmony_structure':
        for k in ('chord_windows','boundary_candidates_s','repetition_pairs'):check(seq(p.get(k)),k)
        if p['status']=='NEAR_SILENCE':check(not any(p[k] for k in ('chord_windows','boundary_candidates_s','repetition_pairs')),'silence contradiction')
        for w in p['chord_windows']:
            check(window(w,duration) and 'label' in w and (w['label'] is None or isinstance(w['label'],str) and re.fullmatch(r'[A-G]#?:(maj|min)',w['label'])),'chord window')
            check(bound(w.get('similarity'),0,1.000001) and bound(w.get('margin'),0,1.000001),'chord scores')
        for w in p['boundary_candidates_s']:check(isinstance(w,dict) and bound(w.get('time_s'),0,duration+1 if duration else None) and bound(w.get('novelty'),0,2.000001),'boundary')
        for w in p['repetition_pairs']:check(isinstance(w,dict) and bound(w.get('start_a_s')) and bound(w.get('start_b_s'),0,duration+1 if duration else None) and w['start_a_s']<w['start_b_s'] and bound(w.get('similarity'),0,1.000001),'repetition')
        if p['status']=='CANDIDATE':check(seq(p.get('vector')) and len(p['vector'])==40 and all(num(x) for x in p['vector']),'vector')
    elif stage in ('separation','arrangement'):
        s=p.get('stems');check(isinstance(s,dict) and set(s)=={'vocals','bass','drums','other'},'stem categories')
        if stage=='separation':
            check(all(isinstance(x,str) and HEX.fullmatch(x) for x in s.values()) and bound(p.get('duration_s'),0,601) and p['duration_s']>0,'stem identity/duration')
            if duration is not None:check(abs(p['duration_s']-duration)<=.5,'stem duration drift')
        else:
            for x in s.values():
                check(isinstance(x,dict) and bound(x.get('rms')) and seq(x.get('windows')),'stem activity')
                check(all(window(w,duration) and bound(w.get('rms')) for w in x['windows']),'stem windows')
    elif stage=='vocal_pitch':
        check(seq(p.get('frames')) and seq(p.get('note_candidates')) and seq(p.get('windows')),'pitch arrays')
        prev=-1
        for f in p['frames']:
            check(seq(f) and len(f)==3 and bound(f[0],0,duration+1 if duration else None) and bound(f[1],65,1200) and bound(f[2],.005) and f[0]>prev,'pitch frame')
            prev=f[0]
        for n in p['note_candidates']:check(window(n,duration) and type(n.get('midi')) is int and 0<=n['midi']<=127 and type(n.get('frames')) is int and n['frames']>=5 and p['frames'],'note candidate')
        for w in p['windows']:check(window(w,duration) and bound(w.get('median_hz'),65,1200) and bound(w.get('span_semitones')) and type(w.get('samples')) is int and w['samples']>0 and p['frames'],'pitch window')
    elif stage.startswith('asr_'):
        backend=stage.split('_',1)[1];check(backend in ('whisper','omni'),'backend')
        check(p.get('model')==('whisper-large-v3' if backend=='whisper' else 'omniASR_CTC_1B_v2'),'model')
        if profile:
            import language_profile as lp
            lang=lp.language(profile)
            check(backend in profile['asr_backends'],'profile backend')
            check(p.get('language')==lang['whisper'] if backend=='whisper' else p.get('language')=='UNCONDITIONED' and p.get('target_language')==lang['omni'],'language/backend')
        check(seq(p.get('segments')),'segments')
        prev=0
        for s in p['segments']:
            check(isinstance(s,dict) and bound(s.get('start'),0,duration+1 if duration else None) and bound(s.get('end'),0,duration+1 if duration else None) and s['start']<=s['end'] and s['start']>=prev-.5 and isinstance(s.get('text'),str),'segment')
            if s.get('status')=='SKIPPED_SHORT_OR_SILENT':check(backend=='omni' and not s['text'].strip(),'silent ASR contradiction')
            if backend=='whisper':check(num(s.get('avg_logprob')) and bound(s.get('no_speech_prob'),0,1) and bound(s.get('compression_ratio')),'ASR diagnostics')
            prev=s['start']
    elif stage.startswith('association_'):
        check(seq(p.get('segments')) and 'syllable_alignment' in p and p['syllable_alignment'] is None,'association schema')
        if plan:check(p['status']==('DEFERRED_MISSING_CANDIDATE_INPUT' if plan['route']=='DEFERRED_MISSING_CANDIDATE_INPUT' else 'CHUNK_ASSOCIATION_ONLY'),'association route')
        if p['status']=='DEFERRED_MISSING_CANDIDATE_INPUT':
            check(not p['segments'] and p.get('reason') in ('NO_NONEMPTY_TRANSCRIPT','NO_PITCH_CANDIDATE_FRAMES','NO_TEXT_PITCH_OVERLAP'),'deferred result')
            if plan:check(p['reason']==plan['reason'],'deferred reason')
        else:
            check(bool(p['segments']) and any(isinstance(s,dict) and type(s.get('pitch_samples')) is int and s['pitch_samples']>0 for s in p['segments']),'association requires actual overlap')
            for s in p['segments']:
                check(window(s,duration) and type(s.get('text_codepoint_count')) is int and s['text_codepoint_count']>=0 and type(s.get('pitch_samples')) is int and s['pitch_samples']>=0,'association segment')
                if profile:check(s.get('language_declared')==profile['language'],'association language')
                if s['pitch_samples']:check(bound(s.get('median_hz'),65,1200) and bound(s.get('span_semitones')),'association pitch')
                else:check(s.get('median_hz') is None and s.get('span_semitones') is None,'association absent pitch')
    return p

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
