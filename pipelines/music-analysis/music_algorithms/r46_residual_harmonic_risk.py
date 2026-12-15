"""Read-only native-clock harmonic-overlap risk observer, not vocal-purity truth."""
import hashlib
import math
import numpy as np

METHOD = "R46_RESIDUAL_HARMONIC_RISK_V1"

def _digest(x):
    return hashlib.sha256(x.tobytes(order="C")).hexdigest()

def _db(a, b):
    return 10 * math.log10((a + 1e-20) / (b + 1e-20))

def _q(x, p):
    return round(float(np.percentile(x, p)), 3)

def observe(mix, stem, *, rate, clock_id, mix_pcm_sha256, stem_pcm_sha256, intervals, read_only=False):
    """Intervals: first/last native center, contiguous 10ms F0 list and marks.
    Input PCM digests bind arrays, not external source/clock authorization.
    Caller must verify source/stem file provenance and native clock separately.
    Fixed heuristic; no positive vocal-purity or editing eligibility result.
    """
    def abstain(reason):
        return dict(state="ABSTAIN", reason=reason, method=METHOD, execution_authority=False,
                    vocal_truth=False, editable_regions=[])
    if read_only is not True:
        return abstain("READ_ONLY_REQUIRED")
    if type(rate) is not int or rate != 44100:
        return abstain("UNSUPPORTED_RATE")
    if not isinstance(clock_id, str) or not clock_id:
        return abstain("CLOCK")
    if not all(isinstance(a, np.ndarray) and a.dtype == np.dtype("<f4") and
               a.ndim == 2 and a.shape[1] == 2 and rate <= len(a) <= 300*rate
               for a in (mix, stem)) or mix.shape != stem.shape:
        return abstain("GEOMETRY")
    if _digest(mix) != mix_pcm_sha256 or _digest(stem) != stem_pcm_sha256:
        return abstain("PCM_HASH")
    if not isinstance(intervals, (list, tuple)) or not 1 <= len(intervals) <= 100:
        return abstain("INTERVALS")
    N=2646; L=8192; hop=441
    w=np.hanning(N)[:,None]; f=np.fft.rfftfreq(L,1/rate); band=(f>=70)&(f<=4000)
    out=[]; all_ratios=[]; total_flags=0; last=-1; total_centers=0
    for index, item in enumerate(intervals,1):
        if not isinstance(item,dict):
            return abstain("INTERVAL")
        a=item.get("first_center_frame"); b=item.get("last_center_frame")
        hz_list=item.get("f0_hz"); marks=item.get("marks")
        if type(a) is not int or type(b) is not int or not N//2<=a<=b<=len(mix)-N//2 or a<=last or (b-a)%hop:
            return abstain("INTERVAL_GEOMETRY")
        n=(b-a)//hop+1
        if not isinstance(hz_list,(tuple,list)) or len(hz_list)!=n or not all(type(hz) in (float,int) and math.isfinite(hz) and 70<=hz<=850 for hz in hz_list):
            return abstain("F0")
        if not isinstance(marks,(tuple,list)) or len(marks)<2 or not all(type(x) is int and a<=x<=b for x in marks) or any(x>=y for x,y in zip(marks,marks[1:])):
            return abstain("MARKS")
        total_centers+=n
        if total_centers>10000:
            return abstain("BUDGET")
        last=b
        ratios=[]; prominence=[]; overlaps=[]; flags=[]
        for k,hz in zip(range(a,b+1,hop),hz_list):
            lo=k-N//2; hi=lo+N
            vv=stem[lo:hi].astype(float); res=mix[lo:hi].astype(float)-vv
            if not np.isfinite(vv).all() or not np.isfinite(res).all():
                return abstain("NONFINITE")
            pv=(abs(np.fft.rfft(vv*w,n=L,axis=0))**2).sum(axis=1)
            pr=(abs(np.fft.rfft(res*w,n=L,axis=0))**2).sum(axis=1)
            mask=np.zeros_like(band)
            for h in range(1,9):
                if h*hz<=4000:
                    mask|=abs(f-h*hz)<=max(12,.02*h*hz)
            mask &= band
            ev=float(pv[mask].sum()); er=float(pr[mask].sum()); total=float(pr[band].sum())
            ratio=_db(er,ev); prom=er/(total+1e-20)
            ratios.append(ratio); prominence.append(prom)
            overlaps.append(_db(float((res**2).sum()),float((vv**2).sum())))
            flags.append(ratio>=-10 and prom>=.2)
        all_ratios.extend(ratios); total_flags+=sum(flags)
        out.append(dict(index=index,first_center_frame=a,last_center_frame=b,
                        start=round(a/rate,3),end=round(b/rate,3),centers=n,marks=len(marks),
                        median_f0=_q(hz_list,50),residual_harmonic_ratio_db_p50=_q(ratios,50),
                        p90=_q(ratios,90),residual_harmonic_fraction_p50=_q(prominence,50),
                        residual_total_ratio_db_p50=_q(overlaps,50),flagged_centers=sum(flags),
                        flag_fraction=round(sum(flags)/n,4),
                        disposition="SHARED_HARMONIC_RISK" if sum(flags)/n>=.25 else "INSUFFICIENT_TO_QUALIFY_VOCAL_PURITY"))
    return dict(state="OBSERVED",method=METHOD,clock_id=clock_id,rate=rate,frames=len(mix),
                mix_pcm_sha256=mix_pcm_sha256,stem_pcm_sha256=stem_pcm_sha256,
                intervals=len(out),marks=sum(x["marks"] for x in out),eligible_centers=total_centers,
                flagged_centers=total_flags,flag_fraction=round(total_flags/total_centers,4),
                risk_intervals=sum(x["disposition"]=="SHARED_HARMONIC_RISK" for x in out),
                ratio_p50=_q(all_ratios,50),details=out,vocal_truth=False,editable_regions=[],
                execution_authority=False,quality="NOT_ASSESSED",calibrated=False)
