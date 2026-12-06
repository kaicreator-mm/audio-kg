"""Multiscale activity from existing aligned stem RMS rows.

Extract the established sap-stem-activity-recipe/2 numeric core; no decoding,
duplicate DSP, instrument identity or section truth. Input RMS is linear.
"""
import math
from collections import defaultdict
from music_algorithms.structure import boundary_candidates

ROLES = ("bass", "drums", "other", "vocals")


def aggregate(rows):
    total = sum(z["sample_values"] for z in rows)
    return dict(start_frame=rows[0]["start_frame"],
                end_frame=rows[-1]["end_frame"], sample_values=total,
                rms=math.sqrt(sum(z["rms"]**2*z["sample_values"] for z in rows)/total))


def measure(tracks, rate, start, end):
    """Compute inherited 1s/4s energy and +/-2s changes on a bounded source interval."""
    if (type(rate) is not int or rate <= 0 or type(start) is not int
            or type(end) is not int or not 0 <= start < end
            or end-start > 30*rate or set(tracks) != set(ROLES)):
        raise ValueError("bounded four-stem interval required")
    output, by_frame = {}, defaultdict(list)
    for role in ROLES:
        fine = tracks[role]
        expected = list(range(start,end,rate))
        if len(fine) != len(expected):
            raise ValueError("activity coverage")
        for lo, z in zip(expected,fine):
            hi=min(lo+rate,end)
            n=z["sample_values"];v=z["rms"]
            if (z["start_frame"]!=lo or z["end_frame"]!=hi or type(n) is not int
                    or n not in (hi-lo,2*(hi-lo)) or isinstance(v,bool)
                    or not isinstance(v,(int,float)) or not math.isfinite(v) or v<0):
                raise ValueError("activity row")
        if len({z["sample_values"]//(z["end_frame"]-z["start_frame"]) for z in fine}) != 1:
            raise ValueError("activity channel count drift")
        coarse=[aggregate(fine[i:i+4]) for i in range(0,len(fine),4)]
        peak=max(z["rms"] for z in fine)
        floor=max(1e-5,peak*.01)
        changes=[]
        for i in range(2,len(fine)-1):
            left=aggregate(fine[i-2:i]);right=aggregate(fine[i:i+2])
            if left["end_frame"]-left["start_frame"]!=2*rate or right["end_frame"]-right["start_frame"]!=2*rate:
                continue
            if max(left["rms"],right["rms"])<max(1e-5,.1*peak):
                continue
            contrast=20*math.log10(max(floor,right["rms"])/max(floor,left["rms"]))
            if abs(contrast)>=6:
                z=dict(boundary_frame=right["start_frame"],start_frame=left["start_frame"],
                       end_frame=right["end_frame"],before_rms=left["rms"],after_rms=right["rms"],
                       delta_db=contrast,direction="RISE" if contrast>0 else "FALL")
                changes.append(z)
                by_frame[z["boundary_frame"]].append(dict(z,track=role))
        chosen=[]
        for direction in ("RISE","FALL"):
            group=[]
            for z in sorted((z for z in changes if z["direction"]==direction),
                            key=lambda z:(-abs(z["delta_db"]),z["boundary_frame"])):
                if all(abs(z["boundary_frame"]-v["boundary_frame"])>=4*rate for v in group):
                    group.append(z)
                    if len(group)==2:break
            chosen.extend(group)
        output[role]=dict(peak_one_second_rms=peak,interval_rms=aggregate(fine)["rms"],
                          one_second=fine,four_second=coarse,
                          selected_changes=sorted(chosen,key=lambda z:z["boundary_frame"]))
    return dict(format="audio-kg-stem-activity-candidates/1",interval=[start,end],
                sample_rate_hz=rate,tracks=output,boundary_candidates=boundary_candidates(by_frame,rate),
                scope="bounded estimated-stem energy; not instrument or section truth",
                acceptedClaims=0)
