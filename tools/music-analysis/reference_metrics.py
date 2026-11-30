"""Offline synthetic-tested metric primitives; no acquisition, scoring authority or KG admission."""
import unicodedata,collections

def clips(duration_ms):
    """Four fixed non-overlapping 20s intervals, centered in four time strata.
    No model output or audio data used. Short tracks need a separate protocol."""
    if type(duration_ms)!=int or duration_ms<80000:raise ValueError('four 20s clips require duration >=80s')
    out=[]
    for i in range(4):
        left=i*duration_ms//4;right=(i+1)*duration_ms//4
        start=left+(right-left-20000)//2
        out.append((start,start+20000))
    return out

def normalize(s):
    if not isinstance(s,str):raise ValueError('text must be Unicode')
    return ''.join(c for c in unicodedata.normalize('NFC',s) if not c.isspace() and not unicodedata.category(c).startswith('P'))

def text_score(ref,pred):
    """Minimum Levenshtein distance, deterministic ties: diagonal, deletion, insertion.
    Empty normalized references excluded from CER and separately reported."""
    a,b=normalize(ref),normalize(pred)
    if len(a)>20000 or len(b)>20000 or len(a)*len(b)>25_000_000:raise ValueError('edit distance budget')
    if not a:
        return {'reference_chars':0,'edits':None,'substitutions':None,'deletions':None,'insertions':None,'cer':None,'empty_reference_nonempty_prediction':bool(b),'empty_reference_prediction_chars':len(b)}
    # Tuple (cost, substitutions, deletions, insertions); only two rows.
    row=[(j,0,0,j) for j in range(len(b)+1)]
    for i,c in enumerate(a,1):
        new=[(i,0,i,0)]
        for j,d in enumerate(b,1):
            v=row[j-1];q=int(c!=d);diagonal=(v[0]+q,v[1]+q,v[2],v[3])
            v=row[j];deletion=(v[0]+1,v[1],v[2]+1,v[3])
            v=new[-1];insertion=(v[0]+1,v[1],v[2],v[3]+1)
            new.append(min((diagonal,deletion,insertion),key=lambda x:x[0]))
        row=new
    cost,s,d,i=row[-1]
    return {'reference_chars':len(a),'edits':cost,'substitutions':s,'deletions':d,'insertions':i,'cer':cost/len(a),'empty_reference_nonempty_prediction':False,'empty_reference_prediction_chars':0}

def paired_text_scores(pairs,backends=('whisper','omni')):
    """Pairs must be externally authenticated first; this is only a metric.
    Require both exact predictions for each unique unit, no cherry-picking by backend."""
    if not isinstance(pairs,list) or not 1<=len(pairs)<=50 or not backends or len(set(backends))!=len(backends):raise ValueError('bounded pair set')
    seen=set();results={b:[] for b in backends}
    for p in pairs:
        if set(p)!={'unit','reference','predictions'} or not isinstance(p['unit'],str) or not p['unit'] or p['unit'] in seen or not isinstance(p['predictions'],dict) or set(p['predictions'])!=set(backends):raise ValueError('exact pair selection')
        seen.add(p['unit'])
        for b in backends:results[b].append(text_score(p['reference'],p['predictions'][b]))
    report={}
    for b,rows in results.items():
        n=sum(r['reference_chars'] for r in rows);e=sum(r['edits'] or 0 for r in rows)
        report[b]={'reference_chars':n,'edits':e,'micro_cer':e/n if n else None,**{k:sum(r[k] or 0 for r in rows) for k in ('substitutions','deletions','insertions')},'empty_reference_units':sum(not r['reference_chars'] for r in rows),'nonempty_on_empty_units':sum(r['empty_reference_nonempty_prediction'] for r in rows),'prediction_chars_on_empty_units':sum(r['empty_reference_prediction_chars'] for r in rows)}
    return {'paired_units':len(seen),'normalization':'NFC_strip_whitespace_punctuation_v1','scores':report,'acceptedClaims':0}

STATES={'TRIAD','NO_CHORD','OUTSIDE_VOCAB','AMBIGUOUS','NOT_APPLICABLE','UNANNOTATED'}
def interval_rows(rows,duration_ms,labels,reference):
    if not isinstance(rows,list) or len(rows)>10000:raise ValueError('interval budget')
    previous=0
    for r in rows:
        fields={'start_ms','end_ms','label'}|({'state'} if reference else set())
        if not isinstance(r,dict) or set(r)!=fields:raise ValueError('interval fields')
        a,b=r['start_ms'],r['end_ms']
        if type(a)!=int or type(b)!=int or not previous<=a<b<=duration_ms:raise ValueError('invalid or overlapping intervals')
        previous=b
        label=r['label']
        if reference:
            state=r['state']
            if state not in STATES or (state=='TRIAD' and label not in labels) or (state!='TRIAD' and label is not None):raise ValueError('reference applicability')
        elif label is not None and label not in labels:raise ValueError('candidate vocabulary')
    return rows

def harmonic_scores(reference,windows,duration_ms,labels):
    """Full window contained in one annotation interval only; no midpoint truth.
    Non-applicable/ambiguous/unannotated and crossing windows separate exclusions.
    No precision/accuracy assertion about other cultures or chord vocabularies."""
    if type(duration_ms)!=int or duration_ms<=0 or len(labels)!=24 or len(set(labels))!=24 or any(not isinstance(l,str) or not l for l in labels):raise ValueError('fixed triad vocabulary')
    labels=set(labels)
    refs=interval_rows(reference,duration_ms,labels,True);wins=interval_rows(windows,duration_ms,labels,False)
    counts=collections.Counter();by=collections.Counter();j=0
    for w in wins:
        a,b=w['start_ms'],w['end_ms'];guess=w['label']
        while j<len(refs) and refs[j]['end_ms']<=a:j+=1
        if j==len(refs) or not (refs[j]['start_ms']<=a<b<=refs[j]['end_ms']):
            counts['excluded_unbound_or_crossing']+=1;continue
        r=refs[j];state=r['state'];by[state]+=1
        if state=='TRIAD':
            counts['eligible_triad']+=1
            if guess is None:counts['triad_abstained']+=1
            elif guess==r['label']:counts['triad_correct']+=1
            else:counts['triad_wrong']+=1
        elif state in ('NO_CHORD','OUTSIDE_VOCAB'):
            counts['negative_windows']+=1
            counts['negative_false_label' if guess is not None else 'negative_abstention']+=1
        else:counts['excluded_'+state.lower()]+=1
    n=counts['eligible_triad'];correct=counts['triad_correct'];wrong=counts['triad_wrong'];negative=counts['negative_windows'];false=counts['negative_false_label']
    div=lambda a,b:a/b if b else None
    return {'windows':len(wins),'reference_state_windows':dict(sorted(by.items())),'counts':dict(sorted(counts.items())),'triad_accuracy_including_abstention':div(correct,n),'triad_coverage':div(correct+wrong,n),'triad_accuracy_when_labeled':div(correct,correct+wrong),'label_precision_including_negative_windows':div(correct,correct+wrong+false),'negative_false_label_rate':div(false,negative),'acceptedClaims':0}
