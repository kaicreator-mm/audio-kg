"""Bounded CPU Demucs adapter for R5 engineering; no download or edit authority."""
import hashlib
import importlib.metadata as metadata
import pathlib
import os
import numpy as np

MODEL_FILE="955717e8-8726e21a.th"
MODEL_SHA256="8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4"

def _sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()

def separate_native_44100(mix, *, expected_pcm_sha256, model_dir, clock_id):
    """Only 44.1k stereo; no resampling or source edit. Caller supervises resources.
    Raw stems preserve model evidence; the residual complement is separately
    identified, never called independently separated accompaniment.
    """
    if (not isinstance(mix,np.ndarray) or mix.dtype!=np.dtype("<f4")
        or mix.ndim!=2 or mix.shape[1]!=2 or not 44100<=len(mix)<=30*44100
        or not np.isfinite(mix).all() or np.max(np.abs(mix))>2):
        raise ValueError("NATIVE_44100_STEREO")
    if _sha(mix)!=expected_pcm_sha256 or not isinstance(clock_id,str) or not 0<len(clock_id)<=256:
        raise ValueError("SOURCE_OR_CLOCK")
    p=pathlib.Path(model_dir)/MODEL_FILE
    if not p.is_file() or p.is_symlink() or hashlib.sha256(p.read_bytes()).hexdigest()!=MODEL_SHA256:
        raise ValueError("MODEL_PIN")
    if metadata.version("demucs")!="4.0.1":
        raise ValueError("DEMUCS_VERSION")
    if metadata.version("torch")!="2.7.1+cu118":
        raise ValueError("TORCH_VERSION")
    if os.environ.get("TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD","").lower() in ("1","y","yes","true"):
        raise ValueError("UNSAFE_LOAD_OVERRIDE")
    import torch
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    torch.set_num_threads(2)
    # Torch >=2.6 defaults to weights-only loading. Keep that default;
    # only permit the known types in this exact pinned legacy checkpoint.
    from fractions import Fraction
    from demucs.htdemucs import HTDemucs
    allowed={"fractions.Fraction","numpy.core.multiarray.scalar","demucs.htdemucs.HTDemucs","numpy.dtype"}
    found=set(torch.serialization.get_unsafe_globals_in_checkpoint(p))
    if found!=allowed:
        raise ValueError("CHECKPOINT_GLOBALS")
    with torch.serialization.safe_globals([Fraction, np.core.multiarray.scalar, HTDemucs,
                                           np.dtype, type(np.dtype(np.float64)), type(np.dtype(np.float32)),
                                           type(np.dtype(np.int64)), type(np.dtype(np.int32))]):
        model=get_model("955717e8",repo=p.parent)
    if model.samplerate!=44100 or model.audio_channels!=2 or set(model.sources)!={"vocals","bass","drums","other"}:
        raise ValueError("MODEL_GEOMETRY")
    x=torch.from_numpy(mix.T.copy())
    with torch.inference_mode():
        y=apply_model(model,x[None],device="cpu",shifts=0,split=True,overlap=.25,progress=False,num_workers=0)[0]
    y=y.detach().cpu().numpy().transpose(0,2,1).astype("<f4")
    if y.shape!=(4,len(mix),2) or not np.isfinite(y).all():
        raise ValueError("STEM_OUTPUT")
    stems={k:y[i].copy() for i,k in enumerate(model.sources)}
    v=stems["vocals"]
    other=sum(stems[k].astype(np.float64) for k in ("bass","drums","other"))
    m=mix.astype(np.float64)
    energy=float(np.sum(m*m))
    if energy<=1e-12:
        raise ValueError("SILENT_MIX")
    raw_residual=float(np.sum((m-v-other)**2)/energy)
    complement=(m-v).astype("<f4")
    closure=float(np.sum((m-v-complement)**2)/energy)
    evidence=dict(schema="r5-demucs-cpu-native-v1",source_pcm_sha256=expected_pcm_sha256,
                  clock_id=clock_id,rate=44100,frames=len(mix),channels=2,
                  model_sha256=MODEL_SHA256,demucs_version=metadata.version("demucs"),
                  torch_version=metadata.version("torch"),device="cpu",shifts=0,
                  stem_hashes={k:_sha(z) for k,z in stems.items()},
                  raw_relative_reconstruction_residual=raw_residual,
                  complement_pcm_sha256=_sha(complement),complement_residual=closure,
                  accompaniment_state="MIX_MINUS_VOCAL_NOT_INDEPENDENT",
                  purity_state="UNKNOWN",execution_authority=False,edit_eligible=False)
    return stems,complement,evidence
