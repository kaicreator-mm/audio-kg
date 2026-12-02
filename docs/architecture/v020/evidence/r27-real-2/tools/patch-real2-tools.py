"""Derive the launch and post scripts of the second real-song sequence
(real-r27-2) from those of the first. Every identity is read from the second
sequence's driver (never typed here); every anchor must occur exactly once.
  usage: python patch-real2-tools.py <first-sequence launch> <first-sequence post> <second-sequence driver> <out dir>
"""
import hashlib,pathlib,re,sys
launch_src,post_src,driver,dst=sys.argv[1:5]
dst=pathlib.Path(dst)
d=pathlib.Path(driver).read_text(encoding='utf-8')
def const(name):
    m=re.findall(r'(?<![A-Za-z_])'+name+r'=([^;\s]+)',d)   # CODE_HEAD and CODE_TREE share one line in the driver
    assert len(m)==1,(name,m)
    return m[0]
head=const('CODE_HEAD');tree=const('CODE_TREE');csha=const('CSHA');contract=pathlib.PurePosixPath(const('CONTRACT')).name
assert re.fullmatch(r'[0-9a-f]{40}',head) and re.fullmatch(r'[0-9a-f]{40}',tree) and re.fullmatch(r'[0-9a-f]{64}',csha) and contract=='contract-long-3',(head,tree,csha,contract)   # git identities are 40 hex, sha256 is 64
def derive(src,name,edits):
    s=pathlib.Path(src).read_text(encoding='utf-8')
    for old,new in edits:
        assert s.count(old)==1,(name,s.count(old),old[:80])
        s=s.replace(old,new)
    p=dst/name
    p.write_text(s,encoding='utf-8',newline='\n')
    print('written',p,len(s),'bytes',hashlib.sha256(p.read_bytes()).hexdigest())
derive(launch_src,'akg-v100-r27-real2-launch.sh',[
    ('# Start the detached real-song sequence driver on the V100 host. The driver\n',
     '# Start the detached driver of the SECOND real-song sequence (real-r27-2, under the\n# readmission of audio-kg#230) on the V100 host. The driver\n'),
    ('DR=$E2E/tools/akg-v100-r27-real-run.sh','DR=$E2E/tools/akg-v100-r27-real2-run.sh'),
])
derive(post_src,'akg-v100-r27-real2-post.sh',[
    ('# After the real-song sequence driver has exited (V100):','# After the driver of the SECOND real-song sequence (real-r27-2) has exited (V100):'),
    ('3c0bae6510501ae4620eceed0d9d9c61b368fc99 983e2d3fb2ebf60df89cf1d09d4eeea9f5d13a12',head+' '+tree),
    ('c5d8e9db82c43c0bb8a1003a23fbf1ad5d343fe56a1f5c15604b72bee631a9b3 contract-long-2',csha+' '+contract),
])
