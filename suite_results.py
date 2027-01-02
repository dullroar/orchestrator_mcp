"""Project native returns into private v1 results. Only public_summary is public."""
import json
import re
from copy import deepcopy

import suite_contract as contract
from runtime import require


_CATEGORIES = {
    'rejected_input': {'invalid_input', 'invalid_argument', 'invalid_archive', 'path_denied',
                       'permission_denied', 'limit_exceeded', 'bad_coordinates', 'schema_mismatch'},
    'backend_unavailable': {'backend_unavailable', 'unsupported_capability', 'decoder_unavailable'},
    'stale_approval': {'stale_approval', 'plan_changed', 'changed_plan', 'approval_required',
                       'preview_mismatch', 'stale_preview'},
    'conflict': {'conflict', 'already_exists'},
    'verification_failed': {'verification_failed', 'readback', 'readback_mismatch', 'size_mismatch',
                            'digest_mismatch', 'changed', 'changed_during_read', 'source_changed'},
    'stale_cursor': {'stale_cursor', 'stale_inventory'},
}
_PUBLIC_ERRORS = set(_CATEGORIES) | {'transport_failure', 'native_error', 'conversion_failed',
                                    'unknown_result', 'result_limit', 'cursor_loop'}
_PUBLIC_WARNINGS = {'gif_inspection_only', 'detection_partial', 'missing_duration',
                    'domain_warning', 'incomplete', 'deferred', 'unverified_output'}


def _category(row):
    error = row.get('error')
    code = row.get('code', error.get('code') if isinstance(error, dict) else error)
    if code is None:
        code = row.get('status')
    return next((name for name, codes in _CATEGORIES.items() if code in codes), 'native_error')


def _check(condition):
    require(condition, 'unknown_result')


def _count(value):
    return type(value) is int and value >= 0


def _rows(data, field):
    rows = data[field]
    _check(isinstance(rows, list) and len(rows) <= 10000 and all(isinstance(r, dict) for r in rows))
    return rows


def _item(key, status='ok', *, error=None, warnings=()):
    _check(isinstance(key, str) or _count(key))
    return dict(id=str(key), status=status, details={}, warnings=list(warnings),
                errors=[error] if error else [])


def _pandoc(data):
    # Recognize only outcome markers. Never extract a destination from a line.
    _check(('result' in data) != ('text' in data))
    data = data['result'] if 'result' in data else data['text']
    _check(isinstance(data, str) and data)
    if data.startswith('Error:'):
        return [_item(0, 'error', error='conversion_failed')]
    lines = data.splitlines()
    _check(0 < len(lines) <= 4096)
    if len(lines) == 1 and re.fullmatch(r'Written to .+', data) and '→ Error:' not in data:
        return [_item(0)]
    items = []
    for index, line in enumerate(lines):
        match = re.fullmatch(r'\[.+?\] → (Written to .+|Error:.*)', line)
        _check(match and line.count('→') == 1)
        failed = match[1].startswith('Error:')
        items.append(_item(index, 'error', error='conversion_failed') if failed else _item(index))
    return items


def _gpx(tool, data):
    items = []
    for index, row in enumerate(_rows(data, 'files')):
        _check(isinstance(row['file'], str) and row['file'])
        key = row.get('id', index)
        if tool == 'validate_gpx':
            status = row['status']
            _check(status in ('ok', 'warnings', 'invalid') and 'ok' not in row and 'error' not in row)
            issues = _rows(row, 'issues')
            _check(all(i['severity'] in ('info', 'warning', 'error') for i in issues))
            errors = [i for i in issues if i['severity'] == 'error']
            if status == 'invalid' or errors:
                code = errors[0]['category'] if errors else None
                items.append(_item(key, 'error', error=_category(dict(code=code))))
            else:
                items.append(_item(key, warnings=['domain_warning'] if issues else []))
        else:
            _check(type(row['ok']) is bool and 'status' not in row)
            if row['ok'] and 'error' not in row:
                items.append(_item(key))
            else:
                items.append(_item(key, 'error', error=_category(row)))
    _check(items)
    if tool.startswith('export_'):
        _check(type(data['published']) is bool)
        if not data['published']:
            for item in items:
                if item['status'] == 'ok':
                    item.update(status='partial', warnings=['unverified_output'])
    return items


def _media(tool, data):
    items = []
    for index, row in enumerate(_rows(data, 'results') if 'results' in data else [data]):
        _check(type(row['ok']) is bool and row.get('status', 'ok') == 'ok')
        if not row['ok'] or 'error' in row:
            items.append(_item(index, 'error', error=_category(row)))
        elif tool == 'probe':
            media = row['media']
            _rows(media, 'streams')
            duration = media['duration_seconds']
            _check(duration is None or type(duration) in (float, int) and duration >= 0)
            _check(type(media['detection_partial']) is bool)
            warnings = ['missing_duration'] if duration is None else []
            if media['detection_partial']:
                warnings.append('detection_partial')
            items.append(_item(index, 'partial' if warnings else 'ok', warnings=warnings))
        else:
            _check(_count(row['artifact']['size_bytes']) and row['artifact']['size_bytes'] > 0)
            items.append(_item(index))
    _check(items)
    return items


def _images(tool, data):
    review = tool == 'review_images'
    _check(data['status'] in ('ok', 'partial'))
    if review or tool == 'prepare_image_batch':
        _check(type(data['dry_run']) is bool)
    rows = _rows(data, 'results') if review or 'results' in data else [data]
    items = []
    for index, row in enumerate(rows):
        key = row['index'] if review else index
        _check(_count(key))
        notices = row.get('source', row).get('capability_notices', [])
        _check(isinstance(notices, list))
        warnings = ['gif_inspection_only'] if 'gif_inspection_only' in notices else []
        if row.get('warnings') or notices and not warnings:
            warnings.append('domain_warning')
        status = row['status']
        if status == 'error' or 'error' in row or row.get('ok', True) is not True:
            items.append(_item(key, 'error', error=_category(row), warnings=warnings))
        elif review and status == 'deferred':
            items.append(_item(key, 'partial', warnings=['deferred']))
        else:
            _check(status == 'ok')
            if tool in ('get_info', 'verify_decode'):
                _check(_count(row['width']) and _count(row['height']))
                if tool == 'verify_decode' and row['preservation_ok'] is not True:
                    warnings.append('incomplete')
            else:
                _check(isinstance(row['output_file'], str) and row['output_file'])
            limited = 'gif_inspection_only' in warnings or 'incomplete' in warnings
            items.append(_item(key, 'partial' if limited else 'ok', warnings=warnings))
    _check(items)
    return items


def _archive(tool, data):
    items = []
    for row in _rows(data, 'rows'):
        key = row['id']
        expected = 'match' if tool == 'verify_files' else 'ok'
        if row['status'] != expected or 'error' in row or row.get('issues') or row.get('ok', True) is not True:
            items.append(_item(key, 'error', error=_category(row)))
        else:
            if tool == 'verify_files':
                contract.validate('digest', row['sha256'])
            items.append(_item(key))
    return items


def _record(tool, data, proofs):
    contract.validate('digest', data['source_sha256'])
    if 'record_sha256' in data or tool == 'preserve_metadata':
        contract.validate('digest', data['record_sha256'])
    else:
        # A JPEG ledger checks the payloads without a separate record digest.
        _check(data['format'] == 'JPEG' and 'record_bytes' not in data)
    _check(isinstance(data['coverage'], str) and data['coverage'])
    if tool == 'preserve_metadata' and data['status'] == 'preview':
        contract.validate('digest', data['preview_token'])
        return [_item(0, 'preview')]
    _check(data['status'] == 'ok' and type(data['verified']) is bool)
    verified = data['verified']
    proofs.append(dict(scope='source_record', status='verified' if verified else 'failed',
                       evidence=['record_byte_checks'], limits=['bytes_only', 'not_embedded']))
    return [_item(0) if verified else _item(0, 'error', error='verification_failed')]


def _items(server, tool, data, proofs):
    if (server, tool) == ('pandoc', 'pandoc_convert'):
        return _pandoc(data)
    if server == 'mbox' and tool in ('inspect_mbox', 'export_metadata_csv'):
        contract.validate('digest', data['source_id'])
        _check(_count(data['messages']))
        if tool == 'export_metadata_csv':
            _check(_count(data['rows']) and data['rows'] == data['messages'])
        if data['next_cursor'] is not None:
            _check(re.fullmatch(data['source_id'] + r':[1-9][0-9]{0,19}', data['next_cursor']))
        return [_item(data['source_id'], warnings=['domain_warning'] if data.get('issues') else [])]
    if server == 'gpx' and tool in ('inspect_gpx', 'summarize_gpx', 'validate_gpx', 'aggregate_gpx',
                                    'summarize_timing', 'export_summary_csv', 'export_points_csv',
                                    'export_waypoints_csv', 'export_segment_csv', 'export_laps_csv',
                                    'export_elevation_profile'):
        return _gpx(tool, data)
    if server == 'ffmpeg' and tool in ('probe', 'generate_thumbnail', 'convert_audio', 'convert_video'):
        return _media(tool, data)
    if server == 'vips' and tool in ('review_images', 'get_info', 'verify_decode', 'resize_image',
                                     'convert_image', 'thumbnail', 'prepare_image_batch'):
        return _images(tool, data)
    if server == 'archive' and tool in ('list_members', 'inventory', 'inspect_manifest', 'verify_files'):
        return _archive(tool, data)
    if server == 'file_metadata' and tool in ('preserve_metadata', 'verify_metadata_record'):
        return _record(tool, data, proofs)
    if (server, tool) == ('archive', 'create_zip'):
        contract.validate('digest', data['token'])
        if data['status'] == 'preview':
            return [_item(0, 'preview')]
        _check(data['status'] == 'verified')
        contract.validate('digest', data['sha256'])
        return [_item(0)]
    if (server, tool) == ('archive', 'inspect_archive'):
        _check(type(data['complete']) is bool)
        return [_item(data['id'], 'ok' if data['complete'] else 'partial')]
    if tool == 'list_roots':
        _check(all(isinstance(data[k], list) for k in ('input_roots', 'output_roots')))
    elif (server, tool) == ('mbox', 'capabilities'):
        _check(data['format'] == 'mbox' and _count(data['max_messages']))
    elif (server, tool) == ('ffmpeg', 'list_media_formats'):
        _check(data['ok'] is True and isinstance(data['profiles'], dict))
    elif (server, tool) == ('file_metadata', 'inventory_suffixes'):
        _check(isinstance(data['suffixes'], dict) and data['status'] in ('ok', 'incomplete'))
    elif (server, tool) == ('file_metadata', 'inspect_file'):
        _check(data['filesystem']['status'] == 'ok')
    else:
        raise ValueError('unknown_result')
    return [_item(0)]


def _project(result, data, op, seen_cursors, is_error):
    server, tool = result['server'], result['tool']
    if is_error and not isinstance(data, dict):
        result['errors'].append('native_error')
        return
    if isinstance(data, str) and (server, tool) != ('pandoc', 'pandoc_convert'):
        data = contract.loads(data)
    if isinstance(data, str):
        data = dict(result=data)
    _check(isinstance(data, dict))
    status = data.get('status', 'ok')
    if is_error or 'error' in data or status in ('error', 'failed') or data.get('ok') is False:
        result['errors'].append(_category(data))
        return
    if status == 'cancelled':
        result['status'] = 'cancelled'
        return
    _check(status in ('ok', 'partial', 'incomplete', 'preview') or
           status == 'verified' and (server, tool) == ('archive', 'create_zip'))
    _check(data.get('ok', True) is True)
    _check(all(type(data[k]) is bool for k in ('dry_run', 'complete', 'partial') if k in data))
    page = op['continuation']
    if page:
        cursor = data[page['next']]
        if cursor is not None:
            _check(_count(cursor) if page['type'] == 'integer' else isinstance(cursor, str) and cursor)
            require(cursor not in seen_cursors, 'cursor_loop')
        result['next_cursor'] = cursor
    items = _items(server, tool, data, result['proofs'])
    result['items'] = items
    preview = status == 'preview' or data.get('dry_run', False)
    if preview:
        for item in items:
            if item['status'] == 'ok':
                item['status'] = 'preview'
    errors = result['errors']
    warnings = result['warnings']
    if data.get('warnings'):
        warnings.append('domain_warning')
    if data.get('errors'):
        errors.extend(_category(e) for e in _rows(data, 'errors'))
    incomplete = status in ('partial', 'incomplete') or data.get('complete') is False or data.get('partial', False)
    if incomplete:
        warnings.append('incomplete')
    for item in items:
        errors.extend(item['errors'])
        warnings.extend(item['warnings'])
    result['errors'] = list(dict.fromkeys(errors))
    result['warnings'] = list(dict.fromkeys(warnings))
    states = {item['status'] for item in items}
    if incomplete or 'partial' in states or (errors and states - {'error'}):
        result['status'] = 'partial'
    elif not errors:
        result['status'] = 'preview' if preview else 'ok'


def project_result(server, tool, native, *, seen_cursors=(), transport_error=False,
                   is_error=False, artifacts=()):
    """Use the public operation ID and the original JSON value or MCP text.

    Supply all cursors used for this query. Set is_error for an MCP tool error.
    Only the caller can bind artifacts to items after checking host receipts.
    Never take this argument from a peer. The projection grants no retry.
    Item order indexes details.native. The caller retains the original value
    separately if the private projection exceeds the state limit.
    """
    op = contract.operation(server, tool)
    result = dict(contract_version=1, server=server, tool=tool, status='error',
                  items=[], artifacts=[], warnings=[], errors=[], next_cursor=None,
                  proofs=[], details=dict(automatic_retry=False))
    try:
        # Include the error envelope in the limit. A malformed return can
        # fit in the store by itself and exceed the limit with the envelope.
        encoded = json.dumps(dict(result, errors=['unknown_result'],
                                  details=dict(result['details'], native=native)), allow_nan=False)
        require(len(encoded) <= 16 * 1024**2, 'result_limit')
        result['details'] = json.loads(encoded)['details']
        if transport_error:
            result['errors'].append('transport_failure')
        else:
            _project(result, result['details']['native'], op, seen_cursors, is_error)
        contract.validate('result', result)
    except (KeyError, TypeError, ValueError, AttributeError, RecursionError) as exc:
        code = str(exc)
        if code in ('contract_limit', 'result_limit'):
            result['details'].pop('native', None)
            code = 'result_limit'
        elif code != 'cursor_loop':
            code = 'unknown_result'
        result.update(status='error', items=[], proofs=[], warnings=[], errors=[code], next_cursor=None)
        contract.validate('result', result)
    if artifacts:
        # Reject invalid host bindings instead of downgrading a failed row.
        result['artifacts'] = deepcopy(list(artifacts))
        contract.validate('result', result)
        ids = [a['id'] for a in result['artifacts']]
        require(len(set(ids)) == len(ids), 'duplicate_artifact')
        if any(a['verified'] for a in result['artifacts']):
            result['proofs'].append(dict(scope='bytes', status='verified',
                                         evidence=['receipt'], limits=['bytes_only']))
        if any(not a['verified'] for a in result['artifacts']):
            result['warnings'].append('unverified_output')
            if result['status'] == 'ok':
                result['status'] = 'partial'
        contract.validate('result', result)
    return result


def public_summary(result):
    """Return counts and fixed codes. Even a code-shaped string can contain private data."""
    contract.validate('result', result)
    return dict(status=result['status'], item_count=len(result['items']),
                artifact_count=len(result['artifacts']), has_more=result['next_cursor'] is not None,
                warnings=sorted(_PUBLIC_WARNINGS.intersection(result['warnings'])),
                errors=sorted(_PUBLIC_ERRORS.intersection(result['errors'])))
