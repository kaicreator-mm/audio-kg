"""Bounded synchronous per-source feature context; private stable source only."""
import collections, hashlib, pathlib, shutil, subprocess
import numpy as np
import librosa
import acoustic
from paired_contracts import check
P=pathlib.Path
FFMPEG='bdf6aabffdba7411edff8d36c389d695257fcdf823d196020176e117612862f6'
MANIFEST='9d0228327532c440fa82b034c61cc0a7ba60f287cf3c3988f57c58914255b6fa'
def sha(p):
    with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def verify_runtime():
    s=P(acoustic.__file__).parent
    ff=P(shutil.which('ffmpeg')).resolve()
    check(sha(s/'SHA256SUMS')==MANIFEST and sha(ff)==FFMPEG,'runtime pin')
    subprocess.run(['sha256sum','-c','SHA256SUMS'],cwd=s,check=True,stdout=subprocess.DEVNULL,timeout=30)
    return ff
class Context:
    """One exact path/recipe. Read-only arrays; no persistent cache or concurrency."""
    def __init__(self,path,expected,ff,max_seconds=120):
        check(type(max_seconds) is int and 1<=max_seconds<=120,'research duration bound')
        self.path=P(path);self.ff=P(ff);self.expected=expected
        check(self.path.is_file() and not self.path.is_symlink() and 0<self.path.stat().st_size<=64*1024**2 and sha(self.path)==expected,'source pin')
        check(sha(self.ff)==FFMPEG,'decoder pin')
        self.meta=acoustic.probe(self.path)
        check(self.meta['duration_s']<=max_seconds,'duration bound')
        self.ffmpeg_version=acoustic.command([str(self.ff),'-version']).decode().splitlines()[0]
        self.counts=collections.Counter();self._cache={};self._bytes=0;self.budget=96*1024**2
        self.y=self._retain('pcm',acoustic.decode(self.path));self.counts['mono_decode']+=1
        check(len(self.y)<=max_seconds*acoustic.SR,'decoded duration bound')
    def _retain(self,k,v):
        # Arrays backed by immutable bytes, not just a writeable flag.
        check(isinstance(v,np.ndarray) and np.isfinite(v).all(),'finite array')
        check(self._bytes+v.nbytes<=self.budget,'retained feature budget')
        # Preserve C/F layout: floating-point reduction order can differ.
        order='F' if v.flags.f_contiguous and not v.flags.c_contiguous else 'C'
        check(v.flags.f_contiguous or v.flags.c_contiguous,'unsupported feature layout')
        a=np.frombuffer(v.tobytes(order=order),dtype=v.dtype).reshape(v.shape,order=order)
        self._bytes+=a.nbytes;self._cache[k]=a;return a
    def spectrum(self):
        if 'spectrum' not in self._cache:
            s=self._retain('spectrum',np.abs(librosa.stft(self.y,n_fft=2048,hop_length=512)))
            self._retain('chroma',librosa.feature.chroma_stft(S=s**2,sr=acoustic.SR,hop_length=512))
            self.counts['explicit_stft']+=1;self.counts['chroma']+=1
        return self._cache['spectrum'],self._cache['chroma']
    def onset(self):
        if 'onset' not in self._cache:
            self._retain('onset',librosa.onset.onset_strength(y=self.y,sr=acoustic.SR,hop_length=512));self.counts['onset']+=1
        return self._cache['onset']
    def centroid(self):
        if 'centroid' not in self._cache:
            s,_=self.spectrum()
            self._retain('centroid',librosa.feature.spectral_centroid(S=s,sr=acoustic.SR)[0]);self.counts['centroid']+=1
        return self._cache['centroid']
    def stereo(self):
        check(self.meta['channels']==2,'stereo applicability')
        self.counts['stereo_decode']+=1
        return acoustic.command([str(self.ff),'-v','error','-nostdin','-i',str(self.path),'-map','0:a:0','-t','600','-ac','2','-ar',str(acoustic.SR),'-f','f32le','-'],120)
    def finish(self):
        check(sha(self.path)==self.expected and sha(self.ff)==FFMPEG,'source/tool drift')
        return {'counts':dict(self.counts),'retained_array_bytes':self._bytes,'retained_budget_bytes':self.budget}
