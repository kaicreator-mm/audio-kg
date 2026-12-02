"""The admitted-source fetch: a selection stays inside the admission, and one
object is stat'ed, copied, hash-checked and stat'ed again. A stub rclone first
on PATH stands in for the provider; the bytes are fabricated."""
import hashlib,json,os,pathlib,tempfile,unittest
POSIX=os.name=='posix'
if POSIX:import stage_major_admitted_fetch as f   # the tool needs flock: not importable elsewhere
from stage_major import sha
P=pathlib.Path
def hx(i):return hashlib.sha256(str(i).encode()).hexdigest()
STUB='''case "$1" in
  lsjson) printf '%s' "$STAT_JSON";;
  copyto) eval "dst=\\${$#}"; cp "$SRC_FILE" "$dst";;   # the provider's object is a fabricated local file
esac
'''
@unittest.skipUnless(POSIX,'POSIX only: the fetch tool uses flock and a shell provider stub')
class Test(unittest.TestCase):
    def setUp(self):
        if os.name!='posix':self.skipTest('POSIX: the stub provider is a shell script')
        t=tempfile.TemporaryDirectory();self.addCleanup(t.cleanup);self.d=P(t.name);self.old_path=os.environ['PATH'];self.addCleanup(os.environ.__setitem__,'PATH',self.old_path)
    def stub(self):
        d=self.d/'bin';d.mkdir();s=d/'rclone';s.write_text('#!/bin/sh\n'+STUB);s.chmod(0o755);os.environ['PATH']=str(d)+os.pathsep+self.old_path
    def test_selection_stays_inside_the_admission(self):
        a={'expected':[hx(0),hx(1),hx(2)],'max_tracks':2};good={'format':f.SELECTION,'contents':[hx(2),hx(0)]}
        self.assertEqual(f.selection(good,a),[hx(2),hx(0)])   # the selection's order is the track order
        for bad in (good|{'contents':[hx(0),hx(1),hx(2)]},good|{'contents':[hx(0),hx(0)]},good|{'contents':[hx(9)]},good|{'contents':[]},good|{'contents':['xyz']},good|{'format':'other'},good|{'extra':1},{'contents':[hx(0)]},[]):
            with self.assertRaises(ValueError):f.selection(bad,a)
    def test_container_suffix(self):
        self.assertEqual(f.suffix_of('x/Admitted.MP3'),'.mp3');self.assertEqual(f.suffix_of('a/b/song.m4a'),'.m4a')
        for bad in ('x/a.exe','x/a','x/a.txt'):
            with self.assertRaisesRegex(ValueError,'container suffix'):f.suffix_of(bad)
    def test_one_object_is_stat_copied_checked_and_stat_again(self):
        self.stub();data=b'ID3'+bytes(range(256))*40;src=self.d/'object.bin';src.write_bytes(data)
        st={'IsDir':False,'ID':'obj-1','Size':len(data),'ModTime':'2026-01-02T03:04:05.000Z','Hashes':{'md5':hashlib.md5(data).hexdigest()}}
        row={'remote':'remote:audio','path':'private/song.mp3','size':len(data),'content_sha':sha(src),'stat':{'provider_id':'obj-1','provider_md5':st['Hashes']['md5'],'size':len(data),'mtime':st['ModTime']}}   # the frozen evidence, as the accepted scope records it
        os.environ['STAT_JSON']=json.dumps(st);os.environ['SRC_FILE']=str(src);dest=self.d/'fetched'
        f.fetch_one(row,dest);self.assertEqual(dest.read_bytes(),data)
        other=self.d/'other.bin';other.write_bytes(data+b'x');os.environ['SRC_FILE']=str(other)
        with self.assertRaisesRegex(ValueError,'original bytes'):f.fetch_one(row,self.d/'fetched2')   # not the admitted content: refused after the copy
        os.environ['SRC_FILE']=str(src)
        os.environ['STAT_JSON']=json.dumps(st|{'Hashes':{'md5':'0'*32}})
        with self.assertRaisesRegex(ValueError,'provider drift'):f.fetch_one(row,self.d/'fetched3')   # no longer the frozen evidence: refused before any copy
        self.assertFalse((self.d/'fetched3').exists())
        os.environ['STAT_JSON']=json.dumps(st|{'Size':len(data)+1})
        with self.assertRaisesRegex(ValueError,'provider drift'):f.fetch_one(row,self.d/'fetched4')
        self.assertFalse((self.d/'fetched4').exists())
if __name__=='__main__':unittest.main()
