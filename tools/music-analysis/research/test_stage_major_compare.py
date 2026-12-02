import contextlib,unittest,json,sqlite3
import test_stage_major
from stage_major import canonical,digest
from stage_major_compare import readback,compare,OBS
class Test(test_stage_major.Test):
    def setUp(self):
        super().setUp()
        def finish(root,work,inputs):
            self.calls.append('finalize')
            out={}
            for sid in inputs:
                p=work/(sid+'.json')
                p.write_text(canonical({'status':'CANDIDATE_OBSERVATIONS_ONLY','acceptedClaims':0,'observations':{k:{'fixture':k} for k in OBS}}))
                out[sid]={'validated_observations':str(p)}
            return {'runtime':'a'*64,'terminal':'a'*64,'outputs':out}
        self.adapters['finalize']=finish
    def test_complete_readback_and_compare(self):
        self.assertEqual(self.execute()['status'],'CANDIDATE_ARTIFACTS_COMPLETE')
        rows=readback(self.d/'out',self.plan)
        a={'status':'DONE','plan':digest(self.plan),'arm':'stage-major','wall_ns':20,'acceptedClaims':0,'tracks':rows}
        b=a|{'arm':'original-isolated','wall_ns':40}
        self.assertEqual(compare(a,b,self.plan)['ratio'],2)
        b=b|{'tracks':[rows[0]|{'observations':rows[0]['observations']|{'acoustic':'bad'}},rows[1]]}
        with self.assertRaises(ValueError):compare(a,b,self.plan)
    def test_readback_drift(self):
        self.assertEqual(self.execute()['status'],'CANDIDATE_ARTIFACTS_COMPLETE')
        with contextlib.closing(sqlite3.connect(self.d/'out/orchestration.sqlite')) as db:
            db.execute("UPDATE completion SET measurement='bad'");db.commit()   # closing() does not commit; the tamper must persist
        with self.assertRaises(ValueError):readback(self.d/'out',self.plan)
if __name__=='__main__':unittest.main()
