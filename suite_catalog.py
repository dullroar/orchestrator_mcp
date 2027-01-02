"""Capture public tools/list facts. No tool calls or workflow dispatch.

Use snapshot to create contracts/baseline.json. Use check to compare a fresh
listing with it. --client takes a JSON object keyed by public server ID.
Supply a list of bound tool names or a map of names to schema digests for
each peer. Include orchestrator if its bindings are also known.
"""
import argparse
import asyncio
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from runtime import ALLOWED, REGISTRY, REPOS, connect, contract, identity, public, require
from host import _tools  # Use the host's bounded, duplicate-safe paginator for stdio too.


ROOT = Path(__file__).resolve().parent
BASELINE = ROOT / 'contracts' / 'baseline.json'
COORDINATOR = 'orchestrator'
# These describe the local state changes in server.py. They grant no peer routes.
READS = {'discover_servers', 'describe_tool', 'validate_workflow', 'list_workflows',
         'workflow_status', 'verify_workflow'}
WRITES = {'save_workflow', 'plan_workflow', 'run_workflow', 'resume_workflow', 'cancel_workflow'}
STRING_DEFAULTS = {
    '', 'UTC', 'auto', 'both', 'default', 'deflate', 'fit', 'flac_lossless', 'km', 'list',
    'luma', 'm', 'median3', 'mild', 'mp4_copy', 'mp4_playback', 'mp4_share', 'normalize',
    'path', 'preserve', 'reject', 'scan_lighten', 'se', 'speech', 'split', 'track', 'use_srgb', 'white',
}


def fields(schema):
    """Flatten native JSON property paths. Required means required on the containing object."""
    paths, required, defaults = {}, set(), {}

    def visit(node, path, refs=()):
        if '$ref' in node:
            ref = node['$ref']
            require(ref.startswith('#/$defs/') and ref not in refs, 'invalid_reference')
            return visit(schema['$defs'][ref[8:]], path, refs + (ref,))
        if 'anyOf' in node:
            return '|'.join(dict.fromkeys(visit(branch, path, refs) for branch in node['anyOf']))
        kind = node.get('type', 'any')
        if kind == 'any' and 'enum' in node:
            types = {str: 'string', int: 'integer', float: 'number', bool: 'boolean', type(None): 'null'}
            return '|'.join(sorted({types[type(v)] for v in node['enum']}))
        require(kind in {'any', 'array', 'boolean', 'integer', 'null', 'number', 'object', 'string'},
                'invalid_type')
        if kind == 'array':
            return 'array[' + visit(node['items'], path + '[]', refs) + ']'
        for name, child in node.get('properties', {}).items():
            require(re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name), 'invalid_field')
            key = f'{path}.{name}' if path else name
            paths[key] = visit(child, key, refs)
            if name in node.get('required', ()):
                required.add(key)
            if 'default' in child:
                value = child['default']
                # Only scalar public options. Do not copy paths, payloads or credentials.
                require(value is None or type(value) in (bool, int, float) or
                        (isinstance(value, str) and value in STRING_DEFAULTS),
                        'nonpublic_default')
                defaults[key] = value
        return kind

    kind = visit(schema, '')
    return dict(type=kind, paths=paths, required=sorted(required), defaults=defaults)


def operation(server, item, version, digest, policy):
    if policy is None:
        # An unreviewed schema must not supply defaults or hide other tools.
        return dict(server=server, tool=item.name, version=version, schema_digest=digest,
                    inputs=None, result=None, policy=None)
    require(re.fullmatch(r'[0-9][A-Za-z0-9.+_-]{0,63}', version), 'invalid_version')
    if item.output_schema is not None:
        result = dict(declared=True, **fields(item.output_schema))
    else:
        # Both custom call_tool implementations return structured_content
        # and text. Their tools/list entries have no output schema.
        result = dict(declared=False, type='object' if server in {'ffmpeg', 'vips'} else 'unknown')
    return dict(server=server, tool=item.name, version=version, schema_digest=digest,
                inputs=fields(item.input_schema), result=result, policy=policy)


async def peer(name, cwd):
    async with connect({name}, cwd) as clients:
        _, tools, info = clients[name]
        diag = clients.diagnostics[name]
        require(sorted(tools) == diag['available'], 'incomplete_listing')
        rows = []
        for tool, item in tools.items():
            rule = REGISTRY.get((name, tool))
            if rule is None:
                # Keep an unclassified identity visible without approving it.
                version = info.server_info.version
                digest = identity([item.input_schema, item.output_schema, info.protocol_version])
                policy = None
            else:
                version, digest = contract(clients, name, tool)
                policy = dict(effect=rule.effect, private=rule.private, retryable=rule.retryable,
                              timeout_seconds=rule.timeout_seconds)
            rows.append(operation(public(name), item, version, digest, policy))
        return rows, diag['host_enabled'], diag['revision'], diag['revision_status']


def checkout():
    def git(*args):
        return subprocess.check_output(['git', *args], cwd=ROOT, timeout=5, text=True)

    # Bootstrap the catalog in the step worktree. Only its new, untracked
    # artifacts can coexist with the clean, reviewed server sources.
    new = {'?? suite_catalog.py', '?? test_suite_catalog.py', '?? contracts/baseline.json'}
    changes = set(git('status', '--porcelain', '--untracked-files=all').splitlines())
    return git('rev-parse', 'HEAD').strip(), 'clean' if changes <= new else 'dirty'


async def workflow(cwd):
    revision = checkout()
    command = StdioServerParameters(command=sys.executable, args=[str(ROOT / 'server.py')], cwd=cwd,
                                    env={'ORCHESTRATOR_REPOS': str(REPOS), 'ORCHESTRATOR_STATE': str(cwd / 'state')})
    async with stdio_client(command) as streams, ClientSession(*streams) as session:
        async with asyncio.timeout(120):
            info = await session.initialize()
            tools = await _tools(session)
    require(revision == checkout(), 'server_changed')
    rows = []
    for tool, item in tools.items():
        digest = identity([item.input_schema, item.output_schema, info.protocol_version])
        policy = None
        if tool in READS | WRITES | {'capabilities'}:
            policy = dict(effect='write' if tool in WRITES else 'read', retryable=False,
                          private=tool not in {'discover_servers', 'describe_tool', 'capabilities'},
                          timeout_seconds=None)
        rows.append(operation(COORDINATOR, item, info.server_info.version, digest, policy))
    return rows, [], *revision


async def collect(cwd):
    """Probe independently so an offline peer cannot hide the remaining routes."""
    rows, enabled, revisions, failures, unclean = [], set(), {}, {}, []
    require(COORDINATOR not in ALLOWED, 'coordinator_in_registry')
    for name in [*sorted(ALLOWED), COORDINATOR]:
        server = public(name)
        try:
            result = await workflow(cwd) if name == COORDINATOR else await peer(name, cwd)
            items, routes, revision, status = result
            if status != 'clean' or not revision or not re.fullmatch('[a-f0-9]{40}|[a-f0-9]{64}', revision):
                unclean.append(server)
            revisions[server] = revision
            rows.extend(items)
            enabled.update((server, tool) for tool in routes)
        except Exception as exc:
            failures[server] = type(exc).__name__
    rows.sort(key=lambda row: (row['server'], row['tool']))
    return dict(operations=rows, revisions=revisions), enabled, failures, sorted(unclean)


def indexed(catalog):
    rows = catalog['operations']
    items = {(row['server'], row['tool']): row for row in rows}
    require(len(items) == len(rows), 'duplicate_operation')
    return items


def qualified(keys):
    return sorted(f'{server}.{tool}' for server, tool in keys)


def compare(catalog, enabled, failures, unclean, *, baseline=None, client=None):
    current = indexed(catalog)
    peers = {key for key in current if key[0] != COORDINATOR}
    registered = {(public(name), tool) for name, tool in REGISTRY}
    expected = registered | {(COORDINATOR, tool) for tool in READS | WRITES}
    if baseline and (COORDINATOR, 'capabilities') in indexed(baseline):
        expected.add((COORDINATOR, 'capabilities'))
    problems = {}

    def difference(label, keys):
        if keys:
            problems[label] = qualified(keys)

    if failures:
        problems['probe_failed'] = failures
    if unclean:
        problems['unclean'] = unclean
    difference('unclassified', {k for k, row in current.items() if row['policy'] is None})
    difference('missing', {k for k in expected - current.keys() if k[0] not in failures})
    difference('unexpected', current.keys() - expected)
    difference('disabled', peers - enabled)
    difference('invalid_enabled', enabled - (peers & registered))
    if baseline is not None:
        before = indexed(baseline)
        difference('removed', {k for k in before.keys() - current.keys() if k[0] not in failures})
        difference('added', current.keys() - before.keys())
        for field in ('schema_digest', 'version', 'policy', 'inputs', 'result'):
            difference(field + '_changed', {k for k in before.keys() & current.keys()
                                           if before[k][field] != current[k][field]})
    client_status = 'unknown'
    if client is not None:
        require(isinstance(client, dict), 'invalid_client')
        bound, stale = set(), set()
        for server, names in client.items():
            require(re.fullmatch(r'[a-z][a-z0-9_-]{0,63}', server) and isinstance(names, (list, dict))
                    and all(isinstance(t, str) and re.fullmatch(r'[A-Za-z0-9_.-]{1,128}', t) for t in names)
                    and len(set(names)) == len(names), 'invalid_client')
            bound.update((server, t) for t in names if server not in failures)
            if isinstance(names, dict):
                for tool, digest in names.items():
                    key = server, tool
                    require(isinstance(digest, str) and re.fullmatch('[a-f0-9]{64}', digest), 'invalid_digest')
                    if key in current and current[key]['schema_digest'] != digest:
                        stale.add(key)
        advertised = current.keys() if COORDINATOR in client else peers
        difference('client_missing', advertised - bound)
        difference('client_extra', bound - advertised)
        difference('client_schema_changed', stale)
        if advertised != bound or stale:
            client_status = 'mismatch'
        elif not failures:
            client_status = 'current'
    return dict(advertised=len(peers), registered=len(registered), enabled=len(enabled),
                workflows=len(current) - len(peers), client=client_status, problems=problems)


def encode(catalog):
    return (json.dumps(catalog, sort_keys=True, allow_nan=False, indent=2) + '\n').encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('snapshot', 'check'))
    parser.add_argument('--client', type=Path)
    args = parser.parse_args()
    baseline = None
    if args.action == 'check':
        from suite_contract import _catalog
        baseline = _catalog()
    elif BASELINE.exists():
        baseline = json.loads(BASELINE.read_bytes())
    client = json.loads(args.client.read_bytes()) if args.client else None
    if args.client and not isinstance(client, dict):
        parser.error('Expected a client inventory object.')
    with tempfile.TemporaryDirectory() as tmp:
        result = asyncio.run(collect(Path(tmp).resolve()))
    report = compare(*result, baseline=baseline, client=client)
    print(json.dumps(report, sort_keys=True))
    if report['problems']:
        return 1
    if args.action == 'snapshot':
        BASELINE.parent.mkdir(exist_ok=True)
        BASELINE.write_bytes(encode(result[0]))
    return 0


if __name__ == '__main__':
    sys.exit(main())
