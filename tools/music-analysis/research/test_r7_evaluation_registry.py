"""R00 structural validation, not candidate performance or musical truth."""
import importlib.util
import json
import pathlib
import unittest

ROOT=pathlib.Path(__file__).resolve().parents[3]
DOC=ROOT/"docs/architecture/v020/sap-v2/R00-EVALUATION-REGISTRY.json"
REG=json.loads(DOC.read_text())
EX=json.loads((ROOT/REG["experience_source"]["path"]).read_text())
spec=importlib.util.spec_from_file_location("sap_v2_contract", ROOT/REG["contract_path"])
contract=importlib.util.module_from_spec(spec)
spec.loader.exec_module(contract)


class Registry(unittest.TestCase):
    def test_all_roles_and_profiles(self):
        cards=REG["cards"]
        roles={r for c in cards for r in c["roles"]}
        self.assertEqual(roles,set(contract.ROLES))
        self.assertEqual(len(roles),24)
        for name,required in contract.PROFILES.items():
            self.assertTrue(required<=roles)
        self.assertEqual({r for c in cards if c["classification"]=="DEFER" for r in c["roles"]},
                         {"embeddings","dataset_receipt"})

    def test_exact_experience_reuse(self):
        original={e["id"]:e for e in EX["entries"]}
        indexed={e["id"]:e for e in REG["evidence"]}
        self.assertEqual(len(original),44)
        self.assertEqual(set(original),set(indexed))
        self.assertEqual(len(indexed),len(REG["evidence"]))
        for key,e in indexed.items():
            self.assertEqual(e,{k:original[key][k] for k in e})
        for c in REG["cards"]:
            self.assertTrue(c["experience_ids"])
            self.assertTrue(set(c["experience_ids"])<=set(indexed))

    def test_cards_and_assets(self):
        seen=set()
        for c in REG["cards"]:
            self.assertNotIn(c["id"],seen)
            seen.add(c["id"])
            self.assertEqual(c["revision"],1)
            self.assertIn(c["classification"],{"REUSE_EXACT","VERIFY_DELTA","NEED_RESEARCH","DEFER"})
            for k in ("baseline","candidates","qualification_intent","hypothesis","input_policy",
                      "procedure","minimum","decision","metrics_policy","limits","budget"):
                self.assertTrue(c[k],(c["id"],k))
            for asset in c["assets"]:
                self.assertTrue((ROOT/asset).is_file(),asset)
            b=c["budget"]
            for k in ("cpu_minutes","gpu_batches","provider_calls","max_new_source_tracks"):
                self.assertIs(type(b[k]),int)
                self.assertGreaterEqual(b[k],0)
        self.assertEqual(sum(c["budget"]["gpu_batches"] for c in REG["cards"]),1)
        self.assertEqual(sum(c["budget"]["provider_calls"] for c in REG["cards"]),1)
        self.assertEqual(REG["acceptedClaims"],0)

    def test_parallel_research_scope(self):
        active={c["owner"] for c in REG["cards"] if c["owner"].startswith("R")}
        self.assertEqual(active,{"R01","R02","R03"})
        for c in REG["cards"]:
            if c["owner"] in active:
                self.assertIn("retained",c["input_policy"])
                self.assertIn("never 12 blind evaluation clips",c["input_policy"])
        self.assertIn("no new solver dependency",REG["formal_tools"]["decision"])

    def test_version_and_reference_authority(self):
        pins=REG["version_policy"]["historical_pins"]
        self.assertEqual({p["tool"] for p in pins},
                         {"Demucs","Omni CTC","Whisper","FFmpeg / FFprobe / CPU DSP","Gemini Drive"})
        for p in pins:
            if "sha256" in p:
                self.assertRegex(p["sha256"],r"^[0-9a-f]{64}$")
            self.assertTrue((ROOT/p["ref"]).is_file(),p["ref"])
        ref=REG["reference_policy"]
        self.assertIn("UNANNOTATED",ref["status"])
        self.assertIn("NOT_ASSESSED",ref["status"])
        self.assertIn("held out",ref["evaluation"])
        self.assertIn("UNKNOWN",pins[-1]["status"])


if __name__=="__main__":
    unittest.main()
