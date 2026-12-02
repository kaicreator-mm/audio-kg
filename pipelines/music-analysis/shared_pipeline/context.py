"""Per-source snapshot, bounded decode and one shared feature context.

One exact source -> one immutable private snapshot -> one mono decode -> one
STFT/chroma/onset/centroid. The independent stereo decode is kept (production
stereo proxies need it) and only runs for exactly two source channels.
Arrays handed to consumers are backed by immutable bytes and keep the C/F
layout the producer's functions see; nothing is shared across sources.
"""
import collections,hashlib,json,os,pathlib,signal,stat,subprocess,threading
import numpy as np
import librosa
from .bounded_input import SourceSnapshot, run_decoder, probe_audio, decode_pcm
from .contracts import SR,HOP,N_FFT,MIN_SECONDS,RECIPE,STANDARD_DURATION,duration_profile,Reject,check,sha_file,valid_hash,finite
P=pathlib.Path
CHUNK=1<<20
MODES={'mono':'mono','stereo':'stereo'}

class DecodeContext:
    """Exact stream/rate/channel recipe, one mono PCM decode, lazy stereo.
    The duration profile sets the decode bound and retained-array budget; the
    computations are whole-track at every duration."""
    def __init__(self,snapshot,runtime,recipe=RECIPE,duration=STANDARD_DURATION):
        self.snapshot=snapshot;self.runtime=runtime;self.recipe=recipe;d=duration_profile(duration);self.duration=d
        self.meta,self.stream_exact=probe_audio(self.snapshot,runtime.ffprobe)
        seconds=self.meta['duration_s']
        check(finite(seconds) and MIN_SECONDS<=seconds<=d['max_seconds'],'DURATION_OUT_OF_SCOPE',{'duration_s':seconds,'bound_s':d['max_seconds']})
        self.counts=collections.Counter();self.retained_bytes=0;self.budget=d['retained_budget_bytes']
        self.max_buffered_bytes=0;self._y=None;self._stereo=None
    def _decode(self,mode):
        raw=decode_pcm(self.snapshot,self.runtime.ffmpeg,self.meta,self.stream_exact,mode,self.recipe,self.duration['max_seconds'])
        self.max_buffered_bytes=max(self.max_buffered_bytes,len(raw));self.counts['ffmpeg_'+mode]+=1
        return raw
    def _retain(self,key,arr):
        check(isinstance(arr,np.ndarray) and np.isfinite(arr).all(),'NONFINITE_FEATURE',key)
        check(self.retained_bytes+arr.nbytes<=self.budget,'RETAINED_BUDGET_EXCEEDED',{'key':key,'retained':self.retained_bytes,'needed':arr.nbytes,'budget':self.budget})
        # Keep C/F layout: floating-point reduction order depends on it.
        order='F' if arr.flags.f_contiguous and not arr.flags.c_contiguous else 'C'
        check(arr.flags.f_contiguous or arr.flags.c_contiguous,'UNSUPPORTED_LAYOUT',key)
        frozen=np.frombuffer(arr.tobytes(order=order),dtype=arr.dtype).reshape(arr.shape,order=order)
        check(not frozen.flags.writeable and frozen.tobytes(order=order)==arr.tobytes(order=order),'IMMUTABILITY_FAILED',key)
        self.retained_bytes+=frozen.nbytes;return frozen
    def mono(self):
        if self._y is None:
            raw=self._decode('mono');y=np.frombuffer(raw,dtype='<f4');n=len(y);cap=self.duration["max_seconds"]*SR
            check(n>=SR//2,'DECODED_TOO_SHORT',n)
            check(n<=cap,'DECODED_DURATION_EXCEEDED',n)
            check(np.isfinite(y).all(),'NONFINITE_DECODE')
            self._y=self._retain('pcm',y);self.counts['mono_decode']+=1
        return self._y
    def stereo(self):
        check(self.meta['channels']==2,'STEREO_NOT_APPLICABLE',self.meta['channels'])
        if self._stereo is None:
            n=len(self.mono());raw=self._decode('stereo');a=np.frombuffer(raw,dtype='<f4')
            check(len(a)==2*n and n<=self.duration["max_seconds"]*SR,'STEREO_FRAME_MISMATCH')
            check(len(a)>0 and len(a)%2==0 and np.isfinite(a).all(),'BAD_STEREO_AUDIO',len(a))
            check(self.retained_bytes+len(raw)<=self.budget,'RETAINED_BUDGET_EXCEEDED',{'key':'stereo_pcm','needed':len(raw),'budget':self.budget})
            self.retained_bytes+=len(raw);self._stereo=raw;self.counts['stereo_decode']+=1
        return self._stereo
    def finish(self):
        """Snapshot and decoder executables re-verified after every consumer is done."""
        self.snapshot.verify()
        check(sha_file(self.runtime.ffmpeg)==self.runtime.manifest['ffmpeg']['sha256'] and sha_file(self.runtime.ffprobe)==self.runtime.manifest['ffprobe']['sha256'],'DECODER_DRIFT')

class SharedFeatureContext:
    """One per-source feature set; consumers get read-only arrays. Everything is
    lazy: a replayed track (all stages REUSED) performs no decode at all."""
    def __init__(self,decode):
        self.decode=decode;self.meta=decode.meta;self.ffmpeg_version=decode.runtime.ffmpeg_version
        self.counts=collections.Counter();self._cache={}
    @property
    def y(self):return self.decode.mono()
    @property
    def retained_bytes(self):return self.decode.retained_bytes
    @property
    def budget(self):return self.decode.budget
    def spectrum(self):
        """|STFT| and its chroma, computed once per source (the producer computes them twice)."""
        if 'spectrum' not in self._cache:
            s=self.decode._retain('spectrum',np.abs(librosa.stft(self.y,n_fft=N_FFT,hop_length=HOP)))
            c=self.decode._retain('chroma',librosa.feature.chroma_stft(S=s**2,sr=SR,hop_length=HOP))
            self._cache['spectrum'],self._cache['chroma']=s,c
            self.counts['explicit_stft']+=1;self.counts['chroma']+=1
        return self._cache['spectrum'],self._cache['chroma']
    def onset(self):
        if 'onset' not in self._cache:
            self._cache['onset']=self.decode._retain('onset',librosa.onset.onset_strength(y=self.y,sr=SR,hop_length=HOP));self.counts['onset']+=1
        return self._cache['onset']
    def centroid(self):
        if 'centroid' not in self._cache:
            s,_=self.spectrum();self._cache['centroid']=self.decode._retain('centroid',librosa.feature.spectral_centroid(S=s,sr=SR)[0]);self.counts['centroid']+=1
        return self._cache['centroid']
