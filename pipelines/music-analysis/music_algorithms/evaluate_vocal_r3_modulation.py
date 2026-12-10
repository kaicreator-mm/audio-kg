"""Known-answer F0 contours; actual source audio descriptor evaluation is separate."""
import numpy as np
from .vocal_pitch_modulation import describe,WINDOW,HOP,RATE

def run():
    rng=np.random.default_rng(37610);t=np.arange(WINDOW)*HOP/RATE;rows=[]
    for kind in ("steady","glide","vibrato","combined","octave"):
        for noise in (0.,5.,15.):
            for phase in (0.,1.7):
                c=np.zeros(WINDOW)
                if kind in ("glide","combined"):c+=200*t
                if kind in ("vibrato","combined"):c+=40*np.sin(2*np.pi*5.5*t+phase)
                if kind=="octave":c[30:]+=1200
                c+=rng.normal(0,noise,WINDOW)
                q=describe(220*2**(c/1200))
                rows.append({"kind":kind,"noise_cents":noise,"phase":phase,"evidence":q})
    return rows
