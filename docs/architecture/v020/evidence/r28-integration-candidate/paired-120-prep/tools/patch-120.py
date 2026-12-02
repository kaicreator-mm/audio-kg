"""Derive the driver of the paired <=120 s run at the integration head (R28,
contract-120, fixtures-120) from the driver of the long paired run at the R27
head. Every anchor must occur exactly once; the script stops otherwise.
Only identities, paths and the words that name them change.
  usage: python patch-120.py <long-run driver> <r28 driver>
"""
import sys,pathlib
src,dst=sys.argv[1:3]
s=pathlib.Path(src).read_text(encoding='utf-8')
HEADER='''#!/usr/bin/env bash
# Paired <=120 s run on V100 at the integration head: the paired end-to-end
# synthetic run on the two sealed <=120 s tracks (4 s, 96 s) under the
# standard-120 plan (stage-major-synthetic/2), on the R28 branch at its
# sealed code head, under the mandatory conditions of its own admission. Not
# to be started before that admission. Why this run: the earlier paired
# <=120 s run (e2e-r23-3) was made at the R23 head; every one of the fifteen
# pinned scripts and four shared_pipeline modules have changed since, and the
# current bytes have shown whole-input equality across arms on the GPU only
# at 152 s and 360 s.
# Derived from the driver of the long paired run; only identities, paths and
# the words that name them changed.
#   1 exact identity: the clone is already at CODE_HEAD (no checkout, no fetch,
#     no download, no install); the sealed contract and fixtures are
#     re-hashed from real bytes; a mismatch is a refusal, not a result
#   2 stage-major arm first, then original-isolated; one arm per entry
#     invocation; sequential; units retired / GPU idle / locks free / RAM and
#     disk checked between arms; a failing second arm is a kept result, not a
#     retry trigger
#   3 warm-up = the completed cpu-only-validation-120; its NUMBA_CACHE_DIR
#     ($R/scratch/numba-cache) is kept unchanged for both measured arms. If
#     the cache changed since that validation, one fresh cpu-validate pass runs
#     first. The listing, size and a content digest of the cache are recorded
#     before and after every arm; any change during the first arm means a
#     cold-cache asymmetry: the pairing is invalid and the second arm is not
#     started. No --warmup, no full-arm warm-up.
#   4 sealed per-phase limits of the contract, unchangeable (the entry)
#   5 the four public locks, taken non-blocking by the entry itself for each
#     arm and held through its foreground completion (the entry runs in this
#     driver's foreground; the driver is started detached on the host with a
#     pid file so that a local disconnect cannot kill a measured arm); three
#     idle readings before each model phase (inside the entry); MT must have
#     no active or scheduled work before the first arm; a held lock, busy or
#     unknown host means no dispatch
#   6 evidence kept per arm and per phase by the entry, then compare
#   7 the operator readback is a separate script after this one
#   8 any failure stops the run; no retry, no fallback, no parameter change
# Every step is gated on the previous exit code.
#   usage (on the host): bash <this file> "<admission comment url>" <label>
#   rehearsal:           PRECHECK_ONLY=1 bash <this file> none precheck-<n>
#     runs the host-state, idle, lock and identity code on the real host and
#     stops before any warm-up or arm; its files carry the precheck label.
'''
i=s.index('# Long-duration run on V100, second attempt:');j=s.index('set -ux\n')
s=HEADER+s[j:]
def rep(old,new,count=1):
    global s
    assert s.count(old)==count,('anchor count',s.count(old),old[:70])
    s=s.replace(old,new)
rep("R=/home/cc/audio-kg-full-two-r10/operator/research-r27\n","R=/home/cc/audio-kg-full-two-r10/operator/research-r28\n")
rep("CODE_HEAD=3c0bae6510501ae4620eceed0d9d9c61b368fc99; CODE_TREE=983e2d3fb2ebf60df89cf1d09d4eeea9f5d13a12","CODE_HEAD=914110e7952762cef3195e4e1aaea7bb0b69f237; CODE_TREE=3f8fc78fda3a4588a130fc3a66205b4225803de9")
rep("CONTRACT=$R/contract-long-2   # the seal at the fixed head; contract-long (the first seal) stays untouched and unrun","CONTRACT=$R/contract-120       # the standard-120 seal at the integration head; contract-long stays untouched and unrun on the GPU")
rep("FIXTURES=/home/cc/audio-kg-full-two-r10/operator/research-r25/fixtures-long-2   # the long fixtures both seals verified","FIXTURES=$R/fixtures-120   # the <=120 s pair, regenerated with this head's generator at the seal (same WAV bytes as the R23 fixtures)")
rep("VALID=$R/cpu-only-validation-long-3   # the warm-up (CPU phases only), made under that contract","VALID=$R/cpu-only-validation-120   # the warm-up (CPU phases only), made under that contract")
rep("CSHA=c5d8e9db82c43c0bb8a1003a23fbf1ad5d343fe56a1f5c15604b72bee631a9b3","CSHA=a26cffe389691e26dd10329c0d5ecfef92bd7e869988a251ef5771ad0f09f10b")
rep("PSHA=cf2624f94dac8a3aeeefee26a1e40e2f5ebb9799e7bed7c3fd41794beebc138a","PSHA=e72b718df11633122df7ac6334d8f7d6b8d0254514c541696859d21178343c13")
rep("FSHA=060bd5388ba57c6e812c38c7b2e6795f959456647f424646b5d361d4e18aefa2","FSHA=d51fc5464ffeea575155d172f3949e228661da092c2b3cd084bd35b2d3b34e1a")
rep("VSHA=3334be2e33049702c680f76754692d6823341c2135787cc03789a9272e37f666","VSHA=a2baceb29f7a28a477e1f739894d1c6bad6b974b1a62c6153363d3138e2a63a8")
rep("GSHA=15e72b97fe3bcc65146b18de200864a3c01785898e0d46cecfdf6738b38792b9","GSHA=e16a9eb66a313ee82687e96fedda3973a22d96f8e4cecb63e720a2ee33d88547")
rep('WAVS="5dcb5fb562e5b38563fb0d671014dd41cdcc43002a1c2ba7ed84fa607e969ea6 83ae751539f315fed2f32e6d4a2e16ca4f410767554b67383830a89ed9c5252d"','WAVS="7d71410533945bcdcebec234f41771ce4abde777ca56e52db072a8a1ece9a63e dc1ed2c37f686f2392fb4f789277f2e20448e0fffceaafd2b56fcf847150c5e5"')   # both taken from fixtures-120-verify.json, never typed
rep('[ "$(sha256sum "$R/repo/tools/music-analysis/research/stage-major-fixture-manifest-long.json" | cut -d\' \' -f1)" = "$FSHA" ] || abort "repository fixture manifest pin"\n',
    '# The repository copies of the sealed config, plan and fixture manifest were committed after CODE_HEAD, so they\n# are not in this clone; the controller recomputed their blobs at the review head (equal to CSHA, PSHA and FSHA).\n# The contract and the fixtures on the host are pinned by the hashes above.\n')
rep("# The repository copies of the sealed config and plan were committed in adc61fb (the review head), after CODE_HEAD,\n# so they are not in this clone; their blobs there equal CSHA and PSHA (recomputed by the\n# controller from adc61fb on 2026-12-02). The contract on the host is pinned by CSHA and PSHA above.\n","")
rep('abort "sealed long WAV pin"','abort "sealed WAV pin"')
rep("unchanged since cpu-only-validation-long-3: that validation is the warm-up","unchanged since cpu-only-validation-120: that validation is the warm-up")
pathlib.Path(dst).write_text(s,encoding='utf-8',newline='\n')
print('written',dst,len(s),'bytes')
