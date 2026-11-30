"""Research-only paired score and reference coverage; no authority to score real clips."""
import collections
from paired_contracts import exact_pairs,check,digest,chord_time
from reference_metrics import normalize,paired_text_scores

def lyrics(units,refs,predictions,backends,tracks):
    check(set(tracks)==set(units) and all(digest(v) for v in tracks.values()),'track binding')
    x=exact_pairs(units,refs,predictions,backends)
    for row in x['pairs']:
        if refs[row['unit']]['state']=='TEXT':
            check(bool(normalize(row['reference'])),'empty normalized TEXT')
    by=collections.defaultdict(list)
    for row in x['pairs']:by[tracks[row['unit']]].append(row)
    all_scores=paired_text_scores(x['pairs'],backends)['scores'] if x['pairs'] else {}
    track_scores=[paired_text_scores(rows,backends)['scores'] for rows in by.values()]
    report={}
    for b in backends:
        valid=[s[b]['micro_cer'] for s in track_scores if s[b]['micro_cer'] is not None]
        report[b]={'micro':all_scores.get(b),'macro_track_cer':sum(valid)/len(valid) if valid else None,'scored_tracks':len(valid)}
    return {'expected_units':len(units),'eligible_units':len(x['pairs']),'excluded':x['excluded'],'scores':report,'acceptedClaims':0}
def harmony(refs,preds,durations,labels):
    check(0<len(durations)<=50 and set(refs)==set(preds)==set(durations),'exact units')
    c=collections.Counter()
    for u in sorted(durations):c.update(chord_time(refs[u],preds[u],durations[u],labels))
    pos=sum(c[k] for k in ('triad_correct_ms','triad_wrong_ms','triad_abstain_ms'))
    neg=c['negative_abstain_ms']+c['negative_false_label_ms']
    div=lambda a,b:a/b if b else None
    return {'time_ms':sum(c.values()),'counts':dict(c),'triad_accuracy':div(c['triad_correct_ms'],pos),'coverage':div(c['triad_correct_ms']+c['triad_wrong_ms'],pos),'negative_false_rate':div(c['negative_false_label_ms'],neg),'acceptedClaims':0}
