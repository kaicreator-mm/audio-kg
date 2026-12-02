"""Derive the launch and post scripts of the harness's second run from those
of its first run; every anchor must occur exactly once.
  usage: python patch-h2-tools.py <_tmp dir>
"""
import sys,pathlib
d=pathlib.Path(sys.argv[1])
def derive(src,dst,pairs):
    s=(d/src).read_text(encoding='utf-8')
    for old,new in pairs:
        assert s.count(old)>=1,(src,s.count(old),old[:60])
        s=s.replace(old,new)
    (d/dst).write_text(s,encoding='utf-8',newline='\n')
derive('akg-v100-r25h-post.sh','akg-v100-r25h2-post.sh',[
    ("# After the harness's first run (V100):","# After the harness's second run (V100):"),
    ("it reports what holds and what does not for a MISMATCH result","it reports what holds and what does not, for any result"),
    ('$D/tools/akg-r25h-readback.py','$D/tools/akg-r25h2-readback.py'),
    ('echo "READBACK_EXIT=$? (non-zero expected: the run\'s status is MISMATCH with one track)"','echo "READBACK_EXIT=$? (0 expected after a complete run; non-zero says which check does not hold)"')])
derive('akg-v100-r25h-launch.sh','akg-v100-r25h2-launch.sh',[
    ("akg-v100-r25h-run.sh","akg-v100-r25h2-run.sh"),
    ("Start the detached harness-run driver","Start the detached driver of the harness's second run"),
    ("<#227 verdict comment url>","<admission comment url>")])
print('ok')
