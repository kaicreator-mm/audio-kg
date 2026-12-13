"""Generated E02 multi-guide relative expression proposals, never render authority."""
import math
import numpy as np
from .r45_expression import RelativeExpression, extract, propose

def fuse_generated(target, guides, *, expected_target_clock, authorize_pair, strength=1., generated_dev=False):
    """Guide tuples: (descriptor, expected clock, 21 explicit reliability weights).
    Every guide must be eligible; conflicting or uncovered regions abstain.
    No interpolation of missing support or absolute guide pitch/level transfer.
    """
    def refuse(reason, **details):
        return dict(state="ABSTAIN",reason=reason,execution_authority=False,**details)
    if generated_dev is not True:
        return refuse("GENERATED_SCOPE_REQUIRED")
    if not isinstance(target,RelativeExpression) or not isinstance(guides,(list,tuple)) or len(guides)>8:
        return refuse("INVALID_INPUT")
    if type(strength) not in (int,float) or not math.isfinite(strength) or not 0<=strength<=1:
        return refuse("INVALID_STRENGTH")
    try:
        if extract(target.source)!=target or target.source.role!="target" or target.source.clock_id!=expected_target_clock:
            return refuse("TARGET_BINDING")
    except (ValueError,TypeError):
        return refuse("TARGET_BINDING")
    if not guides:
        return dict(state="NO_REFERENCE",reason="EXPLICIT_TARGET_ONLY",execution_authority=False)
    pitches=[];levels=[];weights=[];shifts=[];ids=[];clocks=[]
    for item in guides:
        if not isinstance(item,(tuple,list)) or len(item)!=3:
            return refuse("GUIDE_BINDING")
        guide,clock,w=item
        if not isinstance(guide,RelativeExpression):
            return refuse("GUIDE_BINDING")
        g=guide.source
        if g.source_sha256 in ids or g.clock_id in clocks or g.clock_id==target.source.clock_id:
            return refuse("DUPLICATE_SOURCE_OR_CLOCK")
        try:
            ww=np.asarray(w,dtype=float)
            if ww.shape!=(21,) or not np.isfinite(ww).all() or np.any((ww<0)|(ww>1)) or not np.any(ww>0):
                return refuse("INVALID_WEIGHTS")
            # Verify pair authority even when requested strength is zero.
            p=propose(guide,target,strength=1.,expected_guide_clock=clock,
                      expected_target_clock=expected_target_clock,authorize_pair=authorize_pair)
        except (ValueError,TypeError,AttributeError):
            return refuse("GUIDE_BINDING")
        if p["state"] not in ("CANDIDATE","NO_CHANGE"):
            return refuse("PAIR_"+p["state"])
        ids.append(g.source_sha256);clocks.append(g.clock_id);weights.append(ww)
        pitches.append(p.get("pitch_delta_cents",(0.,)*21))
        levels.append(p.get("level_delta_db",(0.,)*21))
        shifts.append(p.get("onset_shift_samples",0))
    w=np.array(weights);pc=np.array(pitches);lv=np.array(levels)
    if np.any(w.sum(axis=0)<=0):
        return refuse("UNCOVERED_REGION")
    # Compare all supported opinions, including low weights: reliability alone
    # must not silently resolve a contradictory reference.
    for i in range(21):
        active=w[:,i]>0
        if np.ptp(pc[active,i])>25 or np.ptp(lv[active,i])>3:
            return refuse("REFERENCE_CONFLICT",grid_index=i)
    if max(shifts)-min(shifts)>960:
        return refuse("TIMING_CONFLICT")
    pitch=np.array(target.pitch_cents);level=np.array(target.level_db)
    pnew=pitch+strength*np.sum(w*pc,axis=0)/w.sum(axis=0)
    lnew=level+strength*np.sum(w*lv,axis=0)/w.sum(axis=0)
    pnew-=np.median(pnew);lnew-=np.median(lnew)
    dp=pnew-pitch;dl=lnew-level
    tw=w.mean(axis=1)
    shift=round(strength*float(np.average(shifts,weights=tw)))
    if np.max(np.abs(dp))>50 or np.max(np.abs(dl))>6 or abs(shift)>1920:
        return refuse("FUSED_CONTROL_OUTSIDE_BOUND")
    if strength==0 or (np.max(np.abs(dp))<1e-9 and np.max(np.abs(dl))<1e-9 and shift==0):
        return dict(state="NO_CHANGE",execution_authority=False)
    t=target.source;a,b=t.frames[0][0],t.frames[-1][0]
    return dict(state="CANDIDATE",target_sha256=t.source_sha256,target_clock=t.clock_id,
                guide_sha256s=tuple(ids),alignment_id=t.alignment_id,target_support=(a,b),
                sample_centers=tuple(round(a+i*(b-a)/20) for i in range(21)),
                pitch_delta_cents=tuple(map(float,dp)),level_delta_db=tuple(map(float,dl)),
                onset_shift_samples=shift,target_center_hz=target.center_hz,
                target_center_db=target.center_db,execution_authority=False,quality="NOT_ASSESSED")
