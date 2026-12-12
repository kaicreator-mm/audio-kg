"""Read-only candidate index for LLMs and agents; not an executor or registry."""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def load_catalog():
    obj = json.loads((ROOT / 'CAPABILITIES.json').read_text(encoding='utf-8'))
    if obj['execution_authority'] is not False or obj['status'] != 'ISOLATED_PROTOTYPES_NOT_ACTIVE_ACU_REGISTRY':
        raise ValueError('candidate index cannot authorize execution')
    ids = set()
    for item in obj['candidates']:
        if item['id'] in ids or item['execution_authority'] is not False or item['quality'] != 'NOT_ASSESSED':
            raise ValueError('invalid candidate identity or authority')
        ids.add(item['id'])
        path = (ROOT / item['source']).resolve()
        if not path.is_relative_to(ROOT) or hashlib.sha256(path.read_bytes()).hexdigest() != item['source_sha256']:
            raise ValueError('candidate source digest mismatch')
    return obj


def load_related():
    """Read and verify frozen per-candidate association metadata; never invoke it."""
    manifest = json.loads((ROOT / 'ASSOCIATIONS.json').read_text(encoding='utf-8'))
    if manifest['execution_authority'] is not False:
        raise ValueError('association authority must be false')
    rows = {}
    catalog = {x['id']: x for x in load_catalog()['candidates']}
    for r in manifest['candidates']:
        ident = r['id']
        if ident in rows or ident not in catalog or r['execution_authority'] is not False or r['quality'] != 'NOT_ASSESSED':
            raise ValueError('association identity or scope mismatch')
        entry_digest = hashlib.sha256(json.dumps(catalog[ident],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        if entry_digest != r['catalog_entry_sha256']:
            raise ValueError('association catalog entry changed')
        for obj in [r[k] for k in ('source','test','experiment','evidence','experience','runtime_requirements')] + r['local_dependency_or_comparator_files']:
            p = (ROOT / obj['path']).resolve()
            if not p.is_relative_to(ROOT) or hashlib.sha256(p.read_bytes()).hexdigest() != obj['sha256']:
                raise ValueError('association file changed')
        rows[ident] = r
    if set(rows) != set(catalog):
        raise ValueError('association coverage incomplete; extend manifest with new candidates')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('list', 'describe', 'related'))
    parser.add_argument('id', nargs='?')
    args = parser.parse_args()
    obj = load_catalog()
    if args.action == 'list' and args.id is None:
        output = obj
    elif args.action == 'describe' and args.id is not None:
        output = next((x for x in obj['candidates'] if x['id'] == args.id), None)
        if output is None:
            parser.error('unknown candidate id')
    elif args.action == 'related' and args.id is not None:
        output = load_related().get(args.id)
        if output is None:
            parser.error('unknown candidate id')
    else:
        parser.error('describe/related require one candidate id; list takes none')
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
