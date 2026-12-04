"""Scoped SAP consumption of a completed R29 stage-major arm.
The original R29 coordinator/guards/admission remain responsible for execution.
This bridge consumes existing pinned bytes only; never dispatches a GPU worker
or invents an arm report. No automatic source acquisition or new scheduler."""
from pathlib import Path
import sap,lifecycle,catalog,unified
from shared_pipeline import stage_major_engine as engine

def consume(run,db,source_id,source,work,x,config,assets,*,dest,semantic_runner=None,alignment_scope=None):
    sap.need(isinstance(run,engine.Run),"verified R29 Run required")
    source=Path(source);content=sap.file_sha(source)
    sap.need(content==assets.content and content in run.tracks,"R29 source unavailable")
    sap.need(assets.resume_package is None,"R29 source must use verified serving artifacts")
    sap.need(assets.stage_major_origin is None,"one R29 source binding")
    if alignment_scope is not None:
        from live_alignment import LiveAlignmentScope
        sap.need(isinstance(alignment_scope,LiveAlignmentScope) and alignment_scope.run is run,"live alignment scope")
        assets.alignment_scope=alignment_scope
    track=run.tracks[content]
    assets.stage_major_origin={"format":"sap-stage-major-origin/1","engine":engine.ENGINE,"original_git":run.git,
        "original_plan":run.plan,"original_config_sha256":run.config_sha256,"original_report_sha256":run.report_sha256,
        "source_sha256":content,"artifacts":{k:v[1] for k,v in track["artifacts"].items()},
        "observations":{k:sap.digest(sap.canonical(v)) for k,v in track["observations"].items()},
        "scope":"REPLAY_OF_SEALED_ARM","new_gpu_inference":False}
    with engine.serving(run):
        result=lifecycle.run_track(db,source_id,source,work,x,config,assets,dest=dest,semantic_runner=semantic_runner)
    # Native producer receipt only exists for a successful original return.
    # A partial package is useful but does not qualify a completed R29 serving.
    if result["producer_error"] is None:
        row=db.execute("select run_plan,run_config_sha256,git_head,git_tree from engine_provenance where content_sha=? and source_id=? and engine=?",(content,source_id,engine.ENGINE)).fetchone()
        sap.need(row==(run.plan,run.config_sha256,run.git["head"],run.git["tree"]),"R29 provenance binding")
    return result
