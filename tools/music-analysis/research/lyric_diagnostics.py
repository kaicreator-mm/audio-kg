"""Derive exploratory routing inputs from bounded, validated segment data."""
import collections,math,unicodedata
from paired_contracts import check
from lyric_route import route
def myanmar(c):
    n=ord(c)
    return 0x1000<=n<=0x109f or 0xaa60<=n<=0xaa7f or 0xa9e0<=n<=0xa9ff
def derive(segments,duration):
    check(type(duration) in (int,float) and math.isfinite(duration) and 0<duration<=600,'duration')
    check(isinstance(segments,list) and len(segments)<=1000,'segments')
    texts=[];spans=[];keys=[];prev=0.;raw_chars=0
    for s in segments:
        check(isinstance(s,dict) and {'start','end','text'}<=set(s) and isinstance(s['text'],str) and len(s['text'])<=20000,'segment')
        a,b=s['start'],s['end']
        check(type(a) in (int,float) and type(b) in (int,float) and math.isfinite(a) and math.isfinite(b) and 0<=a<=b<=duration and a>=prev,'segment time')
        prev=a
        raw_chars+=len(s['text']);check(raw_chars<=20000,'text budget')
        # All routing evidence uses the same eligible segment population:
        # positive-duration segments with NFC Unicode letters or marks.
        # Punctuation, symbols, digits and whitespace alone provide no
        # linguistic coverage, and cannot dilute the repetition denominator.
        nfc=unicodedata.normalize('NFC',s['text'])
        key=''.join(c for c in nfc if unicodedata.category(c)[0] in ('L','M'))
        if b>a and key:
            texts.append(nfc);spans.append((a,b));keys.append(key)
    chars=[c for key in keys for c in key]
    norms=collections.Counter(unicodedata.normalize('NFC',k.casefold()) for k in keys)
    total=end=0.
    for a,b in spans:total+=max(0.,b-max(a,end));end=max(end,b)
    return {'text':' '.join(texts),'target_chars':sum(myanmar(c) for c in chars),'letter_marks':len(chars),'nonempty_span_s':total,'duration_s':duration,'nonempty_segments':len(texts),'repeated_segments':sum(n-1 for n in norms.values())}
def compare(omni,whisper,duration):
    return route(derive(omni,duration),derive(whisper,duration) if whisper is not None else None)
