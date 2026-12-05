"""Existing multitrack energy boundary selection; not labeled section truth."""
def boundary_candidates(by_frame,R):
    """Coincident arrangement-energy changes, not labeled sections."""
    ranked=[]
    for frame,changes in sorted(by_frame.items()):
        if len(changes)<2:continue
        score=sum(min(18.,abs(z["delta_db"])) for z in changes)
        ranked.append({"boundary_frame":frame,"start_frame":frame-2*R,"end_frame":frame+2*R,
                       "track_count":len(changes),"score":score,
                       "changes":[{"track":z["track"],"delta_db":z["delta_db"],"direction":z["direction"]} for z in sorted(changes,key=lambda z:z["track"])],
                       "state":"MULTITRACK_ENERGY_CHANGE_NOT_SECTION_TRUTH"})
    chosen=[]
    for z in sorted(ranked,key=lambda z:(-z["track_count"],-z["score"],-sum(abs(c["delta_db"]) for c in z["changes"]),z["boundary_frame"])):
        if all(abs(z["boundary_frame"]-v["boundary_frame"])>=4*R for v in chosen):
            chosen.append(z)
            if len(chosen)==8:break
    return sorted(chosen,key=lambda z:z["boundary_frame"])

