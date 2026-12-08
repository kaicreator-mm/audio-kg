"""R11 same-grid event comparison. No inferred section truth or independent votes."""
import bisect,collections,unittest
from v02_candidate_fusion import need
def observe(whole,prod,timbre):
    P,T=prod["rows"],timbre["rows"];N=whole["interval"][1]
    need(len(P)==len(T)>0 and [r[:2] for r in P]==[r[:2] for r in T] and P[0][0]==0 and P[-1][1]==N and all(a[1]==b[0] for a,b in zip(P,P[1:])),"same tiling")
    starts=[r[0] for r in P];marks=set()
    for route in ("raw_cqt","raw_stft"):
        for b in whole["novelty"][route]["boundaries"]:
            x=b["frame"];need(0<x<N,"native boundary")
            k=bisect.bisect_left(starts,x);choices=[j for j in (k-1,k) if 0<=j<len(starts)]
            j=min(choices,key=lambda j:(abs(starts[j]-x),j))
            if j>0:marks.add(j)
    rows=[];counts=collections.Counter()
    for j in range(1,len(P)):
        a,b=P[j-1],P[j];l=T[j]
        st=j in marks
        dy=None if None in a[2:]+b[2:] else any(abs(x-y)>=6 for x,y in zip(a[2:],b[2:]))
        sp=None if None in l[2:] else l[2]>=.25 or l[3]>=1.
        support=int(st)+int(dy is True)+int(sp is True);fused=support>=2
        rows.append([b[0],st,dy,sp,fused])
        counts["structure"]+=int(st);counts["fusion"]+=int(fused)
        counts["both"]+=int(st and fused);counts["structure_only"]+=int(st and not fused);counts["fusion_only"]+=int(fused and not st);counts["neither"]+=int(not st and not fused)
        counts["dynamics_unavailable"]+=int(dy is None);counts["spectral_unavailable"]+=int(sp is None)
        counts["all_three"]+=int(support==3);counts["shared_spectrum_only"]+=int(fused and not st)
    return dict(format="audio-kg-r11-aligned-events/1",interval=[0,N],rows=rows,summary=dict(transitions=len(rows),**dict(counts)),scope="CANDIDATE_COINCIDENCE_NOT_SECTION_TRUTH",truth="NOT_ASSESSED")
class Tests(unittest.TestCase):
    def fixture(self):
        w=dict(interval=[0,40],novelty={k:dict(boundaries=[dict(frame=11),dict(frame=20)]) for k in ("raw_cqt","raw_stft")})
        p=dict(rows=[[0,10,0.,0.],[10,20,7.,7.],[20,30,7.,7.],[30,40,0.,0.]])
        t=dict(rows=[[0,10,None,None],[10,20,.1,.1],[20,30,.1,.1],[30,40,.5,2.]])
        return w,p,t
    def test_comparison(self):
        z=observe(*self.fixture());self.assertEqual([z["summary"][k] for k in ("both","structure_only","fusion_only","neither")],[1,1,1,0]);self.assertEqual(z["summary"]["shared_spectrum_only"],1)
    def test_gap(self):
        w,p,t=self.fixture();t["rows"][3][2:]=[None,None];self.assertEqual(observe(w,p,t)["summary"]["spectral_unavailable"],1);self.assertEqual(observe(w,p,t)["summary"]["fusion_only"],0)
    def test_geometry(self):
        w,p,t=self.fixture();t["rows"][0][1]=9
        with self.assertRaises(ValueError):observe(w,p,t)
if __name__=="__main__":unittest.main(verbosity=2)
