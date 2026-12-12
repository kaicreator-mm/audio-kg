"""Same lag correlation law, explicit sliding-window comparator."""
import numpy as np
def lag_scores(segment,guide):
    candidates=np.lib.stride_tricks.sliding_window_view(segment,len(guide));norms=np.linalg.norm(candidates,axis=1)*np.linalg.norm(guide)
    return (candidates@guide)/np.maximum(norms,1e-12)
