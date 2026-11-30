import unittest,sqlite3
from verified_triage import verify_scope,STAGES
class Test(unittest.TestCase):
    def fixture(self,n):
        c=sqlite3.connect(':memory:');self.addCleanup(c.close)
        c.executescript('create table source(source_id text primary key,content_sha text);create table completion(source_id text,plan text,content_sha text);create table stage(content_sha text,name text);create table attempt(status text);')
        exp={f'{i:064x}':f'{i+100:064x}' for i in range(n)};plan='a'*64
        c.executemany('insert into source values(?,?)',exp.items())
        c.executemany('insert into completion values(?,?,?)',[(s,plan,h) for s,h in exp.items()])
        c.executemany('insert into stage values(?,?)',[(h,name) for h in exp.values() for name in STAGES])
        return c,exp,plan
    def test_bounded_sizes(self):
        for n in (1,2,3,6,50):
            c,e,p=self.fixture(n);self.assertEqual(len(verify_scope(c,e,p)),n)
        c,e,p=self.fixture(51)
        with self.assertRaises(ValueError):verify_scope(c,e,p)
    def test_wrong_cohort_and_plan(self):
        c,e,p=self.fixture(3)
        with self.assertRaises(ValueError):verify_scope(c,e,'b'*64)
        with self.assertRaises(ValueError):verify_scope(c,dict(list(e.items())[:2]),p)
        bad=dict(e);bad[next(iter(bad))]=list(bad.values())[1]
        with self.assertRaises(ValueError):verify_scope(c,bad,p)
    def test_missing_extra_stage(self):
        c,e,p=self.fixture(3);h=next(iter(e.values()))
        c.execute("delete from stage where content_sha=? and name='asr_omni'",(h,))
        # Global total unchanged, wrong stage names or per-content allocation must fail.
        c.execute("insert into stage values(?, 'acoustic')",(h,))
        with self.assertRaises(ValueError):verify_scope(c,e,p)
    def test_failed_attempt(self):
        c,e,p=self.fixture(1);c.execute("insert into attempt values('FAILED')")
        with self.assertRaises(ValueError):verify_scope(c,e,p)
    def test_duplicate_completion(self):
        c,e,p=self.fixture(2);s,h=next(iter(e.items()));c.execute('insert into completion values(?,?,?)',(s,p,h))
        with self.assertRaises(ValueError):verify_scope(c,e,p)
if __name__=='__main__':unittest.main()
