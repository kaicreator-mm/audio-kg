"""Deterministic synthetic sources for the stage-major end-to-end candidate.

Integer arithmetic only (no floats, no numpy, no random state), so the WAV
payloads are identical on any host and Python version. The manifest is written
as LF bytes for the same reason; a text-mode write would gain CRLF on a
translating host (G1 P2-2). Two layouts: the sealed <=120s pair and a long
pair; all tracks are stereo 44.1k PCM16. They are test signals, not music and
not a model accuracy reference. No real audio, models or network. Never
overwrite.
"""
import array,json,pathlib,sys,wave
from math import gcd
from stage_major import canonical,require,sha
P=pathlib.Path
RATE=44100
# (track id, seconds, layout); the sealed <=120s experiment uses SPECS, the
# whole-song qualification uses SPECS_LONG (same generator, longer inputs).
SPECS=(('synthetic-a',4,'short'),('synthetic-b',96,'song'))
SPECS_LONG=(('synthetic-a',152,'song'),('synthetic-b',360,'song'))
LAYOUTS={'sealed':SPECS,'long':SPECS_LONG}
LAYERS=('pad','bass','drums','lead')
PAD={'C':[262,330,392],'G':[247,294,392],'Am':[220,262,330],'F':[220,262,349]}
BASS={'C':65,'G':49,'Am':55,'F':87}
PROG_A=('C','G','Am','F');PROG_B=('Am','F','C','G')
def period(freq,amp):
    """One period of the R18 triangle wave at an integer frequency."""
    t=RATE//gcd(freq,RATE)
    return [((4*min((i*freq)%RATE,RATE-(i*freq)%RATE)*amp)//RATE)-amp for i in range(t)]
def tone(layer,start,seconds,freq,amp):
    """Add a tone in whole periods; phase follows the absolute sample index,
    so a section shifted by a whole number of seconds repeats exactly."""
    w=period(freq,amp);t=len(w);a=int(start*RATE);b=a+int(seconds*RATE);off=a%t;first=min(t-off,b-a)
    layer[a:a+first]=[x+y for x,y in zip(layer[a:a+first],w[off:off+first])];i=a+first
    while i+t<=b:layer[i:i+t]=[x+y for x,y in zip(layer[i:i+t],w)];i+=t
    if i<b:layer[i:b]=[x+y for x,y in zip(layer[i:b],w[:b-i])]
def voice(layer,start,seconds,freq,amp):
    """Harmonic tone: fundamental plus two quieter harmonics."""
    tone(layer,start,seconds,freq,amp);tone(layer,start,seconds,freq*2,amp//3);tone(layer,start,seconds,freq*3,amp//5)
def kick(layer,start,amp=7000):
    """Decaying 60 Hz thump, 0.2 s."""
    a=int(start*RATE);n=RATE//5
    for i in range(n):
        p=(i*60)%RATE;layer[a+i]+=((((4*min(p,RATE-p)*amp)//RATE)-amp)*(n-i))//n
def hat(layer,start,amp=2500):
    """Decaying deterministic hash noise, 0.04 s (not periodic across sections)."""
    a=int(start*RATE);n=RATE//25
    for i in range(n):layer[a+i]+=((((((a+i)*2654435761)&0xffffffff)>>19)-4096)*amp*(n-i))//(4096*n)
def beat(layers,t0,dur):
    for s in range(dur):kick(layers['drums'],t0+s);hat(layers['drums'],t0+s+.5)
def section_a(layers,t0,dur):
    """Chord pad, bass root and the beat; relative events depend only on t0."""
    for j in range(dur//4):
        c=PROG_A[j%4];s=t0+4*j
        for f in PAD[c]:voice(layers['pad'],s,4,f,2600)
        tone(layers['bass'],s,4,BASS[c],5000)
    beat(layers,t0,dur)
def section_b(layers,t0,dur):
    """Higher pad, bass, arpeggio lead and the same beat."""
    for j in range(dur//4):
        c=PROG_B[j%4];s=t0+4*j
        for f in PAD[c]:voice(layers['pad'],s,4,f*2,2000)
        tone(layers['bass'],s,4,BASS[c],5000)
        for k in range(8):voice(layers['lead'],s+k*.5,.5,PAD[c][k%3]*2,3000)
    beat(layers,t0,dur)
def intro(layers,t0,dur):
    for f in PAD['C']:voice(layers['pad'],t0,dur,f,2600)
    tone(layers['bass'],t0,dur,BASS['C'],4000)
    for s in range(0,dur,2):kick(layers['drums'],t0+s)
def song_plan(seconds):
    """intro, alternating 32 s A/B blocks, closing A. For 96 s this is exactly
    the sealed layout (intro 8, A 32, B 32, A' 24). Multiples of 4 s, >= 96."""
    require(seconds>=96 and seconds%4==0,'song layout needs a multiple of 4 s >= 96');plan=[('intro',intro,8)];t=8;a=True
    while t+32+24<=seconds:plan.append(('A' if a else 'B',section_a if a else section_b,32));t+=32;a=not a
    plan.append(("A'",section_a,seconds-t));return plan
def render(seconds,layout):
    """Return (left,right) int sample lists for one synthetic track."""
    layers={k:[0]*seconds*RATE for k in LAYERS}
    if layout=='short':intro(layers,0,seconds);beat(layers,0,seconds)
    elif layout=='song':
        t=0
        for _,fn,dur in song_plan(seconds):fn(layers,t,dur);t+=dur
    else:raise ValueError('layout')
    pad,lead=layers['pad'],layers['lead']
    left=[v+l*7//10 for v,l in zip(pad,lead)];right=[v*9//10+l for v,l in zip(pad,lead)]
    for buf in (left,right):
        for k in ('bass','drums'):buf[:]=[x+y for x,y in zip(buf,layers[k])]
    return [max(-32768,min(32767,v)) for v in left],[max(-32768,min(32767,v)) for v in right]
def write_wav(path,left,right):
    inter=array.array('h',[0]*(2*len(left)));inter[0::2]=array.array('h',left);inter[1::2]=array.array('h',right)
    if sys.byteorder!='little':inter.byteswap()
    with wave.open(str(path),'wb') as w:w.setparams((2,2,RATE,len(left),'NONE',''));w.writeframes(inter.tobytes())
def sections(seconds,layout):
    if layout=='short':return [{'name':'short','start_s':0,'end_s':seconds}]
    out=[];t=0
    for name,_,dur in song_plan(seconds):out.append({'name':name,'start_s':t,'end_s':t+dur});t+=dur
    return out
def generate(root,specs=SPECS):
    root=P(root);root.mkdir(mode=0o700);rows=[]
    for sid,seconds,layout in specs:
        left,right=render(seconds,layout);p=root/(sid+'.wav');write_wav(p,left,right)
        rows.append({'id':sid,'file':p.name,'sha256':sha(p),'bytes':p.stat().st_size,'frames':len(left),'sample_rate':RATE,'channels':2,'sample_width':2,'seconds':seconds,'layout':layout,'sections':sections(seconds,layout)})
    m={'format':'stage-major-synthetic-fixtures/1','synthetic_only':True,'integer_arithmetic_only':True,'generator_sha256':sha(__file__),'files':rows}
    (root/'manifest.json').write_bytes((canonical(m)+'\n').encode('utf-8'));return m   # bytes, not text: LF on every host
def verify(root):
    """Regenerate independently and compare every byte; the manifest alone proves nothing."""
    import tempfile
    root=P(root).resolve();m=json.loads((root/'manifest.json').read_text(encoding='utf-8'))
    specs=[(r['id'],r['seconds'],r['layout']) for r in m.get('files',[])]
    require(m.get('format')=='stage-major-synthetic-fixtures/1' and specs in (list(SPECS),list(SPECS_LONG)),'fixture manifest')
    with tempfile.TemporaryDirectory(dir=str(root.parent)) as t:
        again=generate(P(t)/'again',specs);require(canonical(again)==canonical(m),'fixture manifest drift')
        for r in m['files']:require(sha(root/r['file'])==sha(P(t)/'again'/r['file'])==r['sha256'],'fixture bytes drift: '+r['id'])
    return m
def load(root):
    """Pinned fixture paths by track id after a full regeneration check."""
    root=P(root).resolve();m=verify(root)
    return {r['id']:root/r['file'] for r in m['files']},sha(root/'manifest.json')
if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser();a.add_argument('action',choices=('generate','verify'));a.add_argument('--root',type=P,required=True);a.add_argument('--layout',choices=tuple(LAYOUTS),default='sealed');x=a.parse_args()
    m=generate(x.root,LAYOUTS[x.layout]) if x.action=='generate' else verify(x.root)
    print(canonical({'status':x.action.upper()+'_OK','manifest_sha256':sha(x.root/'manifest.json'),'files':{r['id']:r['sha256'] for r in m['files']}}))
