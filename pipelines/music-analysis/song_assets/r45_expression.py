"""R02P: note-local relative expression descriptors and bounded controls.

Consumes source-clock observations, not raw identity or guide PCM. The caller
must resolve actual rights, observation validity, score/word and note alignment.
The generated monocomponent observation adapter reuses B01, not a new F0 route.
No rendering, acoustic identity claim, or general route admission.
"""
from dataclasses import dataclass
import hashlib
import math
from statistics import median
import numpy as np

RATE = 48000
GRID = tuple(i/20 for i in range(21))
MAX_GAP = .15


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def digest(pcm):
    return hashlib.sha256(pcm.tobytes()).hexdigest()


@dataclass(frozen=True)
class NoteObservation:
    role: str
    source_sha256: str
    clock_id: str
    family: str
    alignment_id: str
    start: int
    stop: int
    anchor: int
    frames: tuple   # (absolute sample center, F0 Hz, RMS amplitude)


@dataclass(frozen=True)
class RelativeExpression:
    source: NoteObservation
    center_hz: float
    center_db: float
    pitch_cents: tuple
    level_db: tuple
    onset_fraction: float
    coverage: float


def observe_generated(pcm, start, stop):
    """B01 Hilbert observation for bounded generated monocomponent tests only."""
    from music_algorithms import vocal_pitch_l1 as b01
    b01.validate(pcm)
    need(type(start) is int and type(stop) is int and
         0 <= start < stop <= len(pcm) and 24000 <= stop-start <= 144000,
         "generated support")
    rows = b01.observe(pcm,start,stop)
    need(rows is not None, "B01 observation refused")
    result = []
    for sample, hz in rows:
        k = int(sample)
        rms = float(np.sqrt(np.mean(pcm[k-240:k+240].astype(float)**2)))
        result.append((k, float(hz), rms))
    return tuple(result)


def extract(obs):
    need(isinstance(obs, NoteObservation) and obs.role in ("guide", "target"),
         "expression observation role")
    need(isinstance(obs.source_sha256,str) and len(obs.source_sha256)==64 and
         all(c in "0123456789abcdef" for c in obs.source_sha256) and
         all(isinstance(x,str) and 0<len(x)<=256 for x in
             (obs.clock_id,obs.family,obs.alignment_id)), "source/clock binding")
    need(all(type(x) is int for x in (obs.start,obs.stop,obs.anchor)) and
         0<=obs.start<obs.stop and 24000<=obs.stop-obs.start<=144000 and
         0<=obs.anchor and abs(obs.start-obs.anchor)<=4800,"note/anchor geometry")
    need(type(obs.frames) is tuple and 12<=len(obs.frames)<=1000,"observation count")
    prev = obs.start-1
    positions, cents, levels = [], [], []
    duration=obs.stop-obs.start
    for row in obs.frames:
        need(type(row) is tuple and len(row)==3,"observation row")
        t,f,r=row
        need(type(t) is int and prev<t<obs.stop and t>=obs.start,"monotonic support")
        need(type(f) in (int,float) and math.isfinite(f) and 80<=f<=600 and
             type(r) in (int,float) and math.isfinite(r) and .01<=r<=1,
             "invalid or unvoiced observation")
        positions.append((t-obs.start)/duration)
        cents.append(1200*math.log2(f))
        levels.append(20*math.log10(r))
        prev=t
    need(positions[0]<=.12 and positions[-1]>=.88 and
         max(b-a for a,b in zip(positions,positions[1:]))<=MAX_GAP,
         "insufficient contiguous coverage")
    # Only interpolate the interior common support; no extrapolated edges.
    # The fixed grid uses the observed extent of this note, not whole audio.
    center=median(cents); level=median(levels)
    need(max(abs(x-center) for x in cents)<=100 and
         max(abs(x-level) for x in levels)<=12,"unstable expression")
    span=positions[-1]-positions[0]
    query=[positions[0]+u*span for u in GRID]
    pitch=np.interp(query,positions,np.array(cents)-center)
    env=np.interp(query,positions,np.array(levels)-level)
    # Recenter on the common output grid, so duration/sampling differences
    # do not change the target's note center or relative level baseline.
    pitch-=np.median(pitch);env-=np.median(env)
    return RelativeExpression(obs,2**(center/1200),level,
        tuple(map(float,pitch)),tuple(map(float,env)),
        (obs.start-obs.anchor)/duration,span)


def propose(guide, target, *, strength, expected_guide_clock, expected_target_clock,
            authorize_pair):
    """Return note-relative control proposal, never a render command.

    Trusted caller must resolve actual alignment/role/rights. Different source
    clocks are intentional; match explicit clock IDs and alignment lineage.
    One note per invocation. No extrapolation, guide PCM, absolute pitch or
    level copied. Return abstention rather than clipping an excessive plan.
    """
    need(isinstance(guide,RelativeExpression) and isinstance(target,RelativeExpression),
         "relative descriptors required")
    # Recompute from frozen observations, preventing hand-built curve bypass.
    need(extract(guide.source)==guide and extract(target.source)==target,
         "descriptor integrity")
    g,t=guide.source,target.source
    need(g.role=="guide" and t.role=="target" and g.source_sha256!=t.source_sha256
         and g.alignment_id==t.alignment_id and g.clock_id==expected_guide_clock
         and t.clock_id==expected_target_clock,"role/clock/alignment binding")
    need(type(strength) in (int,float) and math.isfinite(strength) and 0<=strength<=1,
         "strength")
    try:ok=callable(authorize_pair) and authorize_pair(g,t) is True
    except Exception:ok=False
    if not ok:return dict(state="BLOCKED",reason="pair authority unresolved")
    pitch=np.array(target.pitch_cents)
    level=np.array(target.level_db)
    dp=strength*(np.array(guide.pitch_cents)-pitch)
    dl=strength*(np.array(guide.level_db)-level)
    duration=t.stop-t.start
    shift=round(strength*(guide.onset_fraction-target.onset_fraction)*duration)
    if np.max(abs(dp))>50 or np.max(abs(dl))>6 or abs(shift)>1920:
        return dict(state="ABSTAIN",reason="control outside bounded DEV envelope")
    # Medians can change when blending two median-zero curves. Recenter
    # final curves before reporting actual correction; recheck final bounds.
    pnew=pitch+dp; pnew-=np.median(pnew)
    lnew=level+dl; lnew-=np.median(lnew)
    dp=pnew-pitch;dl=lnew-level
    if np.max(abs(dp))>50 or np.max(abs(dl))>6:
        return dict(state="ABSTAIN",reason="recentered control outside envelope")
    if strength==0 or (np.max(abs(dp))<1e-9 and np.max(abs(dl))<1e-9 and shift==0):
        return dict(state="NO_CHANGE",reason="neutral relative control")
    # Only mapped interior centers. Preserve actual target observation extent.
    a,b=t.frames[0][0],t.frames[-1][0]
    samples=tuple(round(a+u*(b-a)) for u in GRID)
    return dict(state="CANDIDATE",target_sha256=t.source_sha256,
        target_clock=t.clock_id,guide_sha256=g.source_sha256,alignment_id=t.alignment_id,
        target_support=(a,b),sample_centers=samples,pitch_delta_cents=tuple(map(float,dp)),
        level_delta_db=tuple(map(float,dl)),target_center_hz=target.center_hz,
        target_center_db=target.center_db,onset_shift_samples=shift,
        execution_authority=False,quality="NOT_ASSESSED")
