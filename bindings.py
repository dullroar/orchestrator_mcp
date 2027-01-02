"""Compile typed calls. A reference can supply data, never the next operation."""
import json
import os
import re
import stat
from pathlib import PureWindowsPath

from jsonschema import Draft202012Validator

from runtime import (REGISTRY, Manifest, Step, Workflow, artifact, component,
                     contract, fs, identity, internal, plain, public, require)

OPTIONS = {'input_root', 'output_root', 'allow_hydration', 'allow_appdata_write', 'include_hidden'}
PATHS = {'input', 'input_path', 'input_paths', 'subtitles', 'overlay_path', 'source', 'donor',
         'path', 'paths', 'path_a', 'path_b', 'identities_path', 'input_directory', 'directory',
         'record', 'staged', 'final'}
DEST = {'output', 'destination', 'output_directory', 'output_path', 'output_file'}
METADATA_SCANS = {'audit_sensitive_metadata', 'export_metadata_csv', 'find_inconsistent_metadata',
                  'find_missing_metadata', 'inventory_document_metadata'}
# Only these scalar fields can pass between typed calls. Never substitute a tool or a root.
VALUES = {'expected_preview': 'preview_token', 'token': 'token', 'plan_id': 'plan_id',
          'inventory_digest': 'inventory_digest', 'source_id': 'source_id',
          'cursor': 'next_cursor', 'start': 'next', 'offset': 'next_offset',
          'after': 'next', 'start_index': 'next_index'}


def substitute(value, parameters, used):
    if isinstance(value, list):
        return [substitute(v, parameters, used) for v in value]
    if isinstance(value, dict):
        if set(value) == {'$param'}:
            name = value['$param']
            require(isinstance(name, str) and name in parameters, 'missing_parameter')
            used.add(name)
            return parameters[name]
        return {k: substitute(v, parameters, used) for k, v in value.items()}
    return value


def expand(workflow, parameters):
    used = set()
    tasks = []
    for step in workflow.steps:
        data = step.model_dump()
        field = 'request' if step.request is not None else 'arguments'
        data[field] = substitute(data[field], parameters, used)
        tasks.append(data)
    require(used == set(parameters), 'unused_parameter')
    return Workflow(steps=tasks)


def relative(value, glob=False):
    require(isinstance(value, str) and value and len(value) <= 4096 and
            not PureWindowsPath(value).anchor and '\\' not in value and
            not value.startswith('~'), 'relative_path_required')
    if value == '.':
        return value
    parts = value.split('/')
    for index, part in enumerate(parts):
        component(re.sub('[*?]', 'x', part) if glob and index == len(parts)-1 else part)
    return value


def prepare(task, previous=None, *, handoffs=None):
    """Return the checked arguments, dependencies, source paths and choice of input root."""
    require(task.request is None, 'uncompiled_request')
    paths, deps = set(), set(task.depends)
    require(len(deps) == len(task.depends), 'duplicate_dependency')
    server = internal(task.server)
    require((server, task.tool) in REGISTRY, 'unapproved_tool')
    require(not (OPTIONS & task.arguments.keys()), 'reserved_option')
    require(task.arguments.get('overwrite') in (None, False, 'reject'), 'overwrite_denied')
    require(task.arguments.get('expected_destination_sha256') is None, 'overwrite_denied')
    prior = False

    def bind(k, value):
        nonlocal prior
        if isinstance(value, list):
            return [bind(k, item) for item in value]
        if isinstance(value, dict):
            if '$file' in value:
                require(set(value) == {'$file', 'path'} and (k in PATHS or k in ('left', 'right')),
                        'invalid_file_reference')
                ref, name = value['$file'], relative(value['path'])
                require(isinstance(ref, str), 'invalid_reference')
                prior = True
                deps.add(ref)
                if previous is not None:
                    require(previous[ref].get('status', 'ok') == 'ok', 'incomplete_producer')
                    require(name in previous[ref]['files'], 'unverified_file')
                    if handoffs is not None:
                        handoffs.add((ref, name))
                return name
            if '$result' in value:
                ref = value['$result']
                require(set(value) == {'$result'} and isinstance(ref, str) and k in VALUES
                        and value is task.arguments.get(k),
                        'invalid_result_reference')
                deps.add(ref)
                if previous is None:
                    if k == 'cursor' and server == 'mbox':
                        return '0' * 64 + ':0'
                    return 0 if k in ('start', 'offset', 'start_index') else '0' * 64
                state = previous[ref].get('status')
                if state is not None:
                    require(state == ('preview' if k == 'expected_preview' else 'ok')
                            or k in ('token', 'plan_id') and state == 'preview', 'incomplete_producer')
                result = previous[ref]['result'].get(VALUES[k])
                require(type(result) in (str, int), 'missing_result_field')
                return result
            require(not any(name.startswith('$') for name in value), 'invalid_reference')
            return {name: bind(name, item) for name, item in value.items()}
        if value is None:
            return None
        if k in ('root', 'root_id'):
            require(value == 'default', 'reserved_root')
        if k == 'extra_args' and isinstance(value, str) and value.startswith('--reference-doc='):
            paths.add(relative(value.partition('=')[2]))
        if k in DEST:
            relative(value)
        if k == 'source' and server == 'pandoc' and task.arguments.get('source_is_file') is False:
            return value
        if k in PATHS or (k in ('left', 'right') and task.tool == 'compare_metadata'):
            paths.add(relative(value, glob=True))
        return value

    args = {k: bind(k, v) for k, v in task.arguments.items()}
    require(not (prior and paths), 'mixed_input_roots')
    return args, sorted(deps), sorted(paths), prior


def validate_args(schema, args):
    require(set(args) <= set(schema.get('properties', {})), 'unexpected_input')
    require(Draft202012Validator(schema).is_valid(args), 'schema_mismatch')


def attach_roots(schema, args, src, dst):
    result = dict(args)
    for key, path in [('input_root', src), ('output_root', dst)]:
        if key in schema.get('properties', {}):
            result[key] = str(path)
    return result


def compile_steps(clients, flow):
    return compile_workflow(clients, flow)[1]


def directory_scan(server, tool, rules):
    if not any(rule['kind'] == 'directory' for rule in rules):
        return False
    # Reject stat-only and paged calls, including archive.inventory with its implicit root.
    require((server, tool) == ('vips', 'prepare_image_batch')
            or server == 'metadata' and tool in METADATA_SCANS, 'unsupported_directory_selection')
    return True


def compile_workflow(clients, flow):
    # The vocabulary imports the binding constants. Load it after module startup.
    from suite_arguments import compile_step
    from suite_contract import operation
    from suite_discovery import _check_route

    require(len(json.dumps(flow.model_dump())) <= 512 * 1024, 'workflow_limit')
    approval = dict(workflow=identity(flow.model_dump()), version=1)
    typed = any(t.request is not None for t in flow.steps)
    native, compiled, mappings = {}, [], {}
    for task in flow.steps:
        server = internal(task.server)
        if typed:
            op = operation(public(server), task.tool)
            _check_route(clients, server, op)
            if task.request is not None:
                directory_scan(server, task.tool, op['inputs'])
            mappings[task.id] = op
        has_result = any(isinstance(v, dict) and '$result' in v for v in task.arguments.values())
        if typed or has_result or any(task.arguments.get(k) is not None
                                      for k in ('token', 'plan_id', 'expected_preview')):
            require(server in clients and task.tool in clients[server][1], 'missing_tool')
            data = task.model_dump()
            if task.request is None:
                data['server'] = public(server)
            task = compile_step(data, clients[server][1][task.tool].input_schema, producers=native)
        require(not (task.arguments.get('source_is_file') is False and
                     isinstance(task.arguments.get('source'), dict)), 'invalid_file_reference')
        args, deps, paths, prior = prepare(task)
        require(task.id not in native and set(deps) <= native.keys(), 'dependency')
        native[task.id] = task.model_copy(update={'server': public(server)})
        version, schema = contract(clients, server, task.tool)
        require(server in clients, 'missing_server')
        policy = REGISTRY[server, task.tool]
        require(not task.retries or policy.retryable, 'non_idempotent')
        desc = clients[server][1][task.tool]
        validate_args(desc.input_schema, args)
        step = Step(id=task.id, depends=deps, server=server, tool=task.tool, version=version,
                    schema_digest=schema, inputs=[], role=policy.effect, retries=task.retries)
        compiled.append((step, paths, prior))
    if typed:
        edges = {field: VALUES[field] for task in native.values() for field, value in task.arguments.items()
                 if isinstance(value, dict) and '$result' in value}
        approval['mapping'] = identity([1, mappings, edges, [t.model_dump() for t in native.values()]])
    return native, compiled, approval


def describe(steps):
    return [dict(id=s.id, server=public(s.server), tool=s.tool, depends=s.depends,
                 effect=s.role, retries=s.retries, timeout_seconds=REGISTRY[s.server, s.tool].timeout_seconds,
                 private=REGISTRY[s.server, s.tool].private) for s, _, _ in steps]


def image_candidate(path):
    """Match VIPS discover_recipe, including bad files with a known image suffix."""
    if path.suffix.lower() in {'.jpeg', '.jpg', '.png', '.tif', '.tiff', '.gif', '.webp',
                               '.bmp', '.pgm', '.ppm', '.heic'}:
        return True
    flags = os.O_RDONLY | getattr(os, 'O_BINARY', 0) | getattr(os, 'O_NOFOLLOW', 0)
    fd = os.open(path, flags | getattr(os, 'O_NONBLOCK', 0))
    try:
        require(stat.S_ISREG(os.fstat(fd).st_mode), 'file_required')
        prefix = os.read(fd, 12)
    finally:
        os.close(fd)
    return (prefix.startswith((b'BM', b'\x89PNG\r\n\x1a\n', b'\xff\xd8\xff', b'GIF87a', b'GIF89a',
                               b'II*\0', b'MM\0*'))
            or prefix[:2] in (b'P5', b'P6') and prefix[2:3].isspace()
            or prefix[4:8] == b'ftyp' and prefix[8:12] in (b'heic', b'heix', b'hevc', b'hevx')
            or prefix[:4] == b'RIFF' and prefix[8:12] == b'WEBP')


def scan_path(root, path, images):
    rel = path.relative_to(root)
    name = relative(rel.as_posix())
    require(len(name.encode()) <= (512 if images else 1024)
            and not any(c in name for c in '[]\x7f'), 'unsafe_path')
    if not images:
        require('%' not in name and not any(part.startswith(('-', '@', '~')) for part in rel.parts),
                'unsafe_path')


def scan_files(root, folder, depth, images):
    """Count all entries, including those excluded by the discovery policy."""
    pending = [(folder, depth)]
    visited = 0
    while pending:
        folder, remaining = pending.pop()
        scan_path(root, folder, images)
        fs.locate(folder, roots=[root], discover=True)
        require(stat.S_ISDIR(plain(folder).st_mode), 'directory_required')
        with os.scandir(folder) as entries:
            for entry in entries:
                visited += 1
                require(visited <= (4096 if images else 500), 'directory_limit')
                path = folder / entry.name
                try:
                    fs.check(path, discover=True)
                except fs.Denied as exc:
                    if exc.code in ('hidden', 'protected_path', 'system'):
                        continue
                    raise
                info = plain(path)
                if stat.S_ISDIR(info.st_mode):
                    if remaining:
                        pending.append((path, remaining - 1))
                    continue
                scan_path(root, path, images)
                if not images or image_candidate(path):
                    yield path, info.st_size


def directory_files(root, step, request, vips_limit=32):
    """Select only complete, bounded scans. Check the limits before hashing files."""
    images = step.server == 'vips'
    folder = root / request['inputs']['source']['directory']
    depth = 0 if images else request.get('options', {}).get('depth', 0)
    require(type(depth) is int and 0 <= depth <= 2, 'depth_limit')
    file_limit = min(32, vips_limit) if images else 100
    matches = []
    total = 0
    with fs.scope():
        for path, size in scan_files(root, folder, depth, images):
            require(len(matches) < file_limit, 'selection_limit')
            total += size
            require(size <= 64 * 1024**2 and (images or total <= 256 * 1024**2), 'file_limit')
            if step.tool == 'inventory_document_metadata':
                require(path.suffix.lower() in {'.md', '.markdown', '.html', '.htm', '.xhtml'},
                        'unsupported_document')
                require(size <= 2 * 1024**2, 'file_limit')
            matches.append(path)
    require(matches, 'no_matches')
    return sorted(matches, key=lambda path: path.as_posix())


def manifest(host, compiled, flow=None, *, vips_limit=32):
    """Pin files and glob matches. Bind directory membership only for v1 requests."""
    from suite_contract import operation

    artifacts, steps, seen = {}, [], {}
    root = host.roots['source']
    requests = {t.id: t.request for t in flow.steps if t.request is not None} if flow else {}
    for step, names, _ in compiled:
        inputs = []
        counts = {}
        request = requests.get(step.id)
        rules = operation(public(step.server), step.tool)['inputs'] if request is not None else []
        directory = directory_scan(step.server, step.tool, rules)
        if directory:
            require(names == [request['inputs']['source']['directory']], 'unsupported_directory_selection')
        for name in names:
            path = root / name
            wildcard = '*' in name or '?' in name
            fs.locate(path, roots=[root], glob=wildcard, discover=True)
            matches = []
            if directory:
                matches = directory_files(root, step, request, vips_limit)
            elif wildcard:
                for index, match in enumerate(path.parent.iterdir()):
                    require(index < 4096, 'directory_limit')
                    if match.match(path.name):
                        matches.append(match)
                require(matches, 'no_matches')
            else:
                matches.append(path)
            counts[name] = len(matches)
            for match in sorted(matches):
                fs.locate(match, roots=[root], discover=True)
                require(match.exists(), 'missing_source')
                if request is not None:
                    require(match.is_file(), 'file_required')
                if match.is_dir():
                    continue
                rel = match.relative_to(root).as_posix()
                if rel not in seen:
                    require(len(seen) < 10000, 'file_limit')
                    key = 'input.' + str(len(seen))
                    seen[rel] = key
                    artifacts[key] = artifact(host.roots, 'source', rel, 'application/octet-stream',
                                              'input', key, 'retained')
                inputs.append(seen[rel])
        if request is not None:
            check_selection(root, rules, request, counts)
        steps.append(step.model_copy(update={'inputs': inputs}))
    return Manifest(policy_digest=host.policy, steps=steps, artifacts=artifacts)


def check_selection(root, rules, request, counts):
    """Count each selected occurrence, including overlapping glob patterns."""
    for rule in rules:
        value = request.get('inputs', {}).get(rule['role'])
        if value is None:
            continue
        items = value if rule['many'] else [value]
        total = 0
        for item in items:
            if 'directory' in item and rule['field'] == 'input_directory':
                total += counts[item['directory']]
                continue
            if 'path' in item and '$file' not in item:
                require((root / item['path']).is_file(), 'file_required')
            total += counts[item['glob']] if 'glob' in item else 1
        require(total <= rule['max_resolved'], 'selection_limit')
