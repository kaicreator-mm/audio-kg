"""Deterministic candidate summaries of the stored, quantized frame stream.
Not transcription or voiced-frame truth. Shared by producer and verifier.
"""
import math,statistics
HOP=512
SR=22050
def summarize(frames,duration):
    groups={}
    for t,f,e in frames:groups.setdefault(int(t),[]).append(f)
    windows=[{'start_s':t,'end_s':min(t+1,duration),'median_hz':statistics.median(fs),'span_semitones':12*math.log2(max(fs)/min(fs)),'samples':len(fs)} for t,fs in groups.items()]
    notes=[];current=None
    def finish():
        if current and current['count']>=5:
            notes.append({'midi':current['midi'],'start_s':current['start_s'],'end_s':min(duration,current['last_s']+HOP/SR),'frames':current['count']})
    for t,f,e in frames:
        m=int(round(69+12*math.log2(f/440)))
        if current and current['midi']==m and t-current['last_s']<=HOP/SR*1.6:
            current['last_s']=t;current['count']+=1
        else:
            finish();current={'midi':m,'start_s':t,'last_s':t,'count':1}
    finish()
    return notes,windows
