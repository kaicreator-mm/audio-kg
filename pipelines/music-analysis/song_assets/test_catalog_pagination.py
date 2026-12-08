import sqlite3,unittest
import catalog
class Pagination(unittest.TestCase):
    def test_large_ordered_cursor_pages(self):
        db=sqlite3.connect(":memory:")
        try:
            catalog.create(db)
            db.execute("insert into sap_build values(?,?,?,?,?,?,?,?,?,?)",("a"*64,"b"*64,"/fixture","c"*64,"d"*64,"PARTIAL",None,None,None,"{}"))
            db.executemany("insert into sap_part values(?,?,?,?,?,?,?,?,?)",[("a"*64,"b"*64,"k%04d"%n,"song_knowledge",None,None,None,None,"CANDIDATE") for n in range(407)])
            seen=[];after=None;sizes=[]
            while True:
                rows=catalog.lookup(db,"song_knowledge",limit=200,after=after)
                if not rows:break
                sizes.append(len(rows));seen.extend(r["part_id"] for r in rows)
                after=tuple(rows[-1][k] for k in ("content_sha256","build_id","part_id"))
            self.assertEqual(sizes,[200,200,7])
            self.assertEqual(seen,["k%04d"%n for n in range(407)])
            self.assertEqual(len(catalog.lookup(db,"song_knowledge")),50)
            with self.assertRaises(ValueError):catalog.lookup(db,"song_knowledge",limit=201)
            with self.assertRaises(ValueError):catalog.lookup(db,"song_knowledge",after=("invalid",))
        finally:db.close()
