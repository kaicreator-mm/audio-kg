"""Private generated candidate transport. No real-media admission or overwrite.

A directory is usable only if COMMITTED.json exists and hashes verify.
Failed or revoked attempts delete only the directory created by this invocation.
"""
import hashlib, json, os, pathlib, shutil
import numpy as np
from scipy.io import wavfile

def sha(b):return hashlib.sha256(b).hexdigest()
def canonical(v):return json.dumps(v,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def require(ok,reason):
    if not ok:raise ValueError(reason)

def persist_generated(directory, pcm, *, raw, recipe, recipe_sha256, output_sha256, authorize):
    # This adapter is deliberately restricted to E03's admitted generated fixture.
    require(recipe['scope']=='GENERATED_ONLY' and recipe['route']=='E03_FRACTIONAL_PSOLA','OUTPUT_SCOPE')
    require(sha(canonical(recipe))==recipe_sha256 and sha(raw)==recipe['source']['sha256'],'OUTPUT_BINDING')
    require(isinstance(pcm,np.ndarray) and pcm.dtype==np.dtype('<f4') and pcm.shape==(48000,) and np.isfinite(pcm).all() and np.max(np.abs(pcm))<=1,'OUTPUT_GEOMETRY')
    require(sha(pcm.tobytes())==output_sha256,'OUTPUT_PCM_PIN')
    x=np.frombuffer(raw,dtype='<f4')
    require(x.shape==pcm.shape and recipe['source']['rate']==48000,'SOURCE_GEOMETRY')
    a,b=recipe['editable'][0]
    require(x[:a].tobytes()==pcm[:a].tobytes() and x[b:].tobytes()==pcm[b:].tobytes() and all(x[i:j].tobytes()==pcm[i:j].tobytes() for i,j in recipe['protected']),'OUTPUT_PROTECTION')
    require(callable(authorize) and authorize(recipe_sha256,recipe['route']) is True,'OUTPUT_AUTHORITY')
    dest=pathlib.Path(directory)
    require(dest.parent.is_dir() and not dest.parent.is_symlink(),'OUTPUT_PARENT')
    # Atomic exclusive directory creation. Existing source/output is never opened for write.
    try:dest.mkdir(mode=0o700,exist_ok=False)
    except FileExistsError:raise ValueError('OUTPUT_EXISTS')
    try:
        wav=dest/'candidate.wav'
        wavfile.write(wav,48000,pcm)
        os.chmod(wav,0o600)
        with wav.open('rb') as fd:os.fsync(fd.fileno())
        rate,actual=wavfile.read(wav)
        require(rate==48000 and actual.shape==pcm.shape and actual.dtype==pcm.dtype and actual.tobytes()==pcm.tobytes(),'OUTPUT_READBACK')
        wav_hash=sha(wav.read_bytes())
        receipt=dict(schema='r46-generated-private-output/1',scope='GENERATED_ONLY',recipe_sha256=recipe_sha256,source_sha256=sha(raw),output_pcm_sha256=output_sha256,wav_sha256=wav_hash,rate=rate,frames=len(actual),channels=1,quality='NOT_ASSESSED',execution_authority=False,rollback='ORIGINAL_IMMUTABLE')
        require(authorize(recipe_sha256,recipe['route']) is True,'OUTPUT_GRANT_REVOKED')
        # Receipt last. Readers must not consume incomplete directories.
        with (dest/'.receipt.pending').open('xb') as out:
            out.write(canonical(receipt)+b'\n')
            out.flush();os.fsync(out.fileno())
        os.replace(dest/'.receipt.pending',dest/'COMMITTED.json')
        return receipt
    except BaseException:
        shutil.rmtree(dest)
        raise
