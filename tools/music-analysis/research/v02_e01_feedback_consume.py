"""E01 read-only feedback; reuse common B4 consumer with explicit cohort."""
import pathlib,sys,json,unittest
import v02_b4_feedback_consume as common
import v02_e01_engineering as engine
import v02_exposure_control as e
P=pathlib.Path
HEAD="f91625eb919ba5af4608060dfbd8b16704fdb438"
PIN="5c084d3b1f90b7dfc1ec486f93dfc5f43fa4f609c26a6a2a3550fe960c57fd66"
def run(w,root,dest,head):
    selected=engine.membership(w);z=e.load_pinned(root/"result.private.json",PIN)
    common.need(z["format"]=="audio-kg-r82-e01-engineering/1" and z["head"]==HEAD and z["membership_sha256"]==engine.PIN and z["partition_sha256"]==engine.PART and z["scope"]=="ENGINEERING_FEEDBACK_ONLY" and z["planned"]==20 and z["original100_unchanged"] is True and z["final_access"]==z["acceptedClaims"]==0 and z["independent_accuracy"]=="NOT_ASSESSED","E01 terminal")
    ns,failed=common.terminal_members(z,engine.STARTS)
    loaded=common.load_members(root,z,selected,ns,head=HEAD,cohort="E01_ENGINEERING",first=1,batch_id="e01",prior_clocks=0)
    common.consume(w,root,dest,PIN,head,loaded,batch_id="e01",cohort="E01_ENGINEERING",source_head=HEAD)
if __name__=="__main__":run(P(sys.argv[1]),P(sys.argv[2]),P(sys.argv[3]),sys.argv[4])
