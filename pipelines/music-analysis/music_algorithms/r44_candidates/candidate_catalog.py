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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('list', 'describe'))
    parser.add_argument('id', nargs='?')
    args = parser.parse_args()
    obj = load_catalog()
    if args.action == 'list' and args.id is None:
        output = obj
    elif args.action == 'describe' and args.id is not None:
        output = next((x for x in obj['candidates'] if x['id'] == args.id), None)
        if output is None:
            parser.error('unknown candidate id')
    else:
        parser.error('describe requires one candidate id; list takes none')
    print(json.dumps(output, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
