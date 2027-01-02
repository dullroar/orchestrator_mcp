"""Compile typed calls. A reference can supply data, never the next operation."""
import json
import re
from pathlib import PureWindowsPath

from jsonschema import Draft202012Validator

from runtime import (REGISTRY, Manifest, Step, Workflow, artifact, component,
                     contract, fs, identity, internal, public, require)

OPTIONS = {'input_root', 'output_root', 'allow_hydration', 'allow_appdata_write', 'include_hidden'}
PATHS = {'input', 'input_path', 'input_paths', 'subtitles', 'overlay_path', 'source', 'donor',
         'path', 'paths', 'path_a', 'path_b', 'identities_path', 'input_directory', 'directory',
         'record'}
DEST = {'output', 'destination', 'output_directory', 'output_path', 'output_file'}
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


def prepare(task, previous=None):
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


def manifest(host, compiled, flow=None):
    """Pin exact files and glob matches. Folder scans retain their typed server semantics."""
    artifacts, steps, seen = {}, [], {}
    root = host.roots['source']
    requests = {t.id: t.request for t in flow.steps if t.request is not None} if flow else {}
    for step, names, _ in compiled:
        inputs = []
        counts = {}
        for name in names:
            path = root / name
            wildcard = '*' in name or '?' in name
            fs.locate(path, roots=[root], glob=wildcard, discover=True)
            matches = []
            if wildcard:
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
                if step.id in requests and wildcard:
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
        if step.id in requests:
            check_selection(root, step, requests[step.id], counts)
        steps.append(step.model_copy(update={'inputs': inputs}))
    return Manifest(policy_digest=host.policy, steps=steps, artifacts=artifacts)


def check_selection(root, step, request, counts):
    """Count each selected occurrence, including overlapping glob patterns."""
    from suite_contract import operation

    for rule in operation(public(step.server), step.tool)['inputs']:
        value = request.get('inputs', {}).get(rule['role'])
        if value is None:
            continue
        items = value if rule['many'] else [value]
        total = 0
        for item in items:
            if 'directory' in item:
                require((root / item['directory']).is_dir(), 'directory_required')
            elif 'path' in item and '$file' not in item:
                require((root / item['path']).is_file(), 'file_required')
            total += counts[item['glob']] if 'glob' in item else 1
        require(total <= rule['max_resolved'], 'selection_limit')
