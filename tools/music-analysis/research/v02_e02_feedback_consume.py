"""E02 dual-output read-only feedback, actual terminal pin supplied by controller."""
import pathlib,sys
import v02_b4_feedback_consume as common
import v02_e02_engineering as engine
import v02_exposure_control as e
P=pathlib.Path
HEAD="88cf6cc2436a27f56501406e0e366c630b4a7602"
def run(w,root,dest,pin,head):
    selected=engine.membership(w);z=e.load_pinned(root/"result.private.json",pin)
    common.need(z["format"]=="audio-kg-r82-e02-engineering/1" and z["head"]==HEAD and z["membership_sha256"]==engine.PIN and z["partition_sha256"]==engine.PART and z["scope"]=="ENGINEERING_FEEDBACK_ONLY" and z["planned"]==20 and z["original100_unchanged"] is True and z["final_access"]==z["acceptedClaims"]==0 and z["independent_accuracy"]=="NOT_ASSESSED","E02 terminal")
    ns,failed=common.terminal_members(z,engine.STARTS)
    loaded=common.load_members(root,z,selected,ns,head=HEAD,cohort="E02_ENGINEERING",first=1,batch_id="e02",prior_clocks=0)
    common.consume(w,root,dest,pin,head,loaded,batch_id="e02",cohort="E02_ENGINEERING",source_head=HEAD)
if __name__=="__main__":run(P(sys.argv[1]),P(sys.argv[2]),P(sys.argv[3]),sys.argv[4],sys.argv[5])
