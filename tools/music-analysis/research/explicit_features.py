"""Research-only explicit input variants of pinned acoustic/features functions.
Copied equations from accepted producer; only decode/feature access refactored.
No production import substitution or observation writes.
"""
import math, importlib.metadata
import numpy as np
import librosa
from acoustic import PROFILE, SR
from knowledge_consumption.observation import CHORD_NAMES as NAMES
HOP=512

def measure(ctx):
    import numpy as np
    import librosa
    meta = ctx.meta
    y = ctx.y
    seconds = len(y)/SR
    rms = float(np.sqrt(np.mean(y.astype(np.float64)**2)))
    peak = float(np.max(np.abs(y)))
    out = {'profile':PROFILE,'provenance':{'ffmpeg':ctx.ffmpeg_version, 'librosa':importlib.metadata.version('librosa'),'numpy':importlib.metadata.version('numpy'),'scipy':importlib.metadata.version('scipy')},'source_audio':meta,'decoded_seconds':seconds,'analysis_sample_rate':SR,'rms_linear':rms,'peak_linear':peak,'near_full_scale_fraction':float(np.mean(np.abs(y)>=.999)),'status':'OBSERVATION_ONLY','pitch_class_distribution':None,'tempo_candidate_bpm':None,'tonal_candidates':None,'segments':[], 'limitations':['mono downmix; no stereo or mix/master inference','mixed audio; no reliable vocal melody or lyrics','tempo/key estimates are candidates, not facts','no cultural or genre inference from a single file']}
    if rms < 1e-5:
        out['signal_quality']='NEAR_SILENCE'; return out
    hop=512
    S, chroma = ctx.spectrum()
    mean=chroma.mean(axis=1); total=float(mean.sum())
    if total>0:
        dist=mean/total
        out['pitch_class_distribution']=[round(float(v),7) for v in dist]
        # Profile correlation is a ranking only; western 12-TET approximation.
        major=np.array([6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88]); minor=np.array([6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17])
        labels=[]
        if np.std(dist)>1e-9:
            for mode,prof in [('major',major),('minor',minor)]:
                for k in range(12):
                    labels.append({'tonic_pc':k,'mode':mode,'correlation':round(float(np.corrcoef(dist,np.roll(prof,k))[0,1]),6)})
            out['tonal_candidates']=sorted(labels,key=lambda v:v['correlation'],reverse=True)[:3]
    onset=ctx.onset()
    if seconds>=8 and float(np.std(onset))>1e-4:
        bpm=float(np.asarray(librosa.feature.tempo(onset_envelope=onset,sr=SR,hop_length=hop)).reshape(-1)[0])
        if math.isfinite(bpm) and 20<=bpm<=300:
            out['tempo_candidate_bpm']=bpm
    centroid=ctx.centroid()
    frames_per_seg=round(8*SR/hop)
    for start in range(0,S.shape[1],frames_per_seg):
        stop=min(start+frames_per_seg,S.shape[1]); t0=start*hop/SR; t1=min(seconds,stop*hop/SR)
        if t1<=t0: continue
        vals=chroma[:,start:stop].mean(axis=1); total=float(vals.sum())
        out['segments'].append({'start_s':round(t0,4),'end_s':round(t1,4),'spectral_centroid_hz_mean':round(float(centroid[start:stop].mean()),4),'chroma_distribution':[round(float(v/total),7) for v in vals] if total>0 else None})
    out['signal_quality']='ANALYZED'; return out


def basic(ctx):
    out=measure(ctx); y=ctx.y;dur=len(y)/SR
    # Grid candidate from audio; not annotated meter or downbeat sequence.
    if out['signal_quality']=='NEAR_SILENCE':
        out['beat_grid_candidate']={'tempo_bpm':None,'times_s':[],'meter':None};return out
    onset=ctx.onset()
    tempo,beats=librosa.beat.beat_track(onset_envelope=onset,sr=SR,hop_length=HOP)
    bpm=float(np.asarray(tempo).reshape(-1)[0]); times=librosa.frames_to_time(beats,sr=SR,hop_length=HOP)
    out['beat_grid_candidate']={'tempo_bpm':bpm if math.isfinite(bpm) and bpm>0 else None,'times_s':[float(v) for v in times if 0<=v<dur],'meter':None}
    out['status']='OBSERVATION_ONLY'
    return out

def production(ctx):
    """Stereo/mono level proxies; not LUFS, mastering diagnosis, or quality score."""
    meta=ctx.meta; y=ctx.y
    rms=float(np.sqrt(np.mean(y.astype(np.float64)**2)));peak=float(np.max(np.abs(y)))
    blocks=[float(np.sqrt(np.mean(y[i:i+SR].astype(np.float64)**2))) for i in range(0,len(y),SR)]; positive=[v for v in blocks if v>1e-6]
    stereo=None
    if meta['channels']==2:
        raw=ctx.stereo()
        a=np.frombuffer(raw,dtype='<f4').reshape(-1,2).astype(np.float64)
        if len(a)==0 or not np.isfinite(a).all():raise ValueError('bad stereo audio')
        L,R=a.T;mid=(L+R)/2;side=(L-R)/2
        energy=lambda v:float(np.mean(v*v))
        stereo={'correlation':float(np.corrcoef(L,R)[0,1]) if L.std()>1e-8 and R.std()>1e-8 else None,'side_to_mid_energy':energy(side)/energy(mid) if energy(mid)>1e-12 else None,'left_rms':math.sqrt(energy(L)),'right_rms':math.sqrt(energy(R))}
    return {'status':'MEASUREMENT_PROXY','crest_factor':peak/rms if rms>1e-9 else None,'one_second_rms_p10_p90_db':float(20*np.log10(np.quantile(positive,.9)/np.quantile(positive,.1))) if positive else None,'stereo':stereo,'limitations':['RMS and crest proxies, not integrated loudness or mastering quality','stereo only for exactly two source channels','dynamic proxy excludes near-silent blocks']}


def harmonic_structure(ctx):
    y=ctx.y; dur=len(y)/SR
    hop=HOP
    if np.sqrt(np.mean(y*y))<1e-5:
        return {'chord_windows':[],'boundary_candidates_s':[],'repetition_pairs':[],'status':'NEAR_SILENCE'}
    S,c=ctx.spectrum()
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
    centroid=ctx.centroid();zcr=librosa.feature.zero_crossing_rate(y)[0]
    mfcc=librosa.feature.mfcc(y=y,sr=SR,n_mfcc=13)
    vec=np.r_[mfcc.mean(axis=1),mfcc.std(axis=1),centroid.mean()/SR,zcr.mean(),c.mean(axis=1)]
    return {'status':'CANDIDATE','chord_windows':windows,'boundary_candidates_s':boundaries,'repetition_pairs':pairs,'embedding_kind':'handcrafted_mfcc_chroma_v1','vector':vec.tolist(),'limitations':['2s triad similarity, not harmonic transcription','4s novelty/recurrence, not labeled verse/chorus','Western 12-TET templates; Myanmar modal patterns may not fit','handcrafted descriptor, not neural embedding']}
