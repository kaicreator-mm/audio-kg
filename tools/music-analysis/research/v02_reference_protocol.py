"""Predeclared task-specific reference cards, no labels or sample admission.
Thresholds here are evidence sufficiency, not target accuracy.
"""
from v02_local_intake import need,canonical,digest
SPLITS={"dev":12,"iteration":8,"locked_final":8}
# No independent reference is claimed by the design. Per split cards must
# bind concrete source groups and interval/reference pins before exposure.
def cards():
    return dict(format="audio-kg-r82-reference-protocol/1",planned_sources=SPLITS,
      scope="three predeclared 20s native-time windows per chosen source where supported; short scope explicit",
      selection="stratified group-disjoint deterministic allocation before predictions; no post-output label selection",
      labels="independent listener or qualified existing reference; model suggestions not independent truth",
      metrics={
        "chord":dict(unit="native_time_duration",labels="frozen common chord vocabulary; explicit N distinct from abstain",match="exact normalized label on intersecting reference/prediction intervals",min_groups=6,min_evaluated_seconds=240,denominator="all predeclared independently labeled paired scope; candidate abstain is not excluded",report=["correct_seconds","wrong_seconds","abstained_seconds","excluded_seconds","coverage","accuracy_on_labeled","accuracy_on_all_reference"],higher_is_better=["accuracy_on_all_reference"],pair="same source, native interval, reference and consumer"),
        "beat":dict(unit="reference_event",tolerance_seconds=0.07,match="one-to-one event matching within tolerance; report precision, recall, F1, half/double-rate separately",min_groups=6,min_reference_events=120,denominator="all predeclared independently labeled paired scope; unmatched reference and extra predictions counted",report=["matched_events","missed_events","extra_events","excluded_events","precision","recall","f1","half_double_diagnostic"],higher_is_better=["f1"],pair="same source, native interval, reference and consumer")
      },state="PROTOCOL_CANDIDATE_NO_CONCRETE_REFERENCE_FREEZE",final_claim="NOT_ASSESSED",acceptedClaims=0)
def evidence_status(metric,*,split,groups,evaluated_seconds=0,reference_events=0,independent=False,frozen=False,paired=False):
    c=cards();need(split in SPLITS and metric in c["metrics"],"reference scope")
    spec=c["metrics"][metric];need(type(groups)is int and 0<=groups<=SPLITS[split],"group denominator")
    need(type(evaluated_seconds) in (int,float) and 0<=evaluated_seconds<=SPLITS[split]*60 and type(reference_events)is int and reference_events>=0,"reference denominator")
    if not (independent is True and frozen is True and paired is True and groups>=spec["min_groups"]):return "NOT_ASSESSED"
    if metric=="chord" and evaluated_seconds<spec["min_evaluated_seconds"]:return "NOT_ASSESSED"
    if metric=="beat" and reference_events<spec["min_reference_events"]:return "NOT_ASSESSED"
    return "SUFFICIENT_FOR_SCOPED_COMPARISON_NOT_ACCURACY_PASS"
if __name__=="__main__":
    import json
    c=cards();print(json.dumps(dict(protocol=c,protocol_sha256=digest(canonical(c))),sort_keys=True))
