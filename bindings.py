"""Compile typed calls. A reference can supply data, never the next operation."""
import json
import re
from pathlib import PureWindowsPath

from jsonschema import Draft202012Validator

from runtime import (REGISTRY, Manifest, Step, Workflow, artifact, component,
                     contract, fs, internal, public, require)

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
    tasks = [step.model_copy(update={'arguments': substitute(step.arguments, parameters, used)})
             for step in workflow.steps]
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
    paths, deps = set(), set(task.depends)
    require(len(deps) == len(task.depends), 'duplicate_dependency')
    server = internal(task.server)
    require((server, task.tool) in REGISTRY, 'unapproved_tool')
    require(not (OPTIONS & task.arguments.keys()), 'reserved_option')
    require(task.arguments.get('overwrite') in (None, False, 'reject'), 'overwrite_denied')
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
                    require(name in previous[ref]['files'], 'unverified_file')
                return name
            if '$result' in value:
                ref = value['$result']
                require(set(value) == {'$result'} and isinstance(ref, str) and k in VALUES,
                        'invalid_result_reference')
                deps.add(ref)
                if previous is None:
                    if k == 'cursor' and server == 'mbox':
                        return '0' * 64 + ':0'
                    return 0 if k in ('start', 'offset', 'start_index') else '0' * 64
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
    require(len(json.dumps(flow.model_dump())) <= 512 * 1024, 'workflow_limit')
    seen, compiled = set(), []
    for task in flow.steps:
        require(not (task.arguments.get('source_is_file') is False and
                     isinstance(task.arguments.get('source'), dict)), 'invalid_file_reference')
        args, deps, paths, prior = prepare(task)
        require(task.id not in seen and set(deps) <= seen, 'dependency')
        seen.add(task.id)
        server = internal(task.server)
        version, schema = contract(clients, server, task.tool)
        require(server in clients, 'missing_server')
        policy = REGISTRY[server, task.tool]
        require(not task.retries or policy.retryable, 'non_idempotent')
        desc = clients[server][1][task.tool]
        validate_args(desc.input_schema, args)
        step = Step(id=task.id, depends=deps, server=server, tool=task.tool, version=version,
                    schema_digest=schema, inputs=[], role=policy.effect, retries=task.retries)
        compiled.append((step, paths, prior))
    return compiled


def describe(steps):
    return [dict(id=s.id, server=public(s.server), tool=s.tool, depends=s.depends,
                 effect=s.role, retries=s.retries, timeout_seconds=REGISTRY[s.server, s.tool].timeout_seconds,
                 private=REGISTRY[s.server, s.tool].private) for s, _, _ in steps]


def manifest(host, compiled):
    """Pin exact files and glob matches. Folder scans retain their typed server semantics."""
    artifacts, steps, seen = {}, [], {}
    root = host.roots['source']
    for step, names, _ in compiled:
        inputs = []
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
            for match in sorted(matches):
                fs.locate(match, roots=[root], discover=True)
                require(match.exists(), 'missing_source')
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
        steps.append(step.model_copy(update={'inputs': inputs}))
    return Manifest(policy_digest=host.policy, steps=steps, artifacts=artifacts)
