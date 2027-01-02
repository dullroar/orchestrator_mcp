"""Compile one workflow step without expanding paths or calling a peer."""
import re
from copy import deepcopy

import suite_contract as contract
from bindings import VALUES, prepare, relative, validate_args
from runtime import Task, require


def _input(value, server):
    if 'redacted' in value:
        return None
    if 'text' in value:
        return value['text']
    if 'directory' in value:
        return value['directory']
    if 'left' in value:
        return {side: _input(item, server) for side, item in value.items()}
    if 'glob' in value:
        pattern = value['glob']
        # Pandoc treats a final ** as a recursive scan.
        require(server != 'pandoc' or pattern.split('/')[-1] != '**', 'recursive_glob')
        require('[' not in pattern.rpartition('/')[0], 'directory_glob')
        return pattern

    path = value['path']
    require(path != '.', 'file_required')
    # These peers also detect bracket patterns. The host pins only * and ?.
    require(server not in ('gpx', 'pandoc') or '[' not in path, 'ambiguous_path')
    if '$file' in value:
        path = {'$file': value['$file'], 'path': path}
    if 'member' in value:
        require(relative(value['member']) != '.', 'file_required')
    if 'id' in value or 'source_id' in value:
        record = dict(value, path=path)
        record.pop('$file', None)
        return record
    return path


def _arguments(server, op, request):
    args = request.get('options', {})
    inputs = request.get('inputs', {})
    for rule in op['inputs']:
        if rule['role'] not in inputs:
            continue
        value = inputs[rule['role']]
        if 'selector' in rule:
            args[rule['selector']] = 'text' not in value
        args[rule['field']] = ([_input(item, server) for item in value] if rule['many']
                               else _input(value, server))
    for rule in op['outputs']:
        target = request.get('outputs', {}).get(rule['role'])
        if target:
            if 'path' in target:
                require(target['path'] != '.', 'file_required')
            args[rule['field']] = target.get('path', target.get('directory'))
    return args


def _pandoc(args):
    if args.get('source_is_file') is False:
        require(isinstance(args['source'], str) and args.get('source_format'), 'inline_required')
    for field in ('to', 'source_format'):
        if args.get(field) is not None:
            require(re.fullmatch(r'[a-zA-Z0-9_]+(?:[+-][a-zA-Z0-9_]+)*', args[field]),
                    'invalid_format')
    # Keep the peer's formatting options. Only reference-doc may introduce a path.
    seen = set()
    for flag in args.get('extra_args') or []:
        name, _, value = flag.partition('=')
        name = {'-s': '--standalone', '--table-of-contents': '--toc'}.get(name, name)
        require(name not in seen, 'duplicate_option')
        seen.add(name)
        if name == '--reference-doc':
            contract.validate('path', value)
            require(relative(value) != '.', 'file_required')
        else:
            require(re.fullmatch(
                r'-s|--(toc|table-of-contents|standalone|number-sections|strip-comments|'
                r'preserve-tabs|ascii|no-highlight|wrap=(auto|none|preserve)|'
                r'markdown-headings=(atx|setext)|columns=[1-9][0-9]{0,3}|'
                r'toc-depth=[1-6]|eol=(lf|crlf|native))', flag), 'unsupported_option')


def _selection(task, *omit):
    """Compare the effective arguments. Never insert defaults into a call."""
    native = contract._rows()[task.server, task.tool]['inputs']
    return {key: value for key, value in task.arguments.items()
            if key not in omit and (key not in native['defaults'] or value != native['defaults'][key])}


def _check_nested(value):
    # prepare walks all maps, including opaque records such as archive.previous.
    # Only top-level options have a reviewed scalar producer.
    if isinstance(value, dict):
        require('$result' not in value, 'invalid_result_reference')
        for child in value.values():
            _check_nested(child)
    elif isinstance(value, list):
        for child in value:
            _check_nested(child)


def _matches(task, field, producer, op):
    if task.server != producer.server:
        return False
    args, prior = task.arguments, producer.arguments
    same = producer.tool == task.tool
    if field == 'expected_preview':
        if task.tool == 'transfer_webp_metadata':
            return (same and args.get('preview') is False and prior.get('preview', True) is True
                    and 'preview_sha256' in args and 'preview_sha256' not in prior
                    and _selection(task, 'preview', field, 'preview_sha256') == _selection(producer, 'preview'))
        return (same and args.get('preview') is False and prior.get('preview', True) is True
                and _selection(task, 'preview', field) == _selection(producer, 'preview'))
    if field in ('token', 'plan_id') and task.server == 'archive':
        if task.tool in ('extract', 'verify_extraction'):
            return (producer.tool == 'plan_extraction'
                    and _selection(task, 'token', 'limit') == _selection(producer, 'start', 'limit'))
        if task.tool == 'run_extraction_job':
            return (producer.tool == 'cache_extraction_plan' and args['token'] == args['plan_id']
                    and _selection(task, 'token', 'plan_id', 'action', 'batch_size')
                    == _selection(producer, 'cursor'))
        omit = ('token', 'start', 'limit') if task.tool == 'convert_archive' else ('token',)
        return same and prior.get('token') is None and _selection(task, *omit) == _selection(producer, *omit)
    if field == 'source_id' and task.server == 'mbox':
        tools = {'export_attachment': {'inspect_eml'},
                 'export_eml': {'inspect_mbox', 'export_metadata_csv'}}
        return producer.tool in tools.get(task.tool, ()) and args['path'] == prior['path']
    if field == 'inventory_digest' and task.server == 'archive':
        mode = args.get('mode', 'list')
        if producer.tool == 'inspect_archive':
            return args['items'] == [prior['item']] and mode == 'list'
        return (same and mode in ('list', 'hash') and mode == prior.get('mode', 'list')
                and args['items'] == prior['items'])
    if op['continuation'] and op['continuation']['field'] == field:
        # A mailbox export writes each page to a new file.
        omit = [field, *(out['field'] for out in op['outputs'])]
        if task.tool == 'list_members':
            omit.append('inventory_digest')
        return same and _selection(task, *omit) == _selection(producer, *omit)
    return False


def compile_step(step, schema, *, producers=None):
    """Return a native Task after parameter expansion.

    Pass the selected peer's input schema and earlier compiled tasks by ID.
    Pass raw JSON to detect duplicate keys, or decode with suite_contract.loads.
    Keep references in the task. prepare uses placeholders for schema checks.
    Execution must call prepare again with verified files and private results.
    """
    if isinstance(step, str):
        step = contract.loads(step)
    contract.validate('step', step)
    data = deepcopy(step)
    op = contract.operation(step['server'], step['tool'])
    if 'request' in data:
        data['arguments'] = _arguments(step['server'], op, data.pop('request'))
    task = Task.model_validate(data)
    args = task.arguments
    checked, deps, _, _ = prepare(task)
    validate_args(schema, checked)
    if task.server == 'pandoc' and task.tool == 'pandoc_convert':
        _pandoc(args)
    require(args.get('expected_destination_sha256') is None, 'overwrite_denied')
    if op['approval'] == 'preview_token' and 'expected_preview' in schema['properties']:
        require((args.get('preview') is False) == (args.get('expected_preview') is not None),
                'preview_mismatch')
    producers = producers or {}
    require(task.id not in producers and all(d in producers and producers[d].id == d for d in deps),
            'dependency')
    for field, value in args.items():
        if field in VALUES and isinstance(value, dict) and '$result' in value:
            require(_matches(task, field, producers[value['$result']], op), 'wrong_producer')
        elif field in ('expected_preview', 'token', 'plan_id'):
            require(value is None, 'result_reference_required')
        else:
            _check_nested(value)
    return task
