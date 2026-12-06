"""Conservative note and pitch-motion candidates from existing pYIN observations.

Fixed P05 frame geometry; no audio decoding, DSP, interpolation or note truth.
Candidate cells use hop-width intervals around analysis-frame centers.
"""
import math
from statistics import median

RATE, FRAME, HOP, COUNT = 16000, 2048, 512, 28


def _interval(group):
    return [group[0][0]-HOP//2, group[-1][0]+HOP//2]


def summarize(windows):
    """Return bounded candidate events and coverage, without joining missing frames."""
    if not isinstance(windows, list) or not 1 <= len(windows) <= 30:
        raise ValueError("bounded complete P05 windows required")
    notes, motion = [], []
    voiced_count = short_note_frames = 0
    for w, window in enumerate(windows):
        a = w*RATE
        if window["start_frame"] != a or window["end_frame"] != a+RATE:
            raise ValueError("window geometry")
        frames = window["frames"]
        if len(frames) != COUNT:
            raise ValueError("frame count")
        runs, run = [], []
        for i, f in enumerate(frames):
            start = a+i*HOP
            if (f["start_frame"] != start or f["end_frame"] != start+FRAME
                    or type(f["valid"]) is not bool):
                raise ValueError("frame geometry")
            hz = f["f0_hz"]
            if not f["valid"]:
                if hz is not None:
                    raise ValueError("invalid frame has F0")
                if run:
                    runs.append(run)
                    run = []
                continue
            if isinstance(hz, bool) or not isinstance(hz, (int, float)) or not math.isfinite(hz) or not 65 <= hz <= 1200:
                raise ValueError("invalid F0")
            cents = 1200*math.log2(hz/440) + 6900
            run.append((start+FRAME//2, cents))
            voiced_count += 1
        if run:
            runs.append(run)
        # Windows have unobserved cross-boundary gaps; never concatenate them.
        for run in runs:
            cs = [x[1] for x in run]
            if len(run) >= 3:
                motion.append(dict(interval=_interval(run), frame_count=len(run),
                    net_cents=cs[-1]-cs[0], span_cents=max(cs)-min(cs),
                    median_absolute_step_cents=median(abs(y-x) for x,y in zip(cs,cs[1:])),
                    state="CANDIDATE"))
            groups, group, last = [], [], None
            for item in run:
                midi = math.floor(item[1]/100+.5)
                if group and midi != last:
                    groups.append((last,group))
                    group = []
                group.append(item)
                last = midi
            if group:
                groups.append((last,group))
            for midi, group in groups:
                if len(group) < 3:
                    short_note_frames += len(group)
                    continue
                cs = [x[1] for x in group]
                notes.append(dict(interval=_interval(group), midi=midi,
                    frame_count=len(group), median_offset_cents=median(cs)-100*midi,
                    max_absolute_offset_cents=max(abs(c-100*midi) for c in cs),
                    state="CANDIDATE"))
    return dict(format="audio-kg-vocal-contour-candidates/1", sample_rate_hz=RATE,
        frame_length=FRAME, hop_length=HOP, minimum_run_frames=3,
        interval_semantics="hop cells around observed centers; not measured note onset or offset",
        observations=len(windows)*COUNT, voiced_frames=voiced_count,
        short_note_frames=short_note_frames, notes=notes, motion=motion,
        reference_quality="NOT_ASSESSED", acceptedClaims=0)
