"""Private I01E generated fixture execution through existing ACU transport.

No generalized discovery schema, external access, real media or route admission.
One operator-owned process, one fixed generated fixture, one private Store,
one serialized authority lock. The expected bundle cache is process-local;
restart with a nonempty store is deliberately refused (I01 recovery open).
"""
import copy
import sys
import threading
import numpy as np
import scipy
import acu_live_consumer as live
from acu_live_cancel import Cancelled, Lifecycle
from acu_replay_lifecycle import replay_existing
from r45_expression import NoteObservation, extract, observe_generated
from r45_local_render import render_relative, digest

SCOPE = "R45_I01E_PRIVATE_GENERATED_FIXTURE_ONLY"
ROUTE = "r45-i01e-generated-relative"
RUNTIME = dict(python="3.13.18",numpy="2.3.5",scipy="1.17.0")


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


class FixtureService:
    """Private harness for known execute calls, not a public MCP service."""

    def __init__(self, store, before_commit=None):
        need(".".join(map(str,sys.version_info[:3]))==RUNTIME["python"]
             and np.__version__==RUNTIME["numpy"] and scipy.__version__==RUNTIME["scipy"],
             "exact generated runtime")
        self.store=live.Store(store)
        need(not list(self.store.root.iterdir()),"fresh private store required")
        self._lock=threading.RLock()
        self._generation=1
        self._enabled=True
        self._expected=None
        self._committed=False
        self._before_commit=before_commit
        self.render_count=0
        self.put_count=0
        k=np.arange(live.N);a,b=24000,120000;u=(k-a)/(b-a)
        f=300*2**(22*np.sin(2*np.pi*u)/1200)
        self._guide=(.25*10**(2*np.sin(2*np.pi*u)/20)*
                     np.cos(2*np.pi*np.cumsum(f)/48000)).astype("<f4")
        self._source=(.22*np.cos(2*np.pi*200*k/48000)).astype("<f4")
        self._guide.flags.writeable=False;self._source.flags.writeable=False
        self._g=self._observe(self._guide,"guide",a,b)
        self._t=self._observe(self._source,"target",a,b)
        self._binding=dict(scope=SCOPE,route=ROUTE,source_sha256=digest(self._source),
                           guide_sha256=digest(self._guide),target_clock="targetclock",
                           guide_clock="guideclock",rate=48000,frames=live.N,channels=1,
                           support=[a,b],strength=1,runtime=dict(RUNTIME),
                           rights="OPERATOR_GENERATED_FIXTURE_ONLY")

    def _observe(self,x,role,a,b):
        return extract(NoteObservation(role,digest(x),role+"clock",role+"family",
                            "generated-pair",a,b,a,observe_generated(x,a,b)))

    def set_authority(self,generation,enabled):
        """Operator-local only; no RPC operation can modify authority.

        Authority changes serialize against the entire active request, incl
        the terminal decision. A change waiting on a request is not an
        already-effective revocation. Cancellation uses the independent
        existing Lifecycle lock; never acquire this lock from cancel.
        """
        with self._lock:
            need(type(generation) is int and generation>self._generation
                 and type(enabled) is bool,"monotonic generation")
            self._generation=generation;self._enabled=enabled

    def request(self):
        with self._lock:
            return dict(route=ROUTE,fixture="fixed",source_sha256=self._binding["source_sha256"],
                request=dict(binding=copy.deepcopy(self._binding),generation=self._generation))

    def _allowed(self,args):
        return self._enabled and live.old.dumps(args)==live.old.dumps(self.request())

    def _render(self,args,lifecycle):
        lifecycle.check()
        self.render_count+=1
        def pair(g,t):
            return self._allowed(args) and g==self._g.source and t==self._t.source
        def grant(b):
            return (self._allowed(args) and b.get("grant_ref")==str(self._generation)
                    and b.get("input_sha256")==self._binding["source_sha256"]
                    and b.get("guide_sha256")==self._binding["guide_sha256"]
                    and b.get("target_clock")==self._binding["target_clock"]
                    and b.get("guide_clock")==self._binding["guide_clock"]
                    and b.get("route")=="VARIABLE_PHASE_GAIN"
                    and b.get("protected")==[]
                    and b.get("proposal",{}).get("state")=="CANDIDATE")
        y,q=render_relative(self._source,self._g,self._t,strength=1,
                     target_clock="targetclock",guide_clock="guideclock",
                     grant_ref=str(self._generation),authorize_pair=pair,authorize_render=grant)
        lifecycle.check()
        need(q["state"]=="RENDERED_DEV_CANDIDATE" and len(y)==live.N
             and y.dtype==np.dtype("<f4") and digest(y)==q["output_sha256"]
             and digest(self._source)==self._binding["source_sha256"]
             and digest(self._guide)==self._binding["guide_sha256"],"render receipt")
        # Canonical JSON representation matches Store.get exactly, including
        # tuples converted to JSON arrays. Generation is execution authority,
        # not output identity: a later valid grant may replay the same bundle.
        receipt=live.old.decode(live.old.dumps(dict(scope=SCOPE,
              source_sha256=digest(self._source),output_sha256=digest(y),
              binding=self._binding,render=q)).encode())
        self._expected=(receipt,y.tobytes())

    def call(self,name,args=None,*,lifecycle=None):
        def response(state,**kw):
            return dict(format="audio-kg-r45-private-fixture/1",operation=name,
                        result=dict(state=state,quality_status="NOT_ASSESSED",**kw),
                        execution_authority=False,production_adoption=False,publication=False)
        if not isinstance(lifecycle,Lifecycle) or lifecycle.terminal:
            return response("BLOCKED",reason="fresh transport lifecycle required")
        with self._lock:
            try:
                lifecycle.check()
                if name!="execute" or type(args) is not dict or not self._allowed(args):
                    return response("BLOCKED",reason="exact current fixture grant required")
                if self._expected is None:self._render(args,lifecycle)
                receipt,pcm=self._expected
                ref=live.acu.digest(receipt)
                def auth(g,r):
                    return r==ref and g==args and self._allowed(g)
                if self._committed:
                    # Never call Store.put for an already committed reference.
                    q=replay_existing(self.store,receipt,pcm,lifecycle=lifecycle,
                                      grant=args,authorize=auth)
                    return response(q.pop("status"),**q)
                need(not list(self.store.root.iterdir()),"unexpected preexisting bundle")
                lifecycle.check()
                self.put_count+=1
                try:
                    actual=self.store.put(receipt,pcm,self._before_commit,lifecycle)
                    self._committed=True
                    need(actual==ref and self.store.get(ref)==(receipt,pcm),"commit readback")
                except (ValueError,OSError,RuntimeError,KeyError,TypeError):
                    # A failure after publication must not be mislabeled
                    # rollback; preserve the possible committed reference.
                    if (self.store.root/ref).exists():
                        self._committed=True
                        return response("FAILED",reconciliation_required=True,possible_committed_ref=ref)
                    raise
                return response("RENDERED",output_ref=ref,replayed=False)
            except Cancelled:
                return response("CANCELLED",reason="cancelled before terminal")
            except (ValueError,OSError,RuntimeError,KeyError,TypeError):
                return response("ROLLED_BACK",reason="generated execution refused before commit")
