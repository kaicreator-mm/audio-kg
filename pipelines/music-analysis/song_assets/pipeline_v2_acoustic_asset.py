"""Scoped native acoustic feature file; no final SAP index or production grant."""
import io,json
import numpy as np
import sap_v2_contract as c
import scoped_delivery as delivery
import pipeline_v2_prepare as prep
from music_algorithms.acoustic_frames import measure

UNITS={"start_frame":"source_frame","end_frame":"source_frame_exclusive","rms_linear":"linear_full_scale",
       "peak_linear":"linear_full_scale","samples_above_full_scale":"sample_count"}

def make(bundle,anchor,prepared,prepared_sha,samples,source,*,authorize):
    blobs=delivery.verify(bundle,anchor,authorize=authorize)
    o=json.loads(blobs["observation"]);r=json.loads(blobs["receipt"])
    c.need(r["stage"]=="mix_cpu" and o["prepared_sha256"]==prepared_sha and o["source_sha256"]==source["content_sha256"],"acoustic source binding")
    p=prep.verify_pcm(prepared,samples,prepared_sha,source)
    c.need(p["clock"]==o["clock"],"acoustic source clock")
    a,z=o["interval"];c.bounds(a,z,p["clock"])
    arrays=measure(samples[a:z],p["clock"]["sample_rate_hz"])
    arrays["start_frame"]+=a;arrays["end_frame"]+=a
    f=io.BytesIO();np.savez_compressed(f,**arrays);raw=f.getvalue()
    meta=c.canonical(dict(format="audio-kg-native-acoustic-asset/1",path="features/acoustic.npz",source_sha256=source["content_sha256"],
               clock=p["clock"],interval=[a,z],delivery_sha256=anchor,prepared_sha256=prepared_sha,
               sha256=delivery.a.digest(raw),bytes=len(raw),arrays={k:dict(shape=list(v.shape),dtype=str(v.dtype),unit=UNITS[k],axes=["block"]) for k,v in arrays.items()},
               method="native-one-second-blocks-with-tail/1",status="PARTIAL",acceptedClaims=0))
    check(raw,meta,delivery.a.digest(meta),bundle,anchor,authorize=authorize)
    return raw,meta

def check(raw,meta,meta_sha,bundle,anchor,*,authorize):
    blobs=delivery.verify(bundle,anchor,authorize=authorize)
    o=json.loads(blobs["observation"])
    c.need(c.pin(meta_sha) and delivery.a.digest(meta)==meta_sha,"acoustic metadata anchor")
    m=json.loads(meta);c.need(c.canonical(m)==meta and m["format"]=="audio-kg-native-acoustic-asset/1" and m["status"]=="PARTIAL" and m["acceptedClaims"]==0 and
        m["path"] in c.ROLES["acoustic"][2] and m["source_sha256"]==o["source_sha256"] and m["clock"]==o["clock"] and
        m["interval"]==o["interval"] and m["delivery_sha256"]==anchor and m["prepared_sha256"]==o["prepared_sha256"] and
        m["sha256"]==delivery.a.digest(raw) and m["bytes"]==len(raw)<=65536,"acoustic artifact binding")
    a,z=m["interval"];rate=m["clock"]["sample_rate_hz"]
    with np.load(io.BytesIO(raw),allow_pickle=False) as f:
        c.need(set(f.files)==set(m["arrays"])==set(UNITS),"acoustic array keys")
        arrays={k:f[k] for k in f.files}
        for k,v in arrays.items():
            expected="<i8" if k in ("start_frame","end_frame","samples_above_full_scale") else "<f4"
            c.need(v.ndim==1 and v.dtype==np.dtype(expected) and np.isfinite(v).all() and
                 m["arrays"][k]==dict(shape=list(v.shape),dtype=str(v.dtype),unit=UNITS[k],axes=["block"]),"acoustic array descriptor")
        starts=np.arange(a,z,rate,dtype=np.int64);ends=np.minimum(starts+rate,z)
        c.need(np.array_equal(arrays["start_frame"],starts) and np.array_equal(arrays["end_frame"],ends) and
               all(v.shape==starts.shape for v in arrays.values()),"acoustic coverage")
        c.need(np.all(arrays["rms_linear"]>=0) and np.all(arrays["rms_linear"]<=arrays["peak_linear"]) and
               np.all(arrays["samples_above_full_scale"]>=0) and
               np.all(arrays["samples_above_full_scale"]<=(ends-starts)*m["clock"]["source_channels"]),"acoustic value bounds")
    return m
