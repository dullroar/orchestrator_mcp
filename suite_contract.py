"""Read the local v1 vocabulary. This module never authorizes or runs a call.

The two JSON files are portable. The host joins them to the reviewed catalog.
Use loads before validation to retain duplicate-key detection. Use operation
with a public ID and exact name. validate_request checks the vocabulary only.
The compiler must still check native schemas, grants, counts after expansion,
references, approval, paths in options and the live policy.
"""
import json
import re
from copy import deepcopy
from functools import cache

from jsonschema import Draft202012Validator

from bindings import OPTIONS, VALUES
from runtime import internal, public, require
from suite_catalog import BASELINE, COORDINATOR, indexed


def _unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), 'duplicate_key')
    return result


def loads(text):
    value = json.loads(text, object_pairs_hook=_unique)
    json.dumps(value, allow_nan=False)
    return value


SCHEMA = loads(BASELINE.with_name('v1.schema.json').read_text(encoding='utf-8'))
ROLES = loads(BASELINE.with_name('roles.json').read_text(encoding='utf-8'))
VALIDATOR = Draft202012Validator(SCHEMA)
PROBES = {'archive': 'list_archive_formats', 'ffmpeg': 'list_media_formats',
          'file_metadata': 'capabilities', 'mbox': 'capabilities',
          'pandoc': 'list_pandoc_formats', 'vips': 'list_image_formats'}


def validate(kind, value):
    """Validate a named wire shape. Do not echo private values in errors."""
    data = json.dumps(value, allow_nan=False).encode()
    require(len(data) <= (524288 if kind in ('step', 'request') else 16 * 1024**2),
            'contract_limit')
    require(VALIDATOR.evolve(schema=SCHEMA['$defs'][kind]).is_valid(value),
            'invalid_' + kind)
    if kind == 'step':
        key = value['server'], value['tool']
        require(key in _operations() and key[0] != COORDINATOR, 'unknown_peer_operation')
        if 'request' in value:
            validate_request(*key, value['request'])
    elif kind == 'operation':
        bindings = value['inputs'] + value['outputs']
        roles = [b['role'] for b in bindings]
        require(len(roles) == len(set(roles)), 'duplicate_role')
        fields = [b['field'] for b in bindings + value['options']]
        fields.extend(b['selector'] for b in bindings if 'selector' in b)
        require(len(fields) == len(set(fields)), 'duplicate_field')
    elif kind == 'discovery':
        tools = [op['tool'] for op in value['operations']]
        require(tools == sorted(set(tools)), 'invalid_page')
        for op in value['operations']:
            validate('operation', op)
    elif kind == 'result':
        require((value['server'], value['tool']) in _operations(), 'unknown_operation')
        items = {item['id']: item for item in value['items']}
        require(len(items) == len(value['items']), 'duplicate_item')
        require(all(i['status'] != 'ok' or not i.get('errors') for i in items.values()),
                'inconsistent_item')
        if value['status'] == 'ok':
            require(not value['errors'] and all(i['status'] == 'ok' for i in items.values()),
                    'incomplete_result')
        for artifact in value['artifacts']:
            require(artifact['item_id'] in items, 'unknown_item')
            if artifact['verified']:
                require(items[artifact['item_id']]['status'] == 'ok' and value['status'] in ('ok', 'partial'),
                        'failed_artifact')


def _approval(server, options):
    if 'preview' in options:
        return 'preview_token'
    if 'dry_run' in options:
        return 'dry_run'
    if 'token' in options:
        return 'job_token' if server == COORDINATOR else 'token'
    return 'none'


def _describe(row, spec, table):
    server, tool = row['server'], row['tool']
    policy = row['policy']
    require(policy is not None and public(internal(server)) == server, 'unclassified')
    native = row['inputs']
    paths, required = native['paths'], native['required']
    covered = set()

    def binding(name, output):
        rule = table['bindings'][name]
        field, kind = rule['field'], rule['kind']
        require(output == (rule['role'] == 'destination'), 'wrong_direction')
        many = rule.get('many', False)
        object_item = kind in {'item', 'expected_file', 'member', 'pair', 'identified_file',
                               'patch', 'landmark', 'selection'}
        expected = 'object' if object_item else 'string'
        if rule.get('redacted'):
            expected += '|null'
        if many:
            expected = f'array[{expected}]'
        require(paths.get(field) in (expected, expected + '|null'), 'binding_mismatch')
        covered.add(field)
        if 'selector' in rule:
            require(paths.get(rule['selector']) == 'boolean', 'invalid_selector')
            covered.add(rule['selector'])
        return {**dict(many=False, glob=False, min_count=1, max_resolved=1),
                **rule, 'required': field in required}

    inputs = [binding(name, False) for name in spec['inputs']]
    outputs = [binding(name, True) for name in spec['outputs']]
    options = spec['options']
    if tool == 'capabilities' and 'contract_version' in paths:
        options = ['contract_version', 'tool', 'limit', 'cursor']
    if server == COORDINATOR and tool == 'workflow_status' and 'contract_version' in paths:
        options = [*options, 'contract_version']
    reserved = set() if server == COORDINATOR else OPTIONS | {'root', 'root_id', 'overwrite'}
    require(covered | set(options) == {k for k in paths if '.' not in k} - reserved,
            'unclassified_field')
    units = {k: unit for k, unit in table['units'].items()
             if k in paths and k.split('.')[0] in options}
    units.update(spec.get('units', {}))
    page = None
    page_key = 'cursor' if tool == 'capabilities' and 'cursor' in options else spec.get('page')
    if page_key:
        page = dict(table['pages'][page_key], terminal=None, query='same_selection')
        require(page['field'] in options and VALUES.get(page['field']) == page['next']
                and page['type'] == paths[page['field']].split('|')[0], 'invalid_continuation')
    exception = spec.get('native_only')
    if exception is not None:
        example = exception['example']
        require(isinstance(example, dict), 'invalid_example')
        _native_fields(native, '', example)
    probe = PROBES.get(server)
    if tool in {'list_roots', 'capabilities', 'version', probe}:
        probe = None
    proofs = ['native_status']
    if outputs or tool in {'extract', 'run_extraction_job', 'apply_metadata_manifest'}:
        proofs.append('artifact_receipt_if_written')
    if 'proof' in spec:
        proofs.append(spec['proof'])
    elif spec['action'] == 'verify':
        proofs.append(spec['meaning'])
    op = dict(tool=tool, action=spec['action'], subject=spec['subject'], meaning=spec['meaning'],
              inputs=inputs, outputs=outputs, schema_digest=row['schema_digest'],
              options=[dict(field=k, type=paths[k], required=k in required) for k in options],
              units=units, continuation=page, approval=_approval(server, options),
              availability='unknown', reason='not_probed', effect=policy['effect'],
              private=policy['private'], probe=probe, proofs=proofs,
              limits=dict(request_bytes=524288, timeout_seconds=policy['timeout_seconds']),
              native_only=exception['reason'] if exception is not None else None,
              details=spec.get('details', {}))
    validate('operation', op)
    return op


def build(catalog, table):
    """Join by qualified identity. Neither a name count nor a fallback class is safe."""
    rows = indexed(catalog)
    specs = table['operations']
    require({f'{s}.{t}' for s, t in rows} == specs.keys(), 'unclassified_operation')
    result = {}
    for (server, tool), row in rows.items():
        op = _describe(row, specs[f'{server}.{tool}'], table)
        require(op['probe'] is None or (server, op['probe']) in rows, 'unknown_probe')
        result[server, tool] = op
    return result


@cache
def _catalog(legacy=False):
    catalog = loads(BASELINE.read_text(encoding='utf-8'))
    if legacy:
        return catalog
    rows = indexed(catalog)
    changes = indexed(loads(BASELINE.with_name('v1-delta.json').read_text(encoding='utf-8')))
    rows.update(changes)
    return dict(operations=[rows[key] for key in sorted(rows)])


@cache
def _operations(legacy=False):
    if not legacy:
        return build(_catalog(), ROLES)
    catalog = _catalog(True)
    table = ROLES['operations']
    return build(catalog, dict(ROLES, operations={s+'.'+t: table[s+'.'+t] for s, t in indexed(catalog)}))


@cache
def _rows():
    return indexed(_catalog())


def operation(server, tool, *, legacy=False):
    """Return a fresh advisory descriptor. Never interpret a bare name as a route."""
    ops = _operations(True) if legacy else _operations()
    require((server, tool) in ops, 'unknown_operation')
    return deepcopy(ops[server, tool])


def candidates(action, subject=None):
    """Return qualified choices for clarification. The caller must select a server and tool."""
    return sorted(key for key, op in _operations().items()
                  if op['action'] == action and (subject is None or op['subject'] == subject))


def _input_matches(rule, value, options):
    kind = rule['kind']
    if 'glob' in value:
        return rule['glob']
    if 'redacted' in value:
        return rule.get('redacted') and options.get('order') == 'given'
    if kind == 'document' and 'text' in value:
        return bool(options.get('source_format'))
    if kind in {'file', 'document', 'message', 'mailbox'}:
        return 'path' in value and value.keys() <= {'path', '$file'}
    if kind == 'directory':
        return 'directory' in value
    if kind == 'pair':
        return 'left' in value and 'right' in value
    if kind == 'identified_file':
        return 'source_id' in value
    if kind in {'item', 'expected_file', 'member'}:
        extra = {'item': set(), 'expected_file': {'expected_size', 'expected_sha256'},
                 'member': {'member'}}[kind]
        return value.keys() - {'$file'} == {'id', 'path'} | extra
    return False


def _native_value(native, field, value):
    """Check the catalog's flattened types, including nested option records."""
    paths = native['paths']
    require(field in paths, 'unknown_option')
    types = re.findall(r'array\[[a-z|]+\]|[a-z]+', paths[field])
    if isinstance(value, list):
        arrays = [t[6:-1].split('|') for t in types if t.startswith('array[')]
        require(arrays and all(any(VALIDATOR.TYPE_CHECKER.is_type(v, t) for t in arrays[0])
                               for v in value), 'invalid_array')
        if 'object' in arrays[0]:
            for item in value:
                _native_fields(native, field + '[].', item)
    else:
        require(any(VALIDATOR.TYPE_CHECKER.is_type(value, t) for t in types
                    if not t.startswith('array[')), 'invalid_type')
        if isinstance(value, dict):
            _native_fields(native, field + '.', value)


def _native_fields(native, prefix, obj):
    # Opaque native maps (such as previous manifest revisions) have no named children.
    if prefix and not any(k.startswith(prefix) for k in native['paths']):
        return
    for path in native['required']:
        if path.startswith(prefix) and '.' not in path[len(prefix):]:
            require(path[len(prefix):] in obj, 'missing_field')
    for name, value in obj.items():
        _native_value(native, prefix + name, value)


def validate_request(server, tool, request):
    """Check role syntax before any native argument construction or expansion."""
    validate('request', request)
    op = operation(server, tool)
    require(op['native_only'] is None, 'native_only')
    native = _rows()[server, tool]['inputs']
    options = request.get('options', {})
    require(options.keys() <= {o['field'] for o in op['options']}, 'unknown_option')
    for option in op['options']:
        field = option['field']
        require(not option['required'] or field in options, 'missing_option')
        if field not in options:
            continue
        value = options[field]
        unit = op['units'].get(field, '')
        if '|' in unit:
            require(value in unit.split('|'), 'invalid_unit')
        if field in VALUES and isinstance(value, dict):
            if field in ROLES['pages']:
                require(op['continuation'] and op['continuation']['field'] == field,
                        'invalid_continuation')
            require(set(value) == {'$result'}, 'invalid_reference')
            validate('name', value['$result'])
        elif field in {'token', 'expected_preview', 'plan_id'}:
            raise ValueError('result_reference_required')
        else:
            _native_value(native, field, value)
        if field == 'extra_args':
            for flag in value or []:
                if flag.startswith(op['details']['reference_option']):
                    validate('path', flag.partition('=')[2])
    if op['approval'] == 'preview_token':
        require((options.get('preview') is False) == ('expected_preview' in options),
                'preview_mismatch')
    inputs, outputs = request.get('inputs', {}), request.get('outputs', {})
    require(inputs.keys() <= {b['role'] for b in op['inputs']}
            and outputs.keys() <= {b['role'] for b in op['outputs']}, 'unknown_role')
    glob = False
    for rule in op['inputs']:
        role = rule['role']
        if role not in inputs:
            require(not rule['required'], 'missing_input')
            continue
        value = inputs[role]
        require(isinstance(value, list) == rule['many'], 'wrong_cardinality')
        values = value if rule['many'] else [value]
        require(rule['min_count'] <= len(values) <= rule['max_resolved'], 'wrong_cardinality')
        for item in values:
            require(_input_matches(rule, item, options), 'wrong_input_kind')
            glob |= 'glob' in item
    for rule in op['outputs']:
        output = outputs.get(rule['role'])
        if output is None:
            require(not rule['required'] and not glob, 'missing_destination')
            continue
        kind = rule['on_glob'] if glob and 'on_glob' in rule else rule['kind']
        require(set(output) == ({'path'} if kind == 'file' else {'directory'}), 'wrong_destination')
