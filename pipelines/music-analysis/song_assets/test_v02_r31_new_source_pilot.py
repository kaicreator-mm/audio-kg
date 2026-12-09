import unittest
from evaluate_v02_r31_new_source_pilot import windows
class WindowTests(unittest.TestCase):
    def test_nonoverlap(self):
        r=44100;clock={"sample_rate_hz":r,"frame_count":80*r}
        names=["bass","drums","other","vocals"];ev=[]
        for t in range(80):
            for k in range(4):ev.append([str(t*4+k),t*r,(t+1)*r,0,k,0,None,float(t+1) if k==3 else 1.])
        x={"clock":clock,"columns":{"activity":["ref","start_frame","end_frame","state","track","flags","label","rms"]},"dictionaries":{"activity":{"4":names}},"events":{"activity":ev}}
        a,b=windows(x,clock);self.assertEqual(a["native_frames"],[8*r,16*r]);self.assertEqual(b["native_frames"],[64*r,72*r])
        x["events"]["activity"]=[]
        with self.assertRaises(ValueError):windows(x,clock)
