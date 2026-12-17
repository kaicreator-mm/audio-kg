"""R5 isolated descriptor composition; no PCM, execution, or qualification."""
import hashlib
import json


def seal(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, allow_nan=False).encode()).hexdigest()


def verify(obj, key):
    body = dict(obj)
    expected = body.pop(key)
    if seal(body) != expected:
        raise ValueError('STALE_' + key.upper())


def span(value, n):
    if (type(value) is not list or len(value) != 2 or
            any(type(x) is not int for x in value) or not 0 <= value[0] < value[1] <= n):
        raise ValueError('NATIVE_SPAN')
    return value


def union(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]:
            out[-1][1] = max(b, out[-1][1])
        else:
            out.append([a, b])
    return out


def intersects(a, b):
    return max(a[0], b[0]) < min(a[1], b[1])


def join_draft(proposal, manifest):
    """Bind exact draft rows, never elevate a proposal to an eligible route."""
    verify(proposal, 'proposal_id'); verify(manifest, 'manifest_id')
    if (proposal['schema'] != 'r5-c01-symbolic-v1' or
            manifest['schema'] != 'r5-c02-manifest-draft-v1' or
            manifest['proposal_id'] != proposal['proposal_id'] or
            any(manifest[k] != proposal[k] for k in ('source_pcm_sha256', 'clock_id', 'geometry')) or
            proposal['execution_authority'] is not False or proposal['edit_eligible'] is not False or
            manifest['execution_authority'] is not False or manifest['actual_edit_eligible'] is not False):
        raise ValueError('DRAFT_BINDING')
    n = proposal['geometry']['frames']
    nodes, rows = proposal['nodes'], manifest['rows']
    if len(nodes) != len(rows) or len(nodes) > 4:
        raise ValueError('STAGE_COUNT')
    seen = {}; footprint = []; schedule = []
    for node, row in zip(nodes, rows):
        cid = node['id']; deps = node['depends_on']
        if (cid in seen or type(deps) is not list or len(set(deps)) != len(deps) or
                any(d not in seen for d in deps) or row['node_id'] != cid or
                any(row[k] != node[k] for k in ('capability','support','halo','parameters')) or
                any(row[k] != proposal[k] for k in ('source_pcm_sha256','clock_id','geometry')) or
                row['state'] != 'HOLD' or row['actual_edit_eligible'] is not False or
                row['execution_authority'] is not False or node['state'] != 'PROPOSAL_ONLY_HOLD'):
            raise ValueError('STAGE_BINDING')
        a,b = span(node['support'],n); c,d = span(node['halo'],n)
        if not c <= a < b <= d:
            raise ValueError('HALO')
        ancestors = set(deps)
        for dep in deps:
            ancestors.update(seen[dep]['ancestors'])
        overlaps = [k for k,v in seen.items() if intersects([c,d],v['halo'])]
        if any(k not in ancestors for k in overlaps):
            raise ValueError('UNSERIALIZED_OVERLAP')
        seen[cid] = dict(ancestors=ancestors,halo=[c,d]); footprint.append([c,d])
        schedule.append(dict(node_id=cid,depends_on=deps,overlaps=overlaps,
                             requires_fresh_intermediate_observation=bool(deps),
                             disposition=row['reason']))
    out = dict(schema='r5-joined-draft-v1',proposal_id=proposal['proposal_id'],
               manifest_id=manifest['manifest_id'],source_pcm_sha256=proposal['source_pcm_sha256'],
               clock_id=proposal['clock_id'],geometry=proposal['geometry'],schedule=schedule,
               planned_native_footprint=union(footprint),
               state='NO_CHANGE' if not nodes and proposal['decision']==manifest['state']=='NO_CHANGE' else 'HOLD',
               reason='DRAFT_ONLY_NOT_QUALIFIED',execution_authority=False,edit_eligible=False)
    out['join_id']=seal(out)
    return out
