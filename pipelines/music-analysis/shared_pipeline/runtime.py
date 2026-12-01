"""Runtime manifest: the exact bytes a run depends on, bound before and after.

Covers the pinned producer (SHA256SUMS and every file it lists), the candidate's
own sources, the interpreter, the CPU packages (version + installed RECORD) and
the FFmpeg/FFprobe executables. ``Runtime.verify`` rebuilds the manifest at the
end of a track; any difference is drift and blocks completion.
"""
import importlib.metadata as md,pathlib,shutil,subprocess,sys
from .contracts import Reject,digest,sha_file
P=pathlib.Path
PACKAGES=('numpy','scipy','librosa','soundfile','numba','llvmlite')   # same set the producer binds
PINS=('producer_sha256sums','ffmpeg_sha256','ffprobe_sha256')
def _version(exe):
    try:return subprocess.run([str(exe),'-version'],check=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30).stdout.decode().splitlines()[0]
    except Exception as e:raise Reject('DECODER_VERSION_FAILED',type(e).__name__) from e
def candidate_code(package_dir=P(__file__).resolve().parent):
    """Digest of every candidate source file (sorted relative path -> sha256)."""
    return digest({p.name:sha_file(p) for p in sorted(package_dir.glob('*.py'))})
class Runtime:
    def __init__(self,pipeline_dir,expected=None):
        self.pipeline_dir=P(pipeline_dir).resolve();self.expected=dict(expected or {})
        for name in ('language_profile','knowledge_consumption.runtime','knowledge_consumption.integrity','knowledge_consumption.observation'):
            module=sys.modules.get(name)
            if module is not None:
                location=P(module.__file__).resolve()
                required=self.pipeline_dir.joinpath(*name.split('.')).with_suffix('.py').resolve()
                if location!=required:raise Reject('PRODUCER_IMPORT_PATH_MISMATCH',name)
        unknown=set(self.expected)-set(PINS)
        if unknown:raise Reject('RUNTIME_PIN_UNKNOWN',sorted(unknown))
        self.manifest=self._build();self.identity=digest(self.manifest);actual=self.pins()
        for k,v in self.expected.items():
            if actual[k]!=v:raise Reject('RUNTIME_PIN_MISMATCH',{k:{'expected':v,'actual':actual[k]}})
        self.ffmpeg=P(self.manifest['ffmpeg']['path']);self.ffprobe=P(self.manifest['ffprobe']['path'])
        self.ffmpeg_version=self.manifest['ffmpeg']['version']
        self.packages={k:v['version'] for k,v in self.manifest['packages'].items()}
    def pins(self):
        """Flat operator pins: producer manifest digest and decoder executables."""
        return {'producer_sha256sums':self.manifest['producer_sha256sums'],'ffmpeg_sha256':self.manifest['ffmpeg']['sha256'],'ffprobe_sha256':self.manifest['ffprobe']['sha256']}
    def _build(self):
        sums=self.pipeline_dir/'SHA256SUMS'
        if not sums.is_file():raise Reject('PRODUCER_MANIFEST_MISSING')
        count=0
        for line in sums.read_text(encoding='utf-8').splitlines():
            if not line.strip():continue
            h,_,name=line.partition('  ');p=self.pipeline_dir/name
            if not p.is_file() or sha_file(p)!=h:raise Reject('PRODUCER_PIN_DRIFT',name)
            count+=1
        ffmpeg=P(shutil.which('ffmpeg') or '').resolve();ffprobe=P(shutil.which('ffprobe') or '').resolve()
        if not ffmpeg.is_file() or not ffprobe.is_file():raise Reject('DECODER_MISSING')
        py=P(sys.executable).resolve();packages={}
        for name in PACKAGES:
            dist=md.distribution(name);record=[f for f in dist.files or [] if str(f).endswith('.dist-info/RECORD')]
            packages[name]={'version':dist.version,'record_sha256':sha_file(dist.locate_file(record[0])) if record else None}
        return {'format':'shared-cpu-runtime/1','producer_sha256sums':sha_file(sums),'producer_files_verified':count,
                'candidate_code':candidate_code(),'python':{'version':'.'.join(map(str,sys.version_info[:3])),'executable':str(py),'sha256':sha_file(py)},
                'packages':packages,
                'ffmpeg':{'path':str(ffmpeg),'sha256':sha_file(ffmpeg),'version':_version(ffmpeg)},
                'ffprobe':{'path':str(ffprobe),'sha256':sha_file(ffprobe),'version':_version(ffprobe)}}
    def verify(self):
        """Rebuild from disk; any difference from the start-of-run manifest is drift."""
        again=self._build()
        if again!=self.manifest:raise Reject('RUNTIME_DRIFT',sorted(k for k in again if again[k]!=self.manifest[k]))
