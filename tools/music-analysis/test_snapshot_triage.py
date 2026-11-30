import tempfile,pathlib,sqlite3,unittest,os
from verified_triage import capture,verify_original
from pilot_triage import digest
class Test(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.addCleanup(self.t.cleanup)
        self.root=pathlib.Path(self.t.name);self.db=self.root/'original.sqlite';self.snap=self.root/'copy.sqlite'
        self.c=sqlite3.connect(self.db);self.addCleanup(self.c.close)
        self.c.execute('pragma journal_mode=wal')
        self.c.executescript("create table stage(payload text);insert into stage values('{\"x\":1}');create table attempt(status text);")
        self.c.commit();self.c.execute('pragma wal_checkpoint(truncate)')
        self.sha=digest(self.db)
    def test_quiescent_copy(self):
        stamp=capture(self.db,self.snap,self.sha)
        self.assertEqual(digest(self.snap),self.sha)
        with sqlite3.connect(self.snap.as_uri()+'?mode=ro&immutable=1',uri=True) as c:
            self.assertEqual(c.execute('select payload from stage').fetchone()[0],'{"x":1}')
        verify_original(self.db,self.sha,stamp)
    def test_equivalent_payload_in_wal(self):
        self.c.execute("update stage set payload=payload||' '");self.c.commit()
        self.assertEqual(digest(self.db),self.sha)
        self.assertGreater(pathlib.Path(str(self.db)+'-wal').stat().st_size,0)
        with self.assertRaisesRegex(ValueError,'unsealed SQLite sidecar'):capture(self.db,self.snap,self.sha)
        self.assertFalse(self.snap.exists())
    def test_valid_attempt_metadata_in_wal(self):
        self.c.execute("insert into attempt values('DONE')");self.c.commit()
        self.assertEqual(digest(self.db),self.sha)
        with self.assertRaisesRegex(ValueError,'unsealed SQLite sidecar'):capture(self.db,self.snap,self.sha)
    def test_drift_after_capture(self):
        stamp=capture(self.db,self.snap,self.sha)
        self.c.execute("insert into attempt values('DONE')");self.c.commit()
        with self.assertRaisesRegex(ValueError,'unsealed SQLite sidecar'):verify_original(self.db,self.sha,stamp)
        self.c.execute('pragma wal_checkpoint(truncate)')
        with self.assertRaisesRegex(ValueError,'database snapshot drift'):verify_original(self.db,self.sha,stamp)
        self.assertEqual(digest(self.snap),self.sha)
    def test_nonempty_journal(self):
        pathlib.Path(str(self.db)+'-journal').write_bytes(b'not sealed')
        with self.assertRaisesRegex(ValueError,'unsealed SQLite sidecar'):capture(self.db,self.snap,self.sha)
    def test_symlink_sidecar(self):
        p=pathlib.Path(str(self.db)+'-journal');p.symlink_to(self.db)
        with self.assertRaisesRegex(ValueError,'unsealed SQLite sidecar'):capture(self.db,self.snap,self.sha)
if __name__=='__main__':unittest.main()
