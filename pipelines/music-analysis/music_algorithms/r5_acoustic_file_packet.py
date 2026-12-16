"""R5 B01 native file intake, read-only; caller owns live admission."""
import hashlib
import json
import pathlib
import subprocess
import numpy as np
from .r5_acoustic_defect_map import defect_map

def seal(obj):
    return hashlib.sha256(json.dumps(obj,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()

def file_sha(path):
    h=hashlib.sha256()
    with pathlib.Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1048576),b""):
            h.update(block)
    return h.hexdigest()

def observe_file(audio, receipt, expected, *, authorize):
    """Verify exact historical source identity, native decode, then observe.
    The callback is a required external live-admission integration seam;
    it is not itself an issuer or a resource supervisor.
    """
    if not callable(authorize) or authorize(expected.copy()) is not True:
        raise ValueError("LIVE_ADMISSION_REQUIRED")
    fields={"source_sha256","pcm_sha256","receipt_sha256","rate","frames","channels","role","stream"}
    if (not isinstance(expected,dict) or not fields<=expected.keys()
        or expected["rate"] not in (44100,48000) or expected["channels"]!=2
        or expected["role"]!="G" or expected["stream"]!="a:0"
        or type(expected["frames"]) is not int
        or not expected["rate"]<=expected["frames"]<=300*expected["rate"]):
        raise ValueError("SOURCE_CONTRACT")
    if file_sha(audio)!=expected["source_sha256"] or file_sha(receipt)!=expected["receipt_sha256"]:
        raise ValueError("RAW_OR_RECEIPT_DRIFT")
    probe=subprocess.run(["ffprobe","-v","error","-select_streams","a:0","-show_entries",
        "stream=sample_rate,channels","-of","json",str(audio)],capture_output=True,check=True,timeout=15)
    s=json.loads(probe.stdout)["streams"]
    if len(s)!=1 or int(s[0]["sample_rate"])!=expected["rate"] or s[0]["channels"]!=2:
        raise ValueError("NATIVE_STREAM")
    # No downmix or rate conversion. Bound output by expected duration + one frame
    # and reject any extra or missing PCM, including truncated sources.
    n=expected["frames"]
    p=subprocess.run(["ffmpeg","-v","error","-nostdin","-threads","1","-i",str(audio),
        "-map","0:a:0","-c:a","pcm_f32le","-f","f32le","-fs",str((n+4096)*8),"pipe:1"],
        capture_output=True,check=True,timeout=60)
    if len(p.stdout)!=n*8 or hashlib.sha256(p.stdout).hexdigest()!=expected["pcm_sha256"]:
        raise ValueError("NATIVE_PCM_DRIFT")
    binding={k:expected[k] for k in fields if k!="receipt_sha256"}
    clock=seal(binding)
    if expected.get("clock_id") is not None and clock!=expected["clock_id"]:
        raise ValueError("CLOCK_DRIFT")
    x=np.frombuffer(p.stdout,dtype="<f4").reshape(n,2)
    result=defect_map(x,expected["rate"],expected_pcm_sha256=expected["pcm_sha256"],clock_id=clock)
    if file_sha(audio)!=expected["source_sha256"] or file_sha(receipt)!=expected["receipt_sha256"]:
        raise ValueError("SOURCE_CHANGED_DURING_OBSERVATION")
    return dict(schema="r5-b01-file-packet-v1",source=dict(binding,clock_id=clock),
        receipt_sha256=expected["receipt_sha256"],observation=result,
        execution_authority=False,edit_eligible=False)
