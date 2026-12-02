import pathlib,tempfile,unittest
from omni_resident import infer,sha
class Arr:
    def __init__(self,n,energy):self.n=n;self.energy=energy
    def __len__(self):return self.n
    def __pow__(self,p):return self
    def mean(self):return self.energy
class Audio:
    samplerate=16000;channels=1;subtype='PCM_16'
    def __init__(self,chunks):
        self.chunks=list(chunks);self.frames=sum(len(x) for x in chunks)
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def read(self,n,dtype):
        assert n==320000 and dtype=='float32'
        return self.chunks.pop(0) if self.chunks else Arr(0,0)
class SF:
    def __init__(self,chunks):self.chunks=chunks;self.writes=[]
    def SoundFile(self,src):return Audio(self.chunks)
    def write(self,path,arr,sr,subtype):
        assert sr==16000 and subtype=='PCM_16'
        self.writes.append(len(arr));path.write_bytes(b'fixture')
class Model:
    def __init__(self):self.calls=[]
    def transcribe(self,paths,batch_size):
        assert len(paths)==1 and batch_size==1 and pathlib.Path(paths[0]).read_bytes()==b'fixture'
        self.calls.append(1);return ['synthetic']
class Test(unittest.TestCase):
    def test_resident_chunk_and_gap_equivalence_contract(self):
        with tempfile.TemporaryDirectory() as td:
            d=pathlib.Path(td);src=d/'input.wav';src.write_bytes(b'fixture')
            model=Model();sf=SF([Arr(320000,.01),Arr(320000,0),Arr(800,.01)])
            a=infer(model,sf,src,d/'output.json','mya_Mymr',sha(src))
            b=infer(model,sf,src,d/'output2.json','mya_Mymr',sha(src))
            self.assertEqual(a,b);self.assertEqual(len(model.calls),2)
            self.assertEqual(sf.writes,[320000,320000])
            self.assertEqual([x['start'] for x in a['segments']],[0,20,40])
            self.assertEqual(a['segments'][2]['end'],40.05)
            self.assertEqual(a['segments'][1]['status'],'SKIPPED_SHORT_OR_SILENT')
            self.assertEqual(a['segments'][2]['status'],'SKIPPED_SHORT_OR_SILENT')
    def test_input_pin_and_invalid_result(self):
        with tempfile.TemporaryDirectory() as td:
            d=pathlib.Path(td);src=d/'input.wav';src.write_bytes(b'fixture');m=Model();sf=SF([Arr(16000,.01)])
            with self.assertRaises(ValueError):infer(m,sf,src,d/'out','mya_Mymr','0'*64)
            self.assertEqual(m.calls,[])
            m.transcribe=lambda *a,**k:[1]
            with self.assertRaises(ValueError):infer(m,sf,src,d/'out','mya_Mymr',sha(src))
    def test_input_at_the_profile_cap_with_a_transcoder_header(self):
        # The bound was a byte count assuming a bare 44-byte header; vocal16.wav carries FFmpeg's 78-byte header, so
        # a 360 s input (11,520,078 bytes) was refused as 'input pin'. The cap is the frame count.
        with tempfile.TemporaryDirectory() as td:
            d=pathlib.Path(td);src=d/'vocal16.wav';src.write_bytes(b'\x01'*(360*16000*2+78));m=Model()
            sf=SF([Arr(320000,.01)]*18)
            a=infer(m,sf,src,d/'out','mya_Mymr',sha(src),max_seconds=360)
            self.assertEqual((len(a['segments']),a['segments'][-1]['end']),(18,360.0))
            with self.assertRaisesRegex(ValueError,'omni input format'):infer(m,SF([Arr(320000,.01)]*18+[Arr(1,.01)]),src,d/'out','mya_Mymr',sha(src),max_seconds=360)
            with self.assertRaisesRegex(ValueError,'omni input format'):infer(m,sf,src,d/'out','mya_Mymr',sha(src),max_seconds=359)
if __name__=='__main__':unittest.main()
