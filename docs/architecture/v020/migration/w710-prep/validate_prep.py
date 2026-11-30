"""Offline draft structural validation, not the deployed migration compiler."""
import json,pathlib,sys
import inventory as inv
HERE=pathlib.Path(__file__).resolve().parent
sys.path.insert(0,str(inv.ROOT/'pipelines/knowledge-migration'))
import target_contracts as tc
def need(x,msg):
    if not x:raise ValueError(msg)
def lines(p):
    return [l.split('|') for l in p.read_text().splitlines() if l and not l.startswith('#')]
def tokens(s):
    a=s.split(',');need(a and len(a)==len(set(a)) and all(tc.token(x) for x in a),'bad tokens');return set(a)
def validate(root=HERE):
    d=json.loads((root/'inventory.json').read_text())
    need(d==inv.build(),'frozen inventory mismatch')
    r,_,_,pilot,_=inv.load(inv.ROOT)
    known=tc.registry();known.update(tc.registry(tc.HERE/'w23-concepts.tsv'))
    draft=tc.registry(root/'w8-priority-concepts.tsv')
    need(not set(draft)&set(known),'draft concept collision on accepted W23 base')
    known.update(draft)
    uses=tc.authority_registry(root/'w8-priority-authority.tsv')
    maps={};seen_targets=set();used_uses=set();selected={};stats={'variants':0,'conditions':0}
    for i,role,scope,tags,target,inputs,variants in lines(root/'w8-priority-draft.tsv'):
        need(i not in maps and i in d['priority_external_required'] and i not in pilot,'draft claim identity')
        need(role in ('METHOD','DECISION','REPORTED_RESEARCH') and scope=='GENERAL_METHOD','draft scope')
        need(tokens(tags)<=set(known) and tc.token(target) and target not in seen_targets,'target or concepts');tokens(inputs);seen_targets.add(target)
        cats={};names=set()
        for part in variants.split(';'):
            n,body=part.split('=');kind,raw=body.split(':',1)
            need(tc.token(n) and n not in names and n!='source_provenance' and kind in tc.KINDS,'variant identity')
            names.add(n);keys=set();perm=set();letters=set()
            for x in raw.split(','):
                k,t=x.split('.');need(k in 'SPRVIA' and len(k)==1 and tc.token(t) and t not in keys and t not in tc.AUTH_SCOPE and cats.get(t,k)==k,'typed condition conflict')
                cats[t]=k;keys.add(t);letters.add(k)
                if k=='A':perm.add(t)
            if kind=='SOURCE':need(letters<=set('SPR'),'source evidence leak')
            elif kind=='VERIFY':need('V' in letters and not letters&set('AI'),'verify independent scope')
            elif kind=='PREMISE':need('P' in letters and not letters&set('AI'),'premise scope')
            elif kind=='INTENT':need('I' in letters and 'A' not in letters,'intent scope')
            elif kind=='AUTHORITY':
                u=uses.get((i,n));need(u and perm==set(u['permissions'])|set(u['shared_constraints']) and 'I' not in letters,'authority scope mismatch')
                used_uses.add((i,n))
            selected[i,n]=keys
            stats['variants']+=1
        need(len(names)>=2,'multiple explicit targets')
        stats['conditions']+=len(cats)
        maps[i]=names
    need(set(maps)==set(d['priority_external_required']) and used_uses==set(uses),'priority/permission coverage')
    notes={}
    for i,n,note in lines(root/'w8-priority-notes.tsv'):
        need((i,n) in selected and (i,n) not in notes and len(note)>=20,'scope note coverage')
        notes[i,n]=note
    # Independent draft-level expected selections; no measured value or grant.
    for i,n,required,excluded in [
      ('K08-CL-DA03@1','rate_difference',{'same_observation_duration','positive_reference_rate','actual_frame_count_difference','no_unaccounted_frame_loss','common_clock_reference'},{'independent_sample_clock_measurement'}),
      ('K08-CL-DA06@1','resample',{'duration_preserving_conversion','declared_rounding_boundary_policy','target_bandwidth_filter_scope'},{'unchanged_samples'}),
      ('K08-CL-DA06@1','reinterpret',{'unchanged_frame_count','unchanged_samples','rate_ratio_duration_frequency_relation'},{'duration_preserving_conversion'}),
      ('K08-CL-DA25@1','actual_latency',{'independent_calibrated_end_to_end_measurement','exact_path_configuration'},{'frame_count'}),
      ('K08-CL-DA26@1','per_callback',{'actual_callback_frame_count','positive_applicable_sample_rate','same_callback_identity','common_clock','each_callback_completion_time','no_mean_substitution'},set()),
      ('K09-CL-MP03@1','restore',{'independent_restore_test','exact_backup_identity','actual_media_plugin_and_state_readback'},set()),
      ('K09-CL-MP19@1','delivery',{'per_artifact_editability_processing_loss_and_authority_scope','actual_recipient_delivery_requirements'},set()),
      ('K09-CL-MP21@1','reopen',{'independent_reopen_and_readback','actual_dependency_availability','exact_plugin_binary_version_and_state','current_license_scope_evidence','declared_bitwise_or_tolerance_comparison','actual_rerender_evidence'},{'project_dependency_distribution_permission'}),
      ('K09-CL-MP21@1','degrade_intent',{'confirmed_downgraded_delivery_agreement'},{'project_dependency_distribution_permission'}),
      ('K09-CL-MP22@1','edit',{'exact_object_version','original_material_hash','shared_dependency_graph','immutable_baseline_and_independent_candidate','rollback_conditions','scoped_project_revision_permission','current_exact_grant'},set()),
      ('K09-CL-MP23@1','amplitude_vector',{'common_sample_grid','uniform_linear_gain','no_clipping','samplewise_amplitude_comparison'},{'attributed_listener_preference'}),
      ('K09-CL-MP23@1','blind_listening',{'current_safe_listening_conditions','independent_blinded_protocol','actual_loudness_matched_stimuli','playback_environment_order_and_protocol','valid_response_denominator'},{'samplewise_amplitude_comparison'})
    ]:
        a=selected[i,n];need(required<=a and not excluded&a,'draft selected obligation '+i+' '+n)
    views={v for x in d['claims'] if x['priority_external_required'] for v in x['case_view_refs']}
    need(len(views)==36 and all(r[v]['evidenceKind']=='SYNTHETIC_EXPECTED_NOT_OBSERVED' for v in views),'priority case view fidelity')
    return {'status':'OFFLINE_DRAFT_VALIDATED_NOT_ADMITTED','draft_claims':len(maps),'original_synthetic_views':len(views),'explicit_variants':stats['variants'],'explicit_conditions':stats['conditions'],'draft_use_contracts':len(uses),'scope_notes':len(notes),'draft_concepts_reconcile_later':sorted(draft),'selected_boundary_checks':12,'acceptedClaims':0,'dispatch_authorized':False,'rights_authorized':False}
if __name__=='__main__':print(json.dumps(validate(),indent=2,sort_keys=True))
