"""Derive the launch, fetch and post scripts of the paired <=120 s run at the
integration head (R28) from those of the long paired run (R27). Every anchor
must occur at least once; the script stops otherwise.
  usage: python patch-120-tools.py <_tmp dir>
"""
import sys,pathlib
d=pathlib.Path(sys.argv[1])
def derive(src,dst,pairs):
    s=(d/src).read_text(encoding='utf-8')
    for old,new in pairs:
        assert s.count(old)>=1,(src,s.count(old),old[:60])
        s=s.replace(old,new)
    (d/dst).write_text(s,encoding='utf-8',newline='\n')
derive('akg-v100-r27-long-launch.sh','akg-v100-r28-120-launch.sh',[
    ("Start the detached long-run driver","Start the detached driver of the paired <=120 s run"),
    ("R27=/home/cc/audio-kg-full-two-r10/operator/research-r27; E2E=$R27/e2e","R28=/home/cc/audio-kg-full-two-r10/operator/research-r28; E2E=$R28/e2e")])
derive('akg-v100-r27-long-fetch.sh','akg-v100-r28-120-fetch.sh',[
    ("one long run (R27 branch)","one paired <=120 s run (R28 branch)"),
    ("R=/home/cc/audio-kg-full-two-r10/operator/research-r27","R=/home/cc/audio-kg-full-two-r10/operator/research-r28")])
derive('akg-v100-r27-long-post.sh','akg-v100-r28-120-post.sh',[
    ("After the long-duration driver has exited","After the paired <=120 s driver has exited"),
    ("(the #228 S1 condition-6 amendment)","(the C.3 amendment carried forward)"),
    ("(S1 condition 7; akg-long-readback.py must be in e2e/tools)","(the operator readback; akg-long-readback.py must be in e2e/tools)"),
    ("R=/home/cc/audio-kg-full-two-r10/operator/research-r27; E=$R/e2e","R=/home/cc/audio-kg-full-two-r10/operator/research-r28; E=$R/e2e"),
    ("3c0bae6510501ae4620eceed0d9d9c61b368fc99 983e2d3fb2ebf60df89cf1d09d4eeea9f5d13a12 cf2624f94dac8a3aeeefee26a1e40e2f5ebb9799e7bed7c3fd41794beebc138a c5d8e9db82c43c0bb8a1003a23fbf1ad5d343fe56a1f5c15604b72bee631a9b3 contract-long-2",
     "914110e7952762cef3195e4e1aaea7bb0b69f237 3f8fc78fda3a4588a130fc3a66205b4225803de9 e72b718df11633122df7ac6334d8f7d6b8d0254514c541696859d21178343c13 a26cffe389691e26dd10329c0d5ecfef92bd7e869988a251ef5771ad0f09f10b contract-120")])
s=(d/'akg-v100-r28-120-post.sh').read_text(encoding='utf-8')
assert 'research-r27' not in s and '3c0bae6' not in s and 'contract-long-2' not in s
s=(d/'akg-v100-r28-120-launch.sh').read_text();assert 'research-r27' not in s and 'R27' not in s
s=(d/'akg-v100-r28-120-fetch.sh').read_text();assert 'research-r27' not in s
print('ok')
