import pathlib,tempfile,unittest
from gpu_residency_probe import compare,load_inputs,MANIFEST
from gpu_residency_fixtures import generate
class Test(unittest.TestCase):
    def test_compare_and_drift(self):
        rows=[{'input_sha256':'a'*64,'payload_sha256':'c'*64},{'input_sha256':'b'*64,'payload_sha256':'d'*64}]
        r={'status':'DONE','kind':'omni','arm':'resident','plan_sha256':'e'*64,'fixture_manifest_sha256':MANIFEST,'runtime':{'test':'mock'},'tracks':rows,'wall_ns':10,'acceptedClaims':0}
        a,b=[r|{'arm':'isolated','tracks':[t]} for t in rows]
        self.assertEqual(compare([a,b,r])['status'],'PAIRED_EXACT')
        with self.assertRaises(ValueError):compare([a,b|{'tracks':[rows[1]|{'payload_sha256':'f'*64}]},r])
        with self.assertRaises(ValueError):compare([a,b|{'plan_sha256':'f'*64},r])
    def test_input_pins(self):
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/'fixtures';generate(p)
            self.assertEqual(len(load_inputs(p,'omni')),2);self.assertEqual(len(load_inputs(p,'demucs')),2)
            (p/'omni/synthetic-a.wav').write_bytes(b'bad')
            with self.assertRaises(ValueError):load_inputs(p,'omni')
if __name__=='__main__':unittest.main()
