import unittest
import json
import numpy as np
from music_algorithms.separation import evaluate,si_sdr

class Metrics(unittest.TestCase):
    def test_reference_and_reconstruction_are_distinct(self):
        t=np.arange(16000)/16000
        ref={k:np.stack([.1*np.sin(2*np.pi*f*t),.08*np.sin(2*np.pi*f*t)],axis=1)
             for k,f in zip(("vocals","bass","drums","other"),(440,110,230,330))}
        mix=sum(ref.values())
        perfect=evaluate(mix,ref,ref)
        self.assertEqual(perfect["reconstruction"]["relative_residual"],0)
        self.assertTrue(all(x["si_sdr"]["state"]=="PERFECT_SCALE_MATCH" for x in perfect["stems"].values()))
        wrong=dict(ref,vocals=ref["bass"],bass=ref["vocals"])
        swapped=evaluate(mix,wrong,ref)
        self.assertLess(swapped["reconstruction"]["relative_residual"],1e-25)
        self.assertEqual(swapped["stems"]["vocals"]["si_sdr"]["state"],"NO_PROJECTION")
        leaked=dict(ref,vocals=ref["vocals"]+.1*ref["bass"],bass=.9*ref["bass"])
        result=evaluate(mix,leaked,ref)
        self.assertAlmostEqual(result["stems"]["vocals"]["si_sdr"]["db"],20,places=7)
        self.assertLess(result["reconstruction"]["relative_residual"],1e-25)
        self.assertEqual(si_sdr(ref["vocals"],.2*ref["vocals"])["state"],"PERFECT_SCALE_MATCH")
        unlabelled=evaluate(mix,wrong)
        self.assertEqual(unlabelled["reference_state"],"NOT_ASSESSED")
        self.assertEqual(unlabelled["stems"],{})
        json.dumps(result,allow_nan=False)
        print("ACTUAL_CONTROL",json.dumps({"swapped_residual":swapped["reconstruction"]["relative_residual"],"swapped_vocal_state":swapped["stems"]["vocals"]["si_sdr"]["state"],"leakage_si_sdr_db":result["stems"]["vocals"]["si_sdr"]["db"]}))
    def test_isolated_source_and_geometry(self):
        t=np.arange(16000)/16000;v=np.sin(2*np.pi*440*t)[:,None];z=np.zeros_like(v)
        ref=dict(vocals=v,bass=z,drums=z,other=z)
        estimate=dict(vocals=.9*v,bass=.1*v,drums=z,other=z)
        out=evaluate(v,estimate,ref)
        self.assertAlmostEqual(out["stems"]["bass"]["silent_reference_leakage_ratio"],.01)
        self.assertEqual(out["stems"]["bass"]["si_sdr"]["state"],"SILENT_REFERENCE")
        self.assertEqual(si_sdr(v,z)["state"],"SILENT_ESTIMATE")
        with self.assertRaisesRegex(ValueError,"geometry"):evaluate(v,dict(estimate,bass=z[:-1]),ref)
        with self.assertRaisesRegex(ValueError,"mixture drift"):evaluate(v,estimate,dict(ref,vocals=.5*v))
        with self.assertRaisesRegex(ValueError,"four roles"):evaluate(v,{"vocals":v},ref)
        print("ISOLATED_LEAKAGE",out["stems"]["bass"]["silent_reference_leakage_ratio"])
if __name__=="__main__":unittest.main()
