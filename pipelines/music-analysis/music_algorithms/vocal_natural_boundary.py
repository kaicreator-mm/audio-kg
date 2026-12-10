"""Evaluate existing acoustic onset proposals against verified timed labels.
No phone recognition, training, or use of label content to generate blind events.
"""
from fractions import Fraction
from math import lcm
from .vocal_boundary_reference import HTK_HZ, parse_htk, boundary_score

RATE = 16000
EDGE = 512  # existing vocal_acoustic_onset.detect support on both sides
TOL_MS = (25, 50, 100)


def evaluate_events(reference, prediction_samples, *, analysis_frames):
    """Exact time mapping; primary score retains all annotated internal boundaries.

    The equal-spacing comparator is explicitly oracle-conditioned on reference
    span and interval count. Its use is diagnostic, never a blind competitor.
    """
    if type(analysis_frames) is not int or not 1024 <= analysis_frames <= 480000:
        raise ValueError('analysis geometry')
    if reference['clock_hz'] != HTK_HZ:
        raise ValueError('reference clock')
    expected = round(Fraction(reference['frames'] * RATE, reference['sample_rate']))
    if analysis_frames != expected:
        raise ValueError('resampling length')
    a, b = reference['covered_ticks']
    intervals = reference['intervals']
    if not intervals or a != intervals[0][0] or b != intervals[-1][1]:
        raise ValueError('reference span')
    refs = reference['internal_boundaries']
    if refs != [r[0] for r in intervals[1:]]:
        raise ValueError('reference boundary inventory')
    if any(type(t) is not int or not EDGE <= t <= analysis_frames-EDGE or (t-EDGE)%256 for t in prediction_samples) or any(x>=y for x,y in zip(prediction_samples,prediction_samples[1:])):
        raise ValueError('onset grid/support')
    # Use exact integer common clock for HTK ticks, PCM samples and rational
    # equal spacing. No rounding of reference or candidate boundaries.
    count=len(intervals);clock=lcm(HTK_HZ*count,RATE,1000)
    ht=clock//HTK_HZ;st=clock//RATE
    lo,hi=a*ht,b*ht
    rr=[t*ht for t in refs]
    pp=[t*st for t in prediction_samples]
    inside=[t for t in pp if lo<t<hi]
    equal=[lo+(hi-lo)*i//count for i in range(1,count)]
    edge_excluded=sum(not EDGE*st<=t<=(analysis_frames-EDGE)*st for t in rr)
    routes={}
    for name,events in [('blind_acoustic_onset',inside),('oracle_count_span_equal',equal)]:
        rows={}
        for ms in TOL_MS:
            q=boundary_score(rr,events,ms*(clock//1000))
            matched={r for r,p in q['pairs']}
            classes={}
            for i,t in enumerate(rr):
                key=(intervals[i][2],intervals[i+1][2])
                c=classes.setdefault(key,[0,0]);c[0]+=1;c[1]+=int(t in matched)
            rows[str(ms)]=q|{'matched_mae_ms':None if q['matched_mae_ticks'] is None else q['matched_mae_ticks']*1000/clock,'reference_label_pair_recall_counts':[{'left':k[0],'right':k[1],'reference':v[0],'matched':v[1]} for k,v in sorted(classes.items())]}
        routes[name]=rows
    return {'clock_hz':clock,'reference_coverage':reference['coverage'],'covered_clock_ticks':[lo,hi],'reference_boundaries':len(rr),'reference_outside_detector_support':edge_excluded,'blind_candidates_total':len(pp),'blind_candidates_outside_annotated_interior':len(pp)-len(inside),'routes':routes,'scope':'UNLABELED_BOUNDARY_AGREEMENT_NOT_PHONE_ACCURACY'}


def evaluate_pcm(pcm, labels, *, source_rate, detector=None):
    import numpy as np
    from .resampling import resample_pcm
    if detector is None:
        from .vocal_acoustic_onset import detect as detector
    if not isinstance(pcm,np.ndarray) or pcm.ndim!=2 or pcm.shape[1]!=1 or pcm.dtype!=np.dtype('<f4') or len(pcm)>30*source_rate:
        raise ValueError('bounded native mono PCM')
    ref=parse_htk(labels,sample_rate=source_rate,frames=len(pcm))
    y,recipe=resample_pcm(pcm,source_rate,RATE)
    events=detector(y[:,0]);q=evaluate_events(ref,[x['sample'] for x in events],analysis_frames=len(y))
    return q|{'resample':recipe,'native_frames':len(pcm),'native_rate':source_rate,'analysis_frames':len(y),'detector_events':events,'acceptedClaims':0,'production_adoption':False}
