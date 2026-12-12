"""Read-only R4.4 experience successor; never invokes a candidate or grants authority."""
import argparse
import ast
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from candidate_catalog import load_catalog, load_related
from build_associations import resolve_pointer
from build_rules import RULES, HISTORY, PATTERNS, PERFORMANCE, INHERITED

BASE = '7fd0b3b04fda9da21a9bff12f16d624217f802cf'
TREE = 'c714d765650334e3d2565ba184b8f31644ae3027'
BASELINE = HERE / 'BASELINE.json'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest()


def current_nodes():
    catalog = {c['id']: c for c in load_catalog()['candidates']}
    assoc = load_related()
    nodes = {}
    for ident, c in catalog.items():
        a = assoc[ident]
        source = ROOT / a['source']['path']
        function = c['python_entrypoint'].rsplit('.', 1)[-1]
        matches = [n for n in ast.parse(source.read_text()).body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == function]
        if len(matches) != 1:
            raise ValueError(f'entrypoint not unique: {ident}')
        # A matching body is only a review lead; globals and runtime may differ.
        body = ast.dump(ast.Module(body=matches[0].body, type_ignores=[]), include_attributes=False)
        # Alternatives grow with the catalog; don't report existing algorithms as changed for this alone.
        stable = {k: v for k, v in a.items() if k != 'alternatives_same_unit'}
        e = json.loads((ROOT / a['evidence']['path']).read_text())
        for pointer in a['evidence']['sections']:
            resolve_pointer(e, pointer)
        nodes[ident] = {'id': ident, 'unit': c['unit'], 'lane': c['lane'],
                        'fingerprint': digest(stable), 'body_ast_sha256': hashlib.sha256(body.encode()).hexdigest(),
                        'source': a['source'], 'evidence': a['evidence'], 'experience': a['experience'],
                        'test': {'path': a['test']['path'], 'sha256': a['test']['sha256'], 'method': a['test']['representative'], 'command': a['test']['command'], 'cwd': a['test']['cwd']},
                        'receipt': a['receipt'], 'usage': a['usage'], 'composition_boundary': a['composition_boundary'],
                        'limitations': a['limitations'], 'historical_comparator': a['historical_comparator'],
                        'disposition': 'NEGATIVE_BASELINE' if ident == 'p03.fixed_ola_stretch' else ('COMPARISON_ONLY_TESTED_SETTINGS' if ident in {'p05.nonlocal_noise_reduce','p05.fft_noise_reduce','p05.ffmpeg_declick','p05.ffmpeg_declip'} else 'OFFLINE_CANDIDATE'),
                        'quality': 'NOT_ASSESSED', 'execution_authority': False}
    return nodes


def make_rules(nodes):
    out = []
    for ident, category, subjects, facts, observation, response, limit in RULES:
        subjects = subjects.split()
        required = [] if facts == 'none' else facts.split()
        out.append({'id': ident, 'category': category, 'subjects': subjects, 'facts_to_check': required,
                    'observation': observation, 'guidance': response, 'limitations': limit,
                    'inherited_exp_refs': sorted(set(INHERITED[category] + ['EXP42'])),
                    'evidence_refs': [{'candidate': s, **nodes[s]['evidence'], 'experience': nodes[s]['experience']} for s in subjects],
                    'qualification': 'SYNTHETIC_OR_HISTORICAL_ENGINEERING_ONLY', 'execution_authority': False})
    return out


def make_patterns(nodes, verify=True):
    out = []
    for ident, first, second, context, limit in PATTERNS:
        a, b = nodes[first], nodes[second]
        shared = set(a['evidence']['sections']) & set(b['evidence']['sections'])
        selectors = sorted(x for x in shared if x.endswith('composition'))
        if ident == 'PAIR09':
            # This pair is test-backed rather than a raw benchmark section.
            path = ROOT / a['test']['path']
            method = 'UtilityTests.test_composition'
            if verify:
                tree = ast.parse(path.read_text())
                if not any(isinstance(c, ast.ClassDef) and c.name == method.split('.')[0] and any(isinstance(m, ast.FunctionDef) and m.name == 'test_composition' for m in c.body) for c in tree.body):
                    raise ValueError('missing composition witness')
            witness = {'path': a['test']['path'], 'sha256': a['test']['sha256'], 'test_method': method, 'scope': 'TEST_FIXTURE_ONLY'}
        else:
            if a['evidence']['path'] != b['evidence']['path'] or len(selectors) != 1:
                raise ValueError(f'no exact shared composition witness: {ident}')
            witness = {'path': a['evidence']['path'], 'sha256': a['evidence']['sha256'], 'section': selectors[0], 'scope': 'SYNTHETIC_PAIRED_WITNESS'}
            if verify:
                resolve_pointer(json.loads((ROOT / witness['path']).read_text()), witness['section'])
        out.append({'id': ident, 'ordered_candidates': [first, second], 'context': context, 'limitations': limit, 'witness': witness, 'execution_authority': False})
    return out


def make_performance(nodes):
    out = []
    for ident, candidate, section, before, after, family, scope in PERFORMANCE:
        n = nodes[candidate]
        path = ROOT / n['evidence']['path']
        raw = resolve_pointer(json.loads(path.read_text()), section)
        def metric(pointer):
            value=raw
            for part in pointer.split('/'):
                value=value[int(part)] if isinstance(value,list) else value[part]
            if type(value) not in (int,float) or not (0 < value < 10000): raise ValueError('invalid timing')
            return value
        a,b=metric(before),metric(after)
        out.append({'id':ident,'context_candidate':candidate,'family':family,'scope':scope,'baseline_seconds':a,'optimized_seconds':b,'speedup':a/b,'witness':{'path':n['evidence']['path'],'sha256':n['evidence']['sha256'],'section':section,'baseline_metric':before,'optimized_metric':after},'measurement':'HISTORICAL_PAIRED_CPU_NOT_FRESH_REPLAY','execution_authority':False})
    return out


def build():
    nodes = current_nodes()
    if len(nodes) != 168:
        raise ValueError('EX baseline frozen at 168; use diff for later catalog')
    units, bodies = defaultdict(list), defaultdict(list)
    for n in nodes.values():
        units[n['unit']].append(n['id'])
        bodies[n['body_ast_sha256']].append(n['id'])
    rules = make_rules(nodes)
    patterns = make_patterns(nodes)
    return {'format': 'audio-kg-r44-ex-successor/1', 'baseline_head': BASE, 'baseline_tree': TREE,
            'scope': 'READ_ONLY_HISTORICAL_AND_SYNTHETIC_EXPERIENCE_NOT_ACTIVE_REGISTRY', 'execution_authority': False,
            'canonical_history': {'path': HISTORY[1][1], 'git_blob': HISTORY[1][2], 'policy': 'reference only; do not renumber or replace EXP ledger'},
            'source_pins': {p: sha(ROOT / p) for p in ('CAPABILITIES.json', 'ASSOCIATIONS.json')},
            'curation_pins': {'build_rules.py': sha(HERE/'build_rules.py')},
            'nodes': nodes, 'unit_groups': {u: sorted(ids) for u, ids in sorted(units.items())},
            'peer_relation': 'SHARED_UNIT_REVIEW_NOT_EQUIVALENT_OR_INTERCHANGEABLE',
            'ast_review_leads': [sorted(ids) for ids in bodies.values() if len(ids)>1],
            'rules': rules, 'patterns': patterns, 'performance': make_performance(nodes),
            'history': [{'id': i, 'path': p, 'git_blob': b, 'head': BASE, 'lesson': l, 'qualification': 'INHERIT_ORIGINAL_SCOPE'} for i,p,b,l in HISTORY],
            'review_policy': {'trigger_added_candidates': 100, 'also_trigger': ['changed evidence or source', 'repeated real use failure', 'new meaningful alternative'], 'no_global_gate': True},
            'stats': {'candidates': len(nodes), 'unit_groups': len(units), 'lanes': dict(Counter(n['lane'] for n in nodes.values())), 'distinct_source_files': len({n['source']['path'] for n in nodes.values()}), 'distinct_evidence_files': len({n['evidence']['path'] for n in nodes.values()}), 'rules': len(rules), 'rule_subject_links': sum(len(r['subjects']) for r in rules), 'composition_patterns': len(patterns), 'performance_witnesses': len(PERFORMANCE), 'history_pins': len(HISTORY), 'candidates_with_curated_rules': len({s for r in rules for s in r['subjects']})}}


def read_baseline():
    b = json.loads(BASELINE.read_text())
    if b['format'] != 'audio-kg-r44-ex-successor/1' or b['execution_authority'] is not False or b['baseline_head'] != BASE or len(b['nodes']) != 168:
        raise ValueError('baseline format/scope')
    if b['curation_pins']['build_rules.py'] != sha(HERE/'build_rules.py'):
        raise ValueError('curation changed: create reviewed successor')
    if b['rules'] != make_rules(b['nodes']) or b['patterns'] != make_patterns(b['nodes'], verify=False):
        raise ValueError('rules/patterns changed')
    if any(n['execution_authority'] is not False or n['quality'] != 'NOT_ASSESSED' for n in b['nodes'].values()):
        raise ValueError('node scope changed')
    groups = defaultdict(list)
    for ident, n in b['nodes'].items():
        if ident != n['id']: raise ValueError('node id mismatch')
        groups[n['unit']].append(ident)
    if b['unit_groups'] != {u: sorted(ids) for u, ids in groups.items()}:
        raise ValueError('unit grouping mismatch')
    return b


def compare(b, nodes):
    old = b['nodes']; added = sorted(set(nodes)-set(old)); removed = sorted(set(old)-set(nodes))
    changed = sorted(i for i in set(old)&set(nodes) if old[i] != nodes[i])
    return {'added': added, 'removed': removed, 'changed': changed, 'consolidation_due': len(added) >= b['review_policy']['trigger_added_candidates'] or bool(removed or changed), 'execution_authority': False}


def advice(b, nodes, unit, facts, candidate=None):
    if not isinstance(facts, dict) or any(type(v) is not bool for v in facts.values()):
        raise ValueError('facts must be explicit JSON booleans; omit unknown')
    known = {f for r in b['rules'] for f in r['facts_to_check']}
    if set(facts)-known:
        raise ValueError('unknown fact name')
    if unit not in b['unit_groups']:
        raise ValueError('unknown baseline unit')
    ids = b['unit_groups'][unit]
    if candidate is not None:
        if candidate not in ids:
            raise ValueError('candidate not in unit')
        ids = [candidate]
    delta = compare(b, nodes)
    results = []
    for i in ids:
        n = b['nodes'][i]
        if i in delta['changed'] or i in delta['removed']:
            results.append({'id': i, 'status': 'STALE_BASELINE_REVIEW_REQUIRED', 'execution_authority': False})
            continue
        rules = [r for r in b['rules'] if i in r['subjects']]
        needed = sorted({f for r in rules for f in r['facts_to_check']})
        unknown = [f for f in needed if f not in facts]
        contradicted = [f for f in needed if facts.get(f) is False]
        disposition = n['disposition']
        status = ('NEGATIVE_BASELINE' if disposition == 'NEGATIVE_BASELINE' else 'COMPARISON_ONLY_TESTED_SETTINGS' if disposition == 'COMPARISON_ONLY_TESTED_SETTINGS' else 'CONTEXT_CONTRADICTED' if contradicted else 'CONTEXT_MISSING' if unknown else 'CURATED_CONTEXT_NOT_QUALIFICATION' if rules else 'NO_CURATED_RULE_REVIEW_SOURCE')
        results.append({'id': i, 'status': status, 'unknown_facts': unknown, 'contradicted_facts': contradicted, 'rules': [r['id'] for r in rules],
                        'usage': n['usage'], 'composition_boundary': n['composition_boundary'], 'limitations': n['limitations'],
                        'evidence': n['evidence'], 'test': n['test'], 'execution_authority': False, 'quality': 'NOT_ASSESSED'})
    applicable = {rid for item in results for rid in item.get('rules', [])}
    return {'unit': unit, 'results': results, 'rule_details': [r for r in b['rules'] if r['id'] in applicable],
            'added_since_baseline_in_unit': [i for i in delta['added'] if nodes[i]['unit']==unit], 'ordering': 'lexical_not_quality_rank',
            'facts_scope': 'caller assertions only; unknown omitted, not independently verified; advisory checks for the stated use, not preconditions for every observation or authorized research', 'execution_authority': False, 'quality': 'NOT_ASSESSED'}


def feedback_preview(b, events):
    """Validate metadata and deduplicate pending review proposals; never ingest music truth."""
    if not isinstance(events, list) or len(events)>100:
        raise ValueError('bounded event list required')
    required = {'candidate','source_sha256','evidence_locator','run_id','observation','negative_result','scope'}
    seen = {}; accepted=[]; duplicates=0
    for event in events:
        if not isinstance(event, dict) or set(event)!=required:
            raise ValueError('feedback shape')
        if any(not isinstance(event[k], str) or not event[k].strip() or len(event[k])>2048 for k in required):
            raise ValueError('feedback text bounds')
        n = b['nodes'].get(event['candidate'])
        if n is None or n['source']['sha256'] != event['source_sha256'] or event['scope'] not in {'SYNTHETIC','RESEARCH_USE','REAL_USE_UNREVIEWED'}:
            raise ValueError('feedback source/scope mismatch')
        if not re.fullmatch(r'[A-Za-z0-9_.:-]{1,128}',event['run_id']):
            raise ValueError('invalid run id')
        # Caller locators are only proposals, not fetched or authenticated.
        key=(event['candidate'],event['run_id']); fp=digest(event)
        if key in seen:
            if seen[key]!=fp: raise ValueError('conflicting run feedback')
            duplicates+=1; continue
        seen[key]=fp
        accepted.append({'event':event,'digest':fp,'status':'PENDING_REVIEW_NOT_INGESTED','execution_authority':False})
    return {'proposals':accepted,'duplicates':duplicates,'persistent_writes':0,'execution_authority':False}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest='action',required=True)
    for name in ('build','stats','diff','rules','patterns','performance','history'):sub.add_parser(name)
    single=sub.add_parser('rule');single.add_argument('id')
    pattern=sub.add_parser('pattern');pattern.add_argument('id')
    q=sub.add_parser('query');q.add_argument('unit');q.add_argument('--candidate');q.add_argument('--facts',default='{}')
    f=sub.add_parser('feedback-preview');f.add_argument('file')
    args=p.parse_args()
    if args.action=='build': result=build()
    else:
        b=read_baseline()
        if args.action=='diff': result=compare(b,current_nodes())
        elif args.action=='query':result=advice(b,current_nodes(),args.unit,json.loads(args.facts),args.candidate)
        elif args.action=='feedback-preview':result=feedback_preview(b,json.loads(Path(args.file).read_text()))
        elif args.action in ('rule','pattern'):
            result=next((x for x in b[args.action+'s'] if x['id']==args.id),None)
            if result is None:p.error('unknown experience id')
        else:result=b[args.action]
    print(json.dumps(result,ensure_ascii=False,indent=2))

if __name__=='__main__':main()
