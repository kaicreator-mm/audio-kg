"""Bounded measurement candidates, not established musical facts."""
import math
import re
import unicodedata
import numpy as np
import librosa
from acoustic import decode, measure, command, probe, SR
from knowledge_consumption.pitch_summary import summarize

HOP=512
from knowledge_consumption.observation import CHORD_NAMES as NAMES

def basic(path):
    out=measure(path); y=decode(path);dur=len(y)/SR
    # Grid candidate from audio; not annotated meter or downbeat sequence.
    if out['signal_quality']=='NEAR_SILENCE':
        out['beat_grid_candidate']={'tempo_bpm':None,'times_s':[],'meter':None};return out
    onset=librosa.onset.onset_strength(y=y,sr=SR,hop_length=HOP)
    tempo,beats=librosa.beat.beat_track(onset_envelope=onset,sr=SR,hop_length=HOP)
    bpm=float(np.asarray(tempo).reshape(-1)[0]); times=librosa.frames_to_time(beats,sr=SR,hop_length=HOP)
    out['beat_grid_candidate']={'tempo_bpm':bpm if math.isfinite(bpm) and bpm>0 else None,'times_s':[float(v) for v in times if 0<=v<dur],'meter':None}
    out['status']='OBSERVATION_ONLY'
    return out

def production(path):
    """Stereo/mono level proxies; not LUFS, mastering diagnosis, or quality score."""
    meta=probe(path); y=decode(path)
    rms=float(np.sqrt(np.mean(y.astype(np.float64)**2)));peak=float(np.max(np.abs(y)))
    blocks=[float(np.sqrt(np.mean(y[i:i+SR].astype(np.float64)**2))) for i in range(0,len(y),SR)]; positive=[v for v in blocks if v>1e-6]
    stereo=None
    if meta['channels']==2:
        raw=command(['ffmpeg','-v','error','-nostdin','-i',str(path),'-map','0:a:0','-t','600','-ac','2','-ar',str(SR),'-f','f32le','-'],120)
        a=np.frombuffer(raw,dtype='<f4').reshape(-1,2).astype(np.float64)
        if len(a)==0 or not np.isfinite(a).all():raise ValueError('bad stereo audio')
        L,R=a.T;mid=(L+R)/2;side=(L-R)/2
        energy=lambda v:float(np.mean(v*v))
        stereo={'correlation':float(np.corrcoef(L,R)[0,1]) if L.std()>1e-8 and R.std()>1e-8 else None,'side_to_mid_energy':energy(side)/energy(mid) if energy(mid)>1e-12 else None,'left_rms':math.sqrt(energy(L)),'right_rms':math.sqrt(energy(R))}
    return {'status':'MEASUREMENT_PROXY','crest_factor':peak/rms if rms>1e-9 else None,'one_second_rms_p10_p90_db':float(20*np.log10(np.quantile(positive,.9)/np.quantile(positive,.1))) if positive else None,'stereo':stereo,'limitations':['RMS and crest proxies, not integrated loudness or mastering quality','stereo only for exactly two source channels','dynamic proxy excludes near-silent blocks']}


def harmonic_structure(path):
    y=decode(path); dur=len(y)/SR
    hop=HOP
    if np.sqrt(np.mean(y*y))<1e-5:
        return {'chord_windows':[],'boundary_candidates_s':[],'repetition_pairs':[],'status':'NEAR_SILENCE'}
    S=np.abs(librosa.stft(y,n_fft=2048,hop_length=hop))
    c=librosa.feature.chroma_stft(S=S**2,sr=SR,hop_length=hop)
    # Major/minor triad templates, no forced key or non-Western scale inference.
    templates=[]; labels=[]
    for root in range(12):
        for name,third in [('maj',4),('min',3)]:
            v=np.zeros(12);v[[root,(root+third)%12,(root+7)%12]]=1
            templates.append(v/np.linalg.norm(v));labels.append(NAMES[root]+':'+name)
    T=np.array(templates); windows=[]; block=max(1,round(2*SR/hop))
    for i in range(0,c.shape[1],block):
        end=min(i+block,c.shape[1]);t0=i*hop/SR;t1=min(end*hop/SR,dur)
        if t1<=t0:continue
        v=c[:,i:end].mean(axis=1);norm=float(np.linalg.norm(v));score=T@v/norm if norm>1e-8 else np.zeros(24)
        idx=np.argsort(score)[-2:][::-1];margin=float(score[idx[0]]-score[idx[1]])
        windows.append({'start_s':t0,'end_s':t1,'label':labels[idx[0]] if score[idx[0]]>=.65 and margin>=.035 else None,'similarity':float(score[idx[0]]),'margin':margin})
    # Fixed 4-s summaries, adjacent novelty and non-adjacent recurrence candidates.
    b=max(1,round(4*SR/hop));seq=[];times=[]
    for i in range(0,c.shape[1],b):
        if i*hop/SR>=dur:break
        v=c[:,i:i+b].mean(axis=1);seq.append(v/max(float(np.linalg.norm(v)),1e-8));times.append(i*hop/SR)
    A=np.asarray(seq); boundaries=[]; pairs=[]
    if len(A)>2:
        novelty=1-np.sum(A[1:]*A[:-1],axis=1); threshold=max(.15,float(np.quantile(novelty,.8)))
        boundaries=[{'time_s':times[i+1],'novelty':float(v)} for i,v in enumerate(novelty) if v>=threshold]
        sim=A@A.T
        for i in range(len(A)):
            for j in range(i+3,len(A)):
                if sim[i,j]>=.95:pairs.append({'start_a_s':times[i],'start_b_s':times[j],'similarity':float(sim[i,j])})
        pairs=sorted(pairs,key=lambda x:-x['similarity'])[:40]
    # Fixed-length summary for corpus clustering. No inferred genre/section name.
    centroid=librosa.feature.spectral_centroid(S=S,sr=SR)[0];zcr=librosa.feature.zero_crossing_rate(y)[0]
    mfcc=librosa.feature.mfcc(y=y,sr=SR,n_mfcc=13)
    vec=np.r_[mfcc.mean(axis=1),mfcc.std(axis=1),centroid.mean()/SR,zcr.mean(),c.mean(axis=1)]
    return {'status':'CANDIDATE','chord_windows':windows,'boundary_candidates_s':boundaries,'repetition_pairs':pairs,'embedding_kind':'handcrafted_mfcc_chroma_v1','vector':vec.tolist(),'limitations':['2s triad similarity, not harmonic transcription','4s novelty/recurrence, not labeled verse/chorus','Western 12-TET templates; Myanmar modal patterns may not fit','handcrafted descriptor, not neural embedding']}

def pitch(path):
    y=decode(path);dur=len(y)/SR; result=[]
    # Independent <=20-s chunks limit memory and runtime. YIN is not a voiced detector.
    n=20*SR
    for i in range(0,len(y),n):
        x=y[i:i+n]
        if len(x)<2048:continue
        hz=librosa.yin(x,fmin=65,fmax=1200,sr=SR,frame_length=2048,hop_length=HOP,center=False)
        rms=librosa.feature.rms(y=x,frame_length=2048,hop_length=HOP,center=False)[0]
        # RMS gating suppresses silence only; it does NOT identify voiced/unvoiced reliably.
        for j,(f,e) in enumerate(zip(hz,rms)):
            t=(i+j*HOP+1024)/SR
            # YIN interpolation can exceed requested search bounds on real audio.
            # Abstain rather than clip/fabricate a boundary pitch or weaken the validator.
            if not (math.isfinite(float(f)) and math.isfinite(float(e)) and 65<=f<=1200 and e>=.005 and 0<=t<dur):continue
            frame=[round(t,4),round(float(f),3),round(float(e),5)]
            if not (0<=frame[0]<dur and 65<=frame[1]<=1200 and frame[2]>=.005):continue
            result.append(frame)
    notes,windows=summarize(result,dur)
    return {'status':'UNVERIFIED_F0_CANDIDATE','decoded_seconds':dur,'note_candidates':notes,'frame_schema' :['time_s','hz','rms'],'frames':result,'windows':windows,'limitations':['YIN on estimated vocal stem; energy gate not voiced probability','quantized semitone runs are candidates only, no verified notes/vibrato/technique','chunk edge and octave errors possible','out-of-contract YIN interpolation frames omitted, not clipped']}

def arrangement(stems):
    results={}
    for name,path in stems.items():
        y=decode(path);rms=float(np.sqrt(np.mean(y.astype(np.float64)**2)));out=[]
        for i in range(0,len(y),4*SR):
            x=y[i:i+4*SR];out.append({'start_s':i/SR,'end_s':(i+len(x))/SR,'rms':float(np.sqrt(np.mean(x.astype(np.float64)**2)))})
        results[name]={'rms':rms,'windows':out}
    return {'status':'ESTIMATED_STEM_ACTIVITY','stems':results,'limitations':['estimated source categories, not exact instruments','relative stem energy not calibrated mix loudness','no singer identity or performance-quality inference']}

def link_text_pitch(transcript,p,language='my'):
    """Link chunk spans to pitch observations, never invent syllable timing."""
    output=[];frames=p['frames'];times=np.array([f[0] for f in frames]);hz=np.array([f[1] for f in frames]);
    for s in transcript['segments']:
        text=unicodedata.normalize('NFC',s['text']); a,b=s['start'],s['end']
        if not text.strip() or b<=a:continue
        mask=(times>=a)&(times<b);vals=hz[mask];
        output.append({'start_s':a,'end_s':b,'text_codepoint_count':len(text),'language_declared':language,'pitch_samples':len(vals),'median_hz':float(np.median(vals)) if len(vals) else None,'span_semitones':float(12*np.log2(vals.max()/vals.min())) if len(vals) else None})
    return {'status':'CHUNK_ASSOCIATION_ONLY','segments':output,'syllable_alignment':None,'limitations':['ASR chunk span is not word/phoneme alignment','no language-specific syllable, tone, rhyme or prosodic claim without verified reference/alignment']}
