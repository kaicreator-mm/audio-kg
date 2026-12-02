"""Derive the second form of the operator readback of the paired <=120 s run from the form the
admission of #232 pinned (akg-long-readback.py, sha256 e75fb507...). The pinned form ran for the
long-duration batch; on this run it stopped at its first plan check, `ValueError: long plan`,
having read no arm and written nothing: it demands the long-360 profile and the two long fixture
hashes, and the run was made under contract-120 (standard-120, the 4 s and 96 s tracks). The
second form differs only in the plan-specific constants: the profile, the two sealed track
hashes, the scope text, the docstring and one comment; a `readback_tool` field names the
derivation. Every check, every recomputation and every printed figure are those of the pinned
form. Every anchor must occur exactly once. The pinned form and its failed log are kept.
  usage: python patch-120-readback2.py <LF text of the pinned form> <second form>
"""
import hashlib,pathlib,sys
src,dst=sys.argv[1:3]
s=pathlib.Path(src).read_bytes().decode('utf-8')
assert '\r' not in s,'the source must be the LF text'
PIN='e75fb5077b9580fbdbcab163da686cb89c484bd80509a29bd4c5b3cd1f626bad'
assert hashlib.sha256(s.encode('utf-8')).hexdigest()==PIN,'the source is not the pinned form'
def rep(old,new):
    global s
    assert s.count(old)==1,(s.count(old),old[:90])
    s=s.replace(old,new)
a=s.index('"""');b=s.index('"""',a+3)+3
DOC='''"""Operator readback of the paired <=120 s run at the integration head (admission condition 8
of audio-kg #232, second form).

Independent of the children's and the entry's own claims as far as files
allow: every number below is recomputed from the sealed plan, the arm roots
and the raw supervision and sample files. Read-only. Candidate artifacts only;
acceptedClaims=0. Torch allocator peaks are process-local, never device
figures. Component speedups are neither added nor multiplied.
The plan's own duration profile bounds every artifact check.

Second form. The first form (akg-long-readback.py, sha256 e75fb507...) was
made for the long-duration batch and pinned by the admission together with
this contract; run on this batch it stopped at its plan check with
`ValueError: long plan` before reading any arm (its log is kept as
readback-stdout.log): it requires the long-360 profile and the two long
fixture hashes, and this batch was made under contract-120 (standard-120,
the 4 s and 96 s tracks). This form differs from the pinned one only in the
plan-specific constants (the profile, the two sealed track hashes, the scope
text, this docstring and one comment) and in the `readback_tool` field. It is
derived by a recorded patch with asserted anchors; whether its readback stands
is for the actual-result review to judge.
  argv: <research dir> <label> <code head> <code tree> <plan sha> <config sha> <contract dir name>
"""'''
s=s[:a]+DOC+s[b:]
rep("require(plan['format']=='stage-major-synthetic/2' and d['profile']=='long-360','long plan')",
    "require(plan['format']=='stage-major-synthetic/2' and d['profile']=='standard-120','standard-120 plan')")
rep("require([(t['id'],t['sha256']) for t in plan['tracks']]==[('synthetic-a','5dcb5fb562e5b38563fb0d671014dd41cdcc43002a1c2ba7ed84fa607e969ea6'),('synthetic-b','83ae751539f315fed2f32e6d4a2e16ca4f410767554b67383830a89ed9c5252d')],'sealed long tracks')",
    "require([(t['id'],t['sha256']) for t in plan['tracks']]==[('synthetic-a','7d71410533945bcdcebec234f41771ce4abde777ca56e52db072a8a1ece9a63e'),('synthetic-b','dc1ed2c37f686f2392fb4f789277f2e20448e0fffceaafd2b56fcf847150c5e5')],'sealed <=120 s tracks')")
rep("'scope':'two synthetic long tracks (152 s and 360 s, synthetic-a and synthetic-b of the sealed long fixture manifest) processed whole under long-360; candidate artifacts; not accuracy, real songs or pipeline acceptance; whole-arm ratio only, component ratios neither added nor multiplied; first execution of the GPU phases at these durations'}",
    "'scope':'two synthetic <=120 s tracks (4 s and 96 s, synthetic-a and synthetic-b of the sealed fixture manifest of the integration head) processed whole under standard-120; candidate artifacts; not accuracy, real songs or pipeline acceptance; whole-arm ratio only, component ratios neither added nor multiplied; first paired GPU run at this head',\n     'readback_tool':'akg-120-readback.py, second form: the pinned akg-long-readback.py (e75fb507...) refused the standard-120 plan at its long-plan check before reading any arm'}")
rep("# every artifact rehashed under the long plan's own caps","# every artifact rehashed under the plan's own caps")
pathlib.Path(dst).write_bytes(s.encode('utf-8'))
assert '\r' not in s and hashlib.sha256(pathlib.Path(src).read_bytes()).hexdigest()==PIN
print('written',dst,len(s.encode('utf-8')),'bytes',hashlib.sha256(s.encode('utf-8')).hexdigest())
