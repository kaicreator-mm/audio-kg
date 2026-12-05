import hashlib
import pathlib
import tempfile
import unittest
import json
import acoustic
import unified
import sap_v2_contract as c
import pipeline_v2_inventory as inv

class Inventory(unittest.TestCase):
    def test_original_manifest_and_duplicate_bytes(self):
        with tempfile.TemporaryDirectory() as d:
            root=pathlib.Path(d)
            remote=unified.DEFAULT_PROFILE["remote"]
            blob=b"synthetic audio source bytes"
            h=hashlib.sha256(blob).hexdigest()
            rows=[]; paths={}; groups={}
            for name in ("one.wav","two.wav"):
                key=acoustic.stable_hash(remote+"\0"+name+"\0"+str(len(blob))+"\0")
                rows.append(dict(id=key,path=name,size=len(blob),mtime=None))
                path=root/name;path.write_bytes(blob);paths[key]=path
                groups[key]={"recording":name}
            def put(name,obj):
                path=root/name;raw=c.canonical(obj);path.write_bytes(raw)
                return path,hashlib.sha256(raw).hexdigest()
            manifest,ms=put("manifest.json",dict(profile="music-acoustic-v2",remote=remote,audio=rows))
            content,cs=put("content.json",{k:h for k in paths})
            args=(manifest,ms,content,cs,unified.DEFAULT_PROFILE,paths,groups)
            raw=inv.inventory(*args);obj=json.loads(raw)
            self.assertEqual(len(obj["sources"]),2)
            self.assertEqual(set(obj["content_groups"][h]),set(paths))
            budget=dict(cpu_seconds=10,gpu_seconds=0,storage_bytes=10000,provider_calls=0,provider_timeout_seconds=0)
            plans=inv.plan_inventory(raw,hashlib.sha256(raw).hexdigest(),"analysis",budget,separation=False,semantic=False)
            self.assertEqual({p["source"]["source_ref"] for p in plans},set(paths))
            self.assertTrue(all(p["kind"]=="DRAFT" for p in plans))
            with self.assertRaisesRegex(ValueError,"inventory anchor"):
                inv.plan_inventory(raw,"0"*64,"analysis",budget)
            with self.assertRaisesRegex(ValueError,"source inventory scope"):
                inv.inventory(manifest,ms,content,cs,unified.DEFAULT_PROFILE,paths,{})
            next(iter(paths.values())).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError,"source bytes"):
                inv.inventory(*args)

if __name__=="__main__":
    unittest.main()
