"""Generated-only event and timing integration; no automatic phonetic labels."""
import unittest
import numpy as np

from music_algorithms.r46_vocal_events import treat_generated
from music_algorithms.r46_microtiming import render_generated, generated_clock
from music_algorithms.r5_acoustic_defect_map import defect_map
from music_algorithms.r5_native_output_guard import pcm_pin
from music_algorithms.r5_refinement_plan import plan_refinement
from music_algorithms.r5_stem_recombination import recombine_preview
from music_algorithms.r5_vocal_song_packet import observe_song
from music_algorithms.test_r46_vocal_events import fixture as event_fixture
from music_algorithms.test_r46_microtiming import fixture as timing_fixture
from music_algorithms.test_r5_refinement_plan import acoustic, event, vocal

RATE=48000
EVENT=(105600,115200)
TIMING=(9600,86400)
ANCHORS=((30000,31920),(66000,64560))


def stereo(v):
    return np.column_stack((v,v)).astype('<f4')


def fixture(kind='breath'):
    mono=np.concatenate((timing_fixture(),event_fixture(kind)))
    t=np.arange(len(mono))/RATE
    other=np.column_stack((.025*np.sin(2*np.pi*330*t),
                           .024*np.sin(2*np.pi*440*t+.3))).astype('<f4')
    return mono,other


def event_stage(x,kind='breath'):
    event=dict(kind=kind,support=EVENT,annotation='EXPLICIT_GENERATED_EVENT')
    protect=((0,EVENT[0]),(EVENT[1],len(x)))
    pin=pcm_pin(x)
    def binding(q):
        return (q['source_sha256']==pin and q['clock_id']=='generated-event'
                and q['support']==EVENT and q['protected']==protect
                and q['kind']==kind and q['scope']=='GENERATED_ONLY' and q['gain_db']==-6.)
    return treat_generated(x,event=event,protected=protect,clock_id='generated-event',
                           expected_sha256=pin,authorize_event=binding,generated_dev=True)


def timing_stage(x,*,clock_id=None,anchors=ANCHORS,protected=None):
    pin=pcm_pin(x);clock=generated_clock(x,RATE)
    p=protected if protected is not None else [[0,TIMING[0]],[TIMING[1],len(x)]]
    def binding(q):
        return (q['source_sha256']==pin and q['clock_id']==clock
                and q['support']==list(TIMING)
                and q['anchors']==[list(z) for z in anchors] and q['protected']==p
                and q['scope']=='GENERATED_ONLY' and q['route']=='WSOLA')
    return render_generated(x,rate=RATE,clock_id=clock if clock_id is None else clock_id,
                            expected_sha256=pin,support=TIMING,anchors=anchors,
                            protected=p,authorize=binding,generated_dev=True)


def preview(x,z,o,spans):
    v=stereo(x);revised=stereo(z);m=v+o;n=len(x)
    protection=[];cur=0
    for a,b in spans:
        if cur<a:protection.append([cur,a])
        cur=b
    if cur<n:protection.append([cur,n])
    return recombine_preview(m,v,o,revised,rate=RATE,clock_id='fixture-native',
            expected_pins={k:pcm_pin(a) for k,a in
                dict(mix=m,vocal=v,accompaniment=o,revised_vocal=revised).items()},
            footprint=spans,editable=spans,protected=protection,unknown=[])


class VocalEventTimingChain(unittest.TestCase):
    def test_breath_then_fresh_observation_and_timing(self):
        x,o=fixture()
        y,r=event_stage(x)
        self.assertEqual(r['state'],'RENDERED_GENERATED',r)
        self.assertGreater(r['band_reduction_db'],3)
        first,w=preview(x,y,o,[list(EVENT)])
        self.assertEqual(w['state'],'CONSISTENT_UNQUALIFIED',w)
        a=defect_map(first,RATE,expected_pcm_sha256=pcm_pin(first),clock_id='fresh-intermediate')
        b=observe_song(first,RATE,expected_mix_sha256=pcm_pin(first),clock_id='fresh-intermediate',
                       vocal=stereo(y),other=o,expected_stem_hashes=[pcm_pin(stereo(y)),pcm_pin(o)])
        self.assertEqual(b['state'],'OBSERVATION')
        self.assertEqual(b['source_pcm_sha256'],w['output_pcm_sha256'])
        bundle=plan_refinement(a,b)
        self.assertEqual(bundle['state'],'HOLD')
        # B02 lacks independent phonetic truth even on this labeled fixture.
        self.assertFalse(bundle['edit_eligible'])
        held={h['capability']:h for h in bundle['proposal']['held']}
        self.assertIn('VOCAL_DYNAMICS',held)
        self.assertTrue(all(e['origin']=='B02' for e in held['VOCAL_DYNAMICS']['evidence']))
        z,t=timing_stage(y)
        self.assertEqual(t['state'],'RENDERED_GENERATED',t)
        self.assertEqual(t['transient_error_samples'],[0,0])
        for src,dst in ANCHORS:
            self.assertEqual(z[dst-481:dst+482].tobytes(),y[src-481:src+482].tobytes())
        self.assertEqual(z[EVENT[0]:EVENT[1]].tobytes(),y[EVENT[0]:EVENT[1]].tobytes())
        out,receipt=preview(x,z,o,[list(TIMING),list(EVENT)])
        self.assertEqual(receipt['state'],'CONSISTENT_UNQUALIFIED',receipt)
        self.assertFalse(receipt['edit_eligible'])
        original=stereo(x)+o
        self.assertEqual(out[TIMING[1]:EVENT[0]].tobytes(),original[TIMING[1]:EVENT[0]].tobytes())
        self.assertEqual(out[:TIMING[0]].tobytes(),original[:TIMING[0]].tobytes())
        self.assertEqual(out[EVENT[1]:].tobytes(),original[EVENT[1]:].tobytes())
        print('breath attenuation',r['band_reduction_db'],'timing residual',t['transient_error_samples'],
              'output peak',receipt['output_peak']['conservative_peak_db'],
              'closure drift',receipt['residual_drift_max_abs'])

    def test_ambiguous_breath_is_not_promoted(self):
        x,_=fixture('ambiguous')
        out,r=event_stage(x)
        self.assertEqual(r['reason'],'EVENT_CLASS_CONFLICT')
        self.assertEqual(out.tobytes(),x.tobytes())

    def test_consonant_is_not_treated(self):
        x,_=fixture('sibilance')
        out,r=event_stage(x,'consonant')
        self.assertEqual(r['reason'],'PROTECTED_OR_UNKNOWN_CLASS')
        self.assertEqual(out.tobytes(),x.tobytes())

    def test_stale_clock_after_breath_refuses_timing(self):
        x,_=fixture()
        y,r=event_stage(x)
        self.assertEqual(r['state'],'RENDERED_GENERATED')
        out,t=timing_stage(y,clock_id=generated_clock(x,RATE))
        self.assertEqual(t['reason'],'CLOCK_BINDING')
        self.assertEqual(out.tobytes(),y.tobytes())

    def test_unmarked_anchor_and_protected_timing(self):
        x,_=fixture()
        for kwargs,reason in ((dict(anchors=()),'UNKNOWN_ANCHORS'),
                              (dict(protected=[[29000,31000]]),'PROTECTED_SUPPORT')):
            out,r=timing_stage(x,**kwargs)
            self.assertEqual(r['reason'],reason)
            self.assertEqual(out.tobytes(),x.tobytes())

    def test_vocal_dynamics_origin_is_not_mix_dynamics(self):
        m=event('dynamics',[0,100])
        b=[event(f,[100,200],'b'*64,'fixture-child') for f in ('phrasing','dynamics')]
        r=plan_refinement(acoustic(-2,[m]),vocal(events=b))
        self.assertEqual(r['state'],'HOLD')
        p=r['proposal']['held']
        self.assertEqual(len(p),1)
        self.assertEqual(p[0]['capability'],'VOCAL_DYNAMICS')
        self.assertEqual(len(p[0]['evidence']),2)
        self.assertEqual(r['manifest']['held'][0]['candidate_family'],'Nectar')
        self.assertEqual(r['manifest']['rows'],[])
        self.assertEqual(plan_refinement(acoustic(-2,[m]),vocal())['state'],'NO_CHANGE')


if __name__=='__main__':unittest.main()
