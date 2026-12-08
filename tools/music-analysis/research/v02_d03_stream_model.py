"""Offline CPU-only Demucs adapter for an explicitly admitted native excerpt."""
import os,sys,json,pathlib,hashlib
import demucs_resident as resident
P=pathlib.Path
def read_input(stream,frames,expected):
    import numpy as np
    if type(frames) is not int or not 352800<=frames<=360*44100:
        raise ValueError("D03 model frame bound")
    raw=stream.read(frames*8+1)
    if len(raw)!=frames*8 or hashlib.sha256(raw).hexdigest()!=expected:
        raise ValueError("D03 model input bytes/hash")
    x=np.frombuffer(raw,dtype="<f4").reshape(frames,2)
    if not np.isfinite(x).all():
        raise ValueError("D03 model input nonfinite")
    return x
def main():
    config=P(sys.argv[1]);frames=int(sys.argv[2]);expected=sys.argv[3];out=P(sys.argv[4])
    cfg=json.loads(config.read_bytes())["gpu"]["demucs_whisper"];root=P(cfg["root"])
    assert os.environ.get("CUDA_VISIBLE_DEVICES")=="" and resident.coordinate_inventory()==cfg["coordinate_runtime"]
    weight=root/"models/955717e8-8726e21a.th"
    assert resident.sha(weight)==resident.MODEL_SHA and resident.sha(P(sys.executable))==cfg["python_sha256"]
    import torch,numpy as np
    from demucs.pretrained import get_model
    from demucs.apply import apply_model
    assert not torch.cuda.is_available()
    torch.set_num_threads(4);torch.set_num_interop_threads(1)
    x=read_input(sys.stdin.buffer,frames,expected)
    os.environ["TORCH_FORCE_NO_WEIGHTS_ONLY_LOAD"]="1"
    model=get_model("955717e8",repo=root/"models").to("cpu").eval()
    assert model.samplerate==44100 and model.audio_channels==2 and set(model.sources)==set(resident.STEMS)
    w=torch.from_numpy(x.T.copy());ref=w.mean(0);mean=ref.mean();std=ref.std()
    assert float(std)>1e-6
    with torch.inference_mode():
        y=apply_model(model,((w-mean)/std)[None],device="cpu",shifts=0,split=True,segment=5,overlap=.25,progress=False,num_workers=0)[0]*std+mean
    assert tuple(y.shape)==(4,2,len(x))
    for i,k in enumerate(model.sources):
        z=y[i].T.contiguous().numpy();assert np.isfinite(z).all();np.save(out/(k+".model.npy"),z,allow_pickle=False)
    assert resident.coordinate_inventory()==cfg["coordinate_runtime"] and resident.sha(weight)==resident.MODEL_SHA
if __name__=="__main__":main()
