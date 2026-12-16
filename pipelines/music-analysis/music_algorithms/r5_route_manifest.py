"""C02 route adaptation inventory and immutable proposal join, never a grant."""
import hashlib
import json
import math

# A01 exact existing implementation pins. Only the scalar route supports
# native 44.1/48 kHz mixed stereo without a new geometry adapter.
ROUTES = {
    'MIX_LINKED_SCALAR_GAIN': ('Ozone', 'r46_mix_headroom.py', '4463d2a50f7324e18a39e0b4df138a3b17f58a51', 'render_generated', 'NATIVE_STEREO', 'GENERATED_ONLY'),
    'MIX_LOCAL_PEAK': ('Ozone', 'r49_native_peak.py', '708e6960c9c0e2d5c41a9d63b5bbc0e1c5466d19', 'render_fixture', 'NATIVE_STEREO', 'HISTORICAL_G12_ONLY'),
    'VOCAL_PITCH': ('Melodyne', 'r46_pitch_routes.py', 'a7b993ce10c0872579abd28b053ec17e1b34fe4b', 'compare_generated', 'MONO_STEM_48K', 'GENERATED_ONLY'),
    'VOCAL_FORMANT': ('Melodyne', 'r46_timbre_control.py', 'de5d135b62c568c3f328ac6e57afaeda3e0c6bd8', 'restore_generated', 'MONO_STEM_48K', 'GENERATED_ONLY'),
    'VOCAL_TIMING': ('Melodyne', 'r46_microtiming.py', '706e49007ee98ce70e684f42b1c5c0fd93208951', 'render_generated', 'MONO_STEM_48K', 'GENERATED_ONLY'),
    'VOCAL_DYNAMICS': ('Nectar', 'r46_expression_dynamics.py', '829ae865a9f508966d5d4b58dcef46f42cadb1a9', 'shape_generated', 'MONO_STEM_48K', 'GENERATED_ONLY'),
    'VOCAL_BREATH': ('Nectar', 'r46_vocal_events.py', '30d3ec92933ba75d6f5e43b63b00068aa389df52', 'treat_generated', 'EXPLICIT_VOCAL_EVENT', 'GENERATED_ONLY'),
    'VOCAL_DYNAMICS_EQ': ('Nectar', 'r46_linked_dynamic_eq.py', 'b464a94e93bcb7cc60f8e9842be6011656108036', 'render_generated', 'STEREO_48K', 'GENERATED_ONLY'),
    'MIX_COMPRESSION': ('Nectar', 'r46_adaptive_compression.py', 'e3016517b515db8067da951343c1783cd2467827', 'compare_generated', 'STEREO_48K', 'GENERATED_ONLY'),
    'DROPOUT_REPAIR': ('RX', 'r46_spectral_repair.py', '4d34d62e056ab9329d517e912defa06f81150bf1', 'render_generated', 'EXPLICIT_DROPOUT_48K', 'GENERATED_ONLY'),
    'DRY_VOCAL_RECOVERY': ('RX', 'vocal_dry_stem_restore.py', '669d11708546537848388b9d914d7008eee46ca7', 'cancel_reflections,cancel_leakage', 'CALIBRATED_REFERENCE', 'EXPLICIT_DEV_ONLY'),
    'MIX_STEM_UNMASK': ('Ozone', 'r46_stem_unmask.py', '69a31f7184de97e71b0c99cbef452fee896d55c8', 'render_generated', 'ALIGNED_INDEPENDENT_STEMS', 'GENERATED_ONLY'),
}


def seal(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, allow_nan=False).encode()).hexdigest()


def pin(x):
    return isinstance(x, str) and len(x) == 64 and all(c in '0123456789abcdef' for c in x)


def build_manifest(proposal, acoustic):
    """Join a C01 proposal to exact B01 evidence, not to execution authority.

    Source geometry/protection/route pins are retained. The inherited scalar
    renderer has a 0.2 dB meter margin, so a changed parameter requires replan.
    No raw audio, synthetic flag promotion, or arbitrary proof callback.
    """
    p = dict(proposal)
    pid = p.pop('proposal_id')
    if not pin(pid) or seal(p) != pid or p['schema'] != 'r5-c01-symbolic-v1':
        raise ValueError('PROPOSAL_PIN')
    if p['execution_authority'] is not False or p['edit_eligible'] is not False:
        raise ValueError('PROPOSAL_ONLY')
    if p['acoustic_pin'] != seal(acoustic):
        raise ValueError('ACOUSTIC_PIN')
    geom = p['geometry']; n = geom['frames']; rate = geom['rate']
    src = p['source_pcm_sha256']; clock = p['clock_id']
    if (not pin(src) or not isinstance(clock, str) or not clock or
            type(rate) is not int or rate not in (44100, 48000) or
            type(n) is not int or not rate <= n <= 300*rate or geom['channels'] != 2 or
            any(p[k] != acoustic[k] for k in ('source_pcm_sha256','clock_id','geometry'))):
        raise ValueError('SOURCE_GEOMETRY')
    if len(p['nodes']) > 4 or p['decision'] not in ('HOLD','NO_CHANGE') or (p['decision']=='NO_CHANGE' and p['nodes']):
        raise ValueError('PROPOSAL_CONTRACT')
    rows = []
    seen = set()
    for node in p['nodes']:
        cid = node['id']; cap = node['capability']
        if cid in seen or node['state'] != 'PROPOSAL_ONLY_HOLD':
            raise ValueError('NODE_CONTRACT')
        seen.add(cid)
        row = dict(node_id=cid,capability=cap,source_pcm_sha256=src,clock_id=clock,geometry=geom,
                   support=node['support'],halo=node['halo'],parameters=node['parameters'],
                   state='HOLD',actual_edit_eligible=False,execution_authority=False)
        if cap not in ROUTES:
            row['reason']='NO_PINNED_ADAPTER'
        else:
            family, path, blob, entrypoint, input_kind, scope = ROUTES[cap]
            row.update(family=family,implementation=dict(path=path,blob=blob,entrypoint=entrypoint),
                       input_kind=input_kind,inherited_scope=scope,
                       reason='ACTUAL_ROUTE_QUALIFICATION_REQUIRED')
            if cap == 'MIX_LINKED_SCALAR_GAIN':
                if node['support'] != [0,n] or node['halo'] != [0,n] or node['depends_on']:
                    raise ValueError('SCALAR_FOOTPRINT')
                m=acoustic['peak_measurement']; param=node['parameters']
                if m['pcm_sha256']!=src or any(m[k]!=geom[k] for k in ('rate','frames','channels')):
                    raise ValueError('PEAK_BINDING')
                peak=m['conservative_peak_db']; target=param['ceiling_db']; gain=param['proposed_gain_db']; budget=param['max_abs_gain_db']
                if any(type(x) not in (float,int) or not math.isfinite(x) for x in (peak,target,gain,budget)) or not -6<=target<=-1 or not 0<=budget<=3 or not -budget<=gain<=0:
                    raise ValueError('SCALAR_PARAMETERS')
                # Exact inherited proposal policy (r46_mix_headroom.propose).
                required=0. if peak<=target-.1 else -max(0.,peak-target+.2)
                row['adapter_parameters']=dict(required_gain_db=required,requested_gain_db=gain,meter_margin_db=.2)
                if required < -budget: row['reason']='ADAPTER_GAIN_CAP'
                elif not math.isclose(gain,required,rel_tol=0,abs_tol=1e-8): row['reason']='REPLAN_PARAMETER_DRIFT'
                row['required_evidence']=['current runtime and implementation pins','reviewed scalar-relative protection baseline','native output and peak comparison','actual route qualification receipt']
        rows.append(row)
    held=[]
    for h in p['held']:
        cap=h['capability']
        route=ROUTES.get(cap)
        held.append(dict(capability=cap,reason=h['reason'],candidate_family=route[0] if route else None,
                         candidate_blob=route[2] if route else None,state='HOLD',actual_edit_eligible=False))
    out=dict(schema='r5-c02-manifest-draft-v1',proposal_id=pid,source_pcm_sha256=src,clock_id=clock,geometry=geom,
             state='HOLD' if p['decision']=='HOLD' or rows else 'NO_CHANGE',rows=rows,held=held,
             families={f:'NO_ACTUAL_QUALIFICATION' for f in ('Melodyne','RX','Nectar','Ozone')},
             runtime_pins=None,actual_qualification_receipts=[],actual_edit_eligible=False,execution_authority=False)
    out['manifest_id']=seal(out)
    return out
