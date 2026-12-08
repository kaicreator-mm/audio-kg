"""One command E07 processing, feedback and asset readback; no implicit next cohort."""
import pathlib,sys
import v02_e07_engineering as engine
import v02_e07_feedback_consume as consumer
import v02_extension_feedback_readback as readback
import v02_local_intake as i
P=pathlib.Path
if __name__=="__main__":
    w,ev,src,dst=map(P,sys.argv[1:5]);head,apin=sys.argv[5:7]
    i.need(not src.exists() and not dst.exists(),"fresh cycle destinations")
    engine.run(w,ev,src,head,(ev/"controller-admission.json").read_bytes(),apin)
    pin=i.digest((src/"result.private.json").read_bytes())
    consumer.run(w,src,dst,pin,head)
    readback.readback(src,dst,pin,head,"E07")
