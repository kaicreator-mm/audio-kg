"""Whole-song read-only B02 packet: bounded native chunks, explicit lineage."""
import hashlib
import numpy as np
from .r5_vocal_expression_map import vocal_map

def _sha(x):
    return hashlib.sha256(x.tobytes()).hexdigest()

def observe_song(mix, rate, *, expected_mix_sha256, clock_id,
                 vocal=None, other=None, expected_stem_hashes=None):
    def valid(x):
        return (isinstance(x,np.ndarray) and x.dtype==np.dtype("<f4")
                and x.ndim==2 and x.shape[1]==2 and rate<=len(x)<=300*rate
                and np.isfinite(x).all() and np.max(np.abs(x))<=2)
    if type(rate) is not int or rate not in (44100,48000) or not valid(mix):
        raise ValueError("SONG_GEOMETRY")
    n=len(mix)
    origin=_sha(mix)
    if origin!=expected_mix_sha256 or not isinstance(clock_id,str) or not 0<len(clock_id)<=256:
        raise ValueError("SOURCE_OR_CLOCK")
    out=dict(schema="r5-b02-song-packet-v1",source_pcm_sha256=origin,clock_id=clock_id,
             geometry=dict(rate=rate,frames=n,channels=2),chunks=[],
             execution_authority=False,edit_eligible=False,
             source_binding="CALLER_NATIVE_CLOCK_AND_STEM_PROVENANCE_REBIND_REQUIRED",
             boundary_policy="NO_CROSS_CHUNK_EXPRESSION_INFERENCE")
    if vocal is None or other is None:
        return dict(out,state="HOLD",reason="MIXED_ONLY")
    if not all(valid(z) and z.shape==mix.shape for z in (vocal,other)):
        return dict(out,state="HOLD",reason="STEM_GEOMETRY")
    hashes=[_sha(vocal),_sha(other)]
    if not isinstance(expected_stem_hashes,(tuple,list)) or list(expected_stem_hashes)!=hashes:
        return dict(out,state="HOLD",reason="STEM_BINDING")
    out["stem_hashes"]=hashes
    # Balanced contiguous partitions avoid an invalid <0.2s final segment.
    count=(n+30*rate-1)//(30*rate)
    observed=held=0
    for k in range(count):
        a,b=k*n//count,(k+1)*n//count
        x,v,o=mix[a:b],vocal[a:b],other[a:b]
        chashes=[_sha(v),_sha(o)]
        digest=_sha(x)
        # The child has its own local clock identity and exact affine mapping.
        local_clock=hashlib.sha256(("r5-b02-chunk:"+clock_id+":"+origin+":"+str(a)+":"+str(b)).encode()).hexdigest()
        r=vocal_map(x,rate,clock_id=local_clock,expected_mix_sha256=digest,
                    vocal=v,other=o,expected_stem_hashes=chashes)
        if r["state"]=="OBSERVATION":
            observed+=1
        else:
            held+=1
        out["chunks"].append(dict(native_support=[a,b],local_to_native_offset=a,
                 child_clock_id=local_clock,child_pcm_sha256=digest,
                 child_stem_hashes=chashes,observation=r))
    out["coverage"]=dict(chunk_count=count,observed_chunks=observed,held_chunks=held,
                         accounted_frames=n)
    out["state"]="OBSERVATION" if not held else ("PARTIAL" if observed else "HOLD")
    return out
