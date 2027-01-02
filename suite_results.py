"""Project native returns into private v1 results. Only public_summary is public."""
import json
import re
from collections import Counter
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
    data = _string_result(data)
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


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _strings(values):
    return isinstance(values, list) and all(_text(v) for v in values)


def _counts(data, *names):
    _check(all(_count(data[k]) for k in names))


def _number(value):
    return type(value) in (float, int) and value >= 0


def _digest(value):
    contract.validate('digest', value)


def _clean(row):
    _check(isinstance(row, dict) and 'error' not in row and not row.get('errors')
           and row.get('ok', True) is True and row.get('status', 'ok') == 'ok'
           and row.get('verified', True) is True)


def _limited(key, limited):
    return _item(key, 'partial', warnings=['incomplete']) if limited else _item(key)


def _page(data, field='rows', cursor='next'):
    rows = _rows(data, field)
    _counts(data, 'total')
    _check(len(rows) <= data['total'])
    if data[cursor] is not None:
        _check(rows and len(rows) <= data[cursor] < data['total'])
    return rows


def _string_result(data):
    _check(('result' in data) != ('text' in data))
    value = data.get('result', data.get('text'))
    _check(_text(value))
    return value


def _pandoc_formats(data):
    if 'result' in data or 'text' in data:
        value = _string_result(data)
        formats = r'[a-z0-9_+-]+(?:, [a-z0-9_+-]+)*'
        if re.fullmatch(r'pandoc [0-9]+(?:\.[0-9]+)+\n\nInput formats:\n' + formats +
                        r'\n\nOutput formats:\n' + formats, value):
            return [_item(0)]
        data = contract.loads(value)
        _clean(data)
    _check(re.fullmatch(r'[0-9]+(?:\.[0-9]+)+', data['version']))
    for key in ('readers', 'writers'):
        _check(isinstance(data[key], dict) and all(_text(k) and _text(v) for k, v in data[key].items()))
    _check(_strings(data['unavailable_readers']))
    return [_item(0)]


_CSV = dict(export_summary_csv='summary.v1', export_points_csv='points.v1',
            export_waypoints_csv='waypoints.v1', export_segment_csv='segments.v1',
            export_laps_csv='laps.v1', export_elevation_profile='profile.v1')


def _gpx(tool, data):
    if tool in ('write_gpx', 'write_kml'):
        _counts(data, 'points', 'segments', 'waypoints', 'bytes')
        _check(data['verified'] is True and data['bytes'] and _text(data['output_path']))
        if tool == 'write_kml':
            _counts(data, 'resolved_count')
            _check(data['resolved_count'] == 1 and _strings(data['warnings'])
                   and set(data['warnings']) <= {'times_omitted', 'metadata_omitted', 'grouping_omitted'})
        return [_item(0)]
    _check(data.get('schema', 'gpx_mcp.v1') == 'gpx_mcp.v1')
    if tool in ('aggregate_gpx', 'compare_gpx'):
        _check(data['object_kind'] in ('track', 'route'))
    if tool == 'compare_gpx':
        delta = data['delta_b_minus_a']
        _check(_strings(data['comparability_notes']) and isinstance(delta, dict))
        for key in ('a', 'b'):
            _clean(data[key])
            _counts(data[key], 'objects', 'points', 'segments')
            _check(_text(data[key]['file']))
        for name in ('objects', 'points', 'segments'):
            _check(type(delta[name]) is int and delta[name] == data['b'][name] - data['a'][name])
        return [_item(key, warnings=['domain_warning'] if data['comparability_notes'] else [])
                for key in ('a', 'b')]
    files = _rows(data, 'files')
    _check(files)
    mixed = any(r.get('ok') is False for r in files)
    items = []
    total = 0
    for index, row in enumerate(files):
        _check(_text(row['file']))
        key = row.get('id', index)
        if tool == 'validate_gpx':
            status = row['status']
            _check(status in ('ok', 'warnings', 'invalid') and 'ok' not in row and 'error' not in row)
            issues = _rows(row, 'issues')
            _check(all(i['severity'] in ('info', 'warning', 'error') and _text(i['category']) for i in issues))
            errors = [i for i in issues if i['severity'] == 'error']
            if status == 'invalid' or errors:
                code = errors[0]['category'] if errors else None
                items.append(_item(key, 'error', error=_category(dict(code=code))))
            else:
                _check((status == 'warnings') == any(i['severity'] == 'warning' for i in issues))
                items.append(_item(key, warnings=['domain_warning'] if issues else []))
            continue
        _check(type(row['ok']) is bool and 'status' not in row)
        if not row['ok'] or 'error' in row:
            items.append(_item(key, 'error', error=_category(row)))
            continue
        if tool in _CSV:
            # Step 05 also accepts a mixed summary with object details only.
            # This has no evidence of a published file for that item.
            if tool == 'export_summary_csv' and 'rows' not in row and 'csv_schema' not in data:
                _check(_rows(row, 'objects') and mixed)
                items.append(_limited(key, True))
                continue
            _counts(row, 'rows')
            total += row['rows']
        elif tool == 'aggregate_gpx':
            _counts(row, 'objects')
            total += row['objects']
        else:
            objects = _rows(row, 'objects')
            for obj in objects:
                _clean(obj)
            if tool == 'inspect_gpx':
                _counts(row, 'tracks', 'routes', 'segments', 'points', 'waypoints')
                _check(len(objects) == row['tracks'] + row['routes'])
                for obj in objects:
                    _counts(obj, 'index', 'points', 'segments')
                    _check(obj['kind'] in ('track', 'route'))
                _check(all(sum(o[k] for o in objects) == row[k] for k in ('points', 'segments')))
            elif tool == 'summarize_timing':
                _check(_number(data['policy']['moving_threshold_mps']))
                for obj in objects:
                    _check(type(obj['timed']) is bool and _number(obj['moving_s']))
            else:
                _check(tool == 'summarize_gpx' and (objects or _count(row['waypoints'])))
                for obj in objects:
                    _check(any(_number(obj.get('distance_' + u)) for u in ('km', 'mi', 'm')))
        items.append(_item(key))
    if tool == 'aggregate_gpx':
        _counts(data['aggregate'], 'object_count')
        _check(data['aggregate']['object_count'] == total)
    if tool in _CSV:
        _check(type(data['published']) is bool)
        if 'csv_schema' in data or any(i['status'] == 'ok' for i in items):
            _check(data['csv_schema'] == _CSV[tool] and _text(data['output_path']))
            _check(_strings(data['columns']) and data['columns'])
            _counts(data, 'rows')
            _check(data['rows'] == (total if data['published'] else 0))
        if not data['published']:
            for item in items:
                if item['status'] == 'ok':
                    item.update(status='partial', warnings=['unverified_output'])
    return items


def _streams(media):
    rows = _rows(media, 'streams')
    for stream in rows:
        _clean(stream)
        _counts(stream, 'index')
        _check(_text(stream['type']))
    _check(len({r['index'] for r in rows}) == len(rows))


def _media_output(row):
    _clean(row)
    _check(_text(row['output']))
    artifact = row['artifact']
    _clean(artifact)
    _counts(artifact, 'size_bytes')
    _check(artifact['size_bytes'] and artifact['streams'])
    _streams(artifact)


def _media_write(tool, row):
    # Older single-file results contain only the measured artifact size.
    if tool in ('generate_thumbnail', 'convert_audio', 'convert_video') and set(row) == {'ok', 'artifact'}:
        _clean(row['artifact'])
        _counts(row['artifact'], 'size_bytes')
        _check(row['artifact']['size_bytes'])
        if 'streams' in row['artifact']:
            _streams(row['artifact'])
        return
    request = row.get('requested', {})
    if tool == 'join_clips':
        sources = _rows(row, 'sources')
        _check(len(sources) >= 2 and request['mode'] in ('normalize', 'copy'))
        for source in sources:
            _clean(source)
            _check(_text(source['input']))
            _counts(source['selected_streams'], 'video')
    else:
        _check(_text(row['input']))
        selected = row['selected_streams']
        _check(isinstance(selected, dict) and selected and all(_count(i) for i in selected.values()))
        if tool in ('convert_audio', 'extract_audio', 'normalize_audio', 'create_waveform',
                    'trim_silence', 'split_audio_channels'):
            _check('audio' in selected)
        elif tool == 'extract_subtitles':
            _check('subtitle' in selected and row['subtitle_treatment'] == 'plain_text')
        elif tool == 'trim_media':
            _check('audio' in selected or 'video' in selected)
        else:
            _check('video' in selected)
    if tool == 'split_audio_channels':
        if request['mode'] == 'split':
            outputs = _rows(row, 'artifacts')
            _check('artifact' not in row and len(outputs) == 2 and outputs[0]['output'] != outputs[1]['output'])
            for output in outputs:
                _media_output(output)
            return
        _check(request['mode'] == 'mono')
    elif tool == 'generate_thumbnail':
        _check(_number(request['timestamp_seconds']))
    elif tool == 'extract_audio':
        _check(_number(request['start_seconds']) and
               (request['duration_seconds'] is None or _number(request['duration_seconds'])))
    elif tool == 'trim_media':
        _check(_number(request['start_seconds']) and _number(request['end_seconds'])
               and request['start_seconds'] < request['end_seconds'])
    elif tool == 'resize_video':
        _counts(request, 'width', 'height')
        _check(request['width'] and request['height'] and request['mode'] in ('fit', 'pad'))
    elif tool == 'burn_subtitles':
        _check(row['subtitle_treatment'] == 'burned')
    elif tool == 'rotate_video':
        _check(request['turn'] in ('clockwise_90', 'counterclockwise_90', 'half_turn'))
    elif tool == 'normalize_audio':
        _check(request['preset'] == 'speech')
        for side in ('before', 'after'):
            _clean(row[side])
            _check(type(row[side]['integrated_lufs']) in (int, float))
    elif tool == 'create_contact_sheet':
        _counts(request, 'columns', 'rows')
        _check(request['columns'] and request['rows'])
    elif tool == 'create_waveform':
        _counts(request, 'width', 'height')
        timing = row['processed_range_seconds']
        _check(_number(timing['start']) and _number(timing['duration']))
    elif tool == 'trim_silence':
        _check(request['edges'] in ('both', 'leading', 'trailing'))
        _check(all(_number(row[k]) for k in ('original_duration_seconds', 'final_duration_seconds', 'removed_seconds')))
    _check('artifacts' not in row)
    _media_output(row)


def _media(tool, data):
    if tool == 'list_media_formats':
        _check(data['ok'] is True and isinstance(data['profiles'], dict))
        for profile in data['profiles'].values():
            _check(profile['tool'] in ('convert_video', 'convert_audio') and type(profile['available']) is bool)
        return [_item(0)]
    items = []
    for index, row in enumerate(_rows(data, 'results') if 'results' in data else [data]):
        _check(type(row['ok']) is bool and row.get('status', 'ok') == 'ok')
        if not row['ok'] or 'error' in row:
            items.append(_item(index, 'error', error=_category(row)))
        elif tool == 'probe':
            media = row['media']
            _clean(media)
            _streams(media)
            duration = media['duration_seconds']
            _check(duration is None or _number(duration))
            _check(type(media['detection_partial']) is bool)
            warnings = ['missing_duration'] if duration is None else []
            if media['detection_partial']:
                warnings.append('detection_partial')
            items.append(_item(index, 'partial' if warnings else 'ok', warnings=warnings))
        else:
            _media_write(tool, row)
            items.append(_item(index))
    _check(items)
    return items


def _dimensions(row):
    _counts(row, 'width', 'height')
    _check(row['width'] and row['height'])


def _image_evidence(tool, row):
    if tool == 'image_histogram':
        _counts(row, 'bins', 'sample_count')
        counts = row['counts']
        _check(row['channel'] in ('luma', 'red', 'green', 'blue', 'alpha') and row['bins'] in (16, 32, 64, 256))
        _check(isinstance(counts, list) and all(map(_count, counts)) and len(counts) == row['bins']
               and sum(counts) == row['sample_count'] > 0)
        return
    if tool == 'split_channels':
        channels = _rows(row, 'channels')
        _check(_text(row['output_directory']) and channels)
        for channel in channels:
            _clean(channel)
            _dimensions(channel)
            _check(_text(channel['channel']) and _text(channel['output_file']))
        _check(len(set(c['output_file'] for c in channels)) == len(channels))
        _check(len(set(c['channel'] for c in channels)) == len(channels))
        return
    if tool == 'make_image_pyramid':
        _dimensions(row)
        _check(_text(row['descriptor']) and _text(row['output_directory']))
        levels = _rows(row, 'levels')
        _counts(row, 'tile_count')
        for index, level in enumerate(levels):
            _counts(level, 'level', 'tile_count')
            _check(level['level'] == index)
        _check(sum(r['tile_count'] for r in levels) == row['tile_count'] > 0)
        return
    if tool in ('get_info', 'verify_decode'):
        _dimensions(row)
        return
    _check(_text(row['output_file']))
    if tool not in ('resize_image', 'review_images') or 'width' in row or 'height' in row:
        _dimensions(row)
    if tool == 'recover_preview':
        _check(row['recovery'] == 'tolerant' and row['preservation_ok'] is False)
    elif tool == 'extract_page':
        _counts(row, 'page_index', 'page_count')
        _check(row['page_index'] < row['page_count'])
    elif tool == 'trim_border':
        rect = row['rectangle']
        _counts(rect, 'top', 'left', 'width', 'height')
        _check(rect['width'] == row['width'] and rect['height'] == row['height'])
    elif tool == 'make_tiled_tiff':
        _counts(row, 'tile_width', 'tile_height', 'levels')
        _check(row['compression'] == 'deflate' and row['levels'] > 0)
    elif tool == 'strip_icc':
        _check(row['icc_present'] is False)


def _pairs(tool, data):
    items = []
    for row in _page(data, 'results', 'next_offset'):
        key = row['pair_id']
        _digest(key)
        _check(row['original'] == 'unknown' and row['removal_authorized'] is False and _strings(row['reasons']))
        if row.get('status') == 'error' or 'error' in row:
            items.append(_item(key, 'error', error=_category(row)))
            continue
        _clean(row)
        sides = [row['left'], row['right']]
        _check(all(_text(s['source_id']) for s in sides))
        if any(s.get('status') == 'error' or 'error' in s for s in sides):
            items.append(_item(key, 'error', error='native_error'))
            continue
        for side in sides:
            _digest(side['sha256'])
            _counts(side, 'bytes')
            if tool == 'compare_renderings':
                _clean(side)
                _dimensions(side)
            else:
                _check(side['status'] in ('ok', 'incomplete') and isinstance(side['capture'], dict))
        if tool == 'compare_renderings':
            _check(row['status'] == 'ok')
            _clean(row['assessment'])
            _check(_number(row['assessment']['peak_error']) and row['assessment']['coverage'] == 'full_extent')
        else:
            for diff in _rows(row, 'differences'):
                _check(_text(diff['field']) and diff['presence'] in ('left', 'right', 'both'))
        items.append(_limited(key, row['reasons'] or any(s.get('status') == 'incomplete' for s in sides)))
    return items


def _images(tool, data):
    review = tool == 'review_images'
    _check(data['status'] in ('ok', 'partial'))
    if tool in ('list_image_formats', 'capabilities'):
        formats = data
        if tool == 'capabilities':
            _check(data['backend'] == 'libvips' and _text(data['version']) and isinstance(data['formats'], dict))
            formats = data['conversions']
            _clean(formats)
        _check(formats['tool'] == 'convert_image' and _strings(formats['inputs']) and _strings(formats['outputs']))
        for key in ('profiles', 'formats'):
            _check(isinstance(formats[key], dict) and formats[key])
            _check(all(type(r['available']) is bool for r in formats[key].values()))
        return [_item(0)]
    if tool == 'preflight_publish':
        _check(data['operation'] in ('crop_image', 'create_contact_sheet') and data['extension'] == '.png'
               and data['publishable'] is True)
        return [_item(0)]
    if tool == 'compare_renderings':
        return _pairs(tool, data)
    batch = review or tool == 'prepare_image_batch'
    if batch:
        _check(type(data['dry_run']) is bool)
    rows = _rows(data, 'results') if batch or 'results' in data else [data]
    items = []
    for index, row in enumerate(rows):
        key = row['index'] if review else index
        _check(_count(key))
        notices = row.get('source', row).get('capability_notices', [])
        _check(_strings(notices) and _strings(row.get('warnings', [])))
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
            _image_evidence(tool, row)
            if tool == 'verify_decode':
                _check(type(row['preservation_ok']) is bool)
                if not row['preservation_ok'] or row.get('full_decode', True) is not True or row.get('truncated'):
                    warnings.append('incomplete')
            if tool == 'recover_preview':
                warnings.append('incomplete')
            limited = 'gif_inspection_only' in warnings or 'incomplete' in warnings
            items.append(_item(key, 'partial' if limited else 'ok', warnings=warnings))
    _check(items)
    if review:
        deferred = [r['index'] for r in rows if r['status'] == 'deferred']
        _check(data['next_index'] == (deferred[0] if deferred else None))
    return items


def _extraction(tool, data):
    progress = data['status'] == 'progress'
    _counts(data, 'remaining', 'completed' if progress else 'verified')
    remaining = data['remaining']
    if tool == 'run_extraction_job':
        _counts(data, 'total')
        if progress:
            _check(data['completed'] + remaining == data['total'])
            return [_limited(0, remaining)]
        _digest(data['plan_id'])
        _check(data['verified'] + remaining == data['total'])
    _digest(data['token'])
    _check(data['folder'] == 'job-' + data['token'][:24])
    _check(data['status'] == ('paused' if remaining else 'verified'))
    _check(tool != 'verify_extraction' or not remaining)
    return [_limited(0, remaining)]


def _conversion(data):
    _check(data['status'] in ('preview', 'verified'))
    for name in ('token', 'source_sha256', 'manifest_sha256'):
        _digest(data[name])
    _counts(data, 'expanded_bytes')
    _check(_text(data['destination']) and _text(data['to']))
    if data['status'] == 'verified':
        _check(_text(data['output']))
        if data['to'].lower() == 'folder':
            _check(data['sha256'] is None)
        else:
            _digest(data['sha256'])
    rows = _page(data)
    for row in rows:
        _clean(row)
        _counts(row, 'bytes')
        _check(type(row['directory']) is bool and _text(row['name']))
        if row['directory']:
            _check(row['sha256'] is None)
        else:
            _digest(row['sha256'])
    if len(rows) == data['total']:
        _check(sum(r['bytes'] for r in rows) == data['expanded_bytes'])
    return [_item(i) for i in range(len(rows))]


def _archive(tool, data):
    if tool in ('capabilities', 'list_archive_formats'):
        formats = data
        if tool == 'capabilities':
            _check(_strings(data['inventory_formats']) and _text(data['version']))
            formats = data['conversion']
            _clean(formats)
        _check(all(_strings(formats[k]) and formats[k] for k in ('read', 'write', 'compression')))
        _counts(formats['limits'], 'entries', 'expanded', 'layers')
        return [_item(0)]
    if tool == 'create_zip':
        _digest(data['token'])
        _check(data['status'] in ('preview', 'verified'))
        if data['status'] == 'verified':
            _digest(data['sha256'])
        if 'entries' in data or 'expanded_bytes' in data:
            _counts(data, 'entries', 'expanded_bytes')
            _check(data['entries'] and _text(data['destination']))
        return [_item(0)]
    if tool == 'convert_archive':
        return _conversion(data)
    if tool in ('run_extraction_job', 'extract', 'verify_extraction'):
        return _extraction(tool, data)
    if tool == 'inspect_archive':
        _check(type(data['complete']) is bool)
        if data['complete']:
            _digest(data['inventory_digest'])
            _digest(data['sha256'])
            _counts(data, 'entries', 'rejected')
            _check(not data['rejected'] and not data['reasons'])
        return [_limited(data['id'], not data['complete'])]
    items = []
    if tool == 'compare_archives':
        _rows(data, 'errors')
        for index, row in enumerate(_page(data)):
            _clean(row)
            _digest(row['sha256'])
            _counts(row, 'size', 'logical_repeat_bytes')
            copies = _rows(row, 'locations')
            _check(len(copies) > 1 and row['size'] > 0 and
                   row['logical_repeat_bytes'] == row['size'] * (len(copies) - 1))
            for copy in copies:
                _clean(copy)
                _counts(copy, 'size')
                _check(copy['status'] == 'ok' and _text(copy['id']) and copy['size'] == row['size']
                       and copy['sha256'] == row['sha256'])
            items.append(_item(index))
        return items
    if tool == 'index_blogger_page':
        _digest(data['page']['sha256'])
        _check(_text(data['page']['id']))
        for row in _page(data):
            _clean(row)
            _digest(row['occurrence_id'])
            _check(re.fullmatch('text-v1:[a-f0-9]{64}', row['body_fingerprint']) and _strings(row['warnings']))
            items.append(_limited(row['occurrence_id'], row['warnings']))
        for row in _rows(data, 'comparisons'):
            _check(_strings(row['flags']) and row['status'] == ('review' if row['flags'] else 'match'))
            items.append(_limited(row['id'], row['flags']))
        return items
    plan = tool in ('plan_extraction', 'cache_extraction_plan')
    if plan:
        _digest(data['token'])
        _check(data['folder'] == 'job-' + data['token'][:24])
        _counts(data, 'bytes', 'rejected')
        if tool == 'cache_extraction_plan':
            _digest(data['plan_id'])
            _counts(data, 'expires')
            if data['next_cursor'] is not None:
                _check(re.fullmatch(data['plan_id'] + r'\.[1-9][0-9]*', data['next_cursor']))
        rows = _page(data) if tool == 'plan_extraction' else _rows(data, 'rows')
        _counts(data, 'total')
        rejected = sum(r['status'] != 'ok' for r in rows)
        _check(rejected <= data['rejected'] <= data['total'] - len(rows) + rejected)
        if len(rows) == data['total']:
            _check(sum(r['size'] for r in rows if r['status'] == 'ok') == data['bytes'])
    else:
        _check(tool in ('list_members', 'inventory', 'inspect_manifest', 'verify_files'))
        rows = _page(data) if tool == 'list_members' and 'total' in data else _rows(data, 'rows')
        if tool in ('inspect_manifest', 'verify_files') and 'manifest' in data:
            _digest(data['manifest'])
    # A compact change report can identify unchanged IDs without revisions.
    changes_only = tool == 'inspect_manifest' and 'manifest' not in data and any(
        row['status'] == 'changed' for row in rows)
    for row in rows:
        key = row['id']
        _check(_text(key))
        expected = 'match' if tool == 'verify_files' else 'ok'
        if row['status'] != expected or 'error' in row or row.get('issues') or row.get('ok', True) is not True:
            items.append(_item(key, 'error', error=_category(row)))
            continue
        if tool == 'verify_files':
            _digest(row['sha256'])
            if 'manifest' in data:
                _counts(row, 'size')
        elif tool == 'inventory':
            _check(_text(row['path']) and _text(row['root']))
            _counts(row, 'size')
        elif tool == 'inspect_manifest':
            if not changes_only:
                _digest(row['revision'])
                _counts(row, 'size')
        else:
            _counts(row, 'size')
            _check(_text(row['name']) and type(row['directory']) is bool)
            if plan:
                _check(_text(row['destination']))
            if (plan or data.get('content_verified')) and not row['directory']:
                _digest(row['sha256'])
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


def _tally(counts, expected):
    _check(isinstance(counts, dict) and all(map(_count, counts.values())) and counts == expected)


def _field_limits(fields):
    _check(isinstance(fields, dict) and fields)
    limited = False
    for field, details in fields.items():
        state = details['status']
        _check(_text(field) and 'error' not in details and state in
               ('present', 'consistent', 'missing', 'unsupported', 'incomplete', 'conflicting', 'ambiguous'))
        observations = _rows(details, 'observations')
        for obs in observations:
            _check(obs['field'] == field and obs['status'] in ('present', 'missing') and 'error' not in obs)
        if state in ('present', 'consistent'):
            _check(any(o['status'] == 'present' for o in observations))
        limited |= state in ('unsupported', 'incomplete', 'conflicting', 'ambiguous')
    return limited


def _read_fields(row, document):
    _clean(row)
    _check(row['status'] == 'ok' and _text(row['format']) and _text(row['backend']))
    if document:
        _check(row['backend'] == 'pandoc' and _text(row['source_format'])
               and isinstance(row['attributes'], dict) and _strings(row['omitted_attributes']))
    return _field_limits(row['fields'])


def _audit_counts(data, rows):
    _check(isinstance(data['by_format'], dict) and isinstance(data['counts'], dict)
           and 0 < len(data['counts']) <= 8)
    totals = {field: Counter() for field in data['counts']}
    by_format = {}
    for row in rows:
        group = by_format.setdefault(row.get('format', 'unknown'), {f: Counter() for f in totals})
        if row['status'] == 'ok':
            _check(set(row['fields']) == totals.keys())
        for field, counts in totals.items():
            details = row.get('fields', {}).get(field, row)
            state = details['status']
            for counter in (counts, group[field]):
                counter[state] += 1
                if details.get('observed_status', state) in ('present', 'consistent', 'ambiguous', 'conflicting'):
                    counter['with_values'] += 1
    _check(data['by_format'].keys() == by_format.keys())
    for actual, expected in [(data['counts'], totals)] + [
            (data['by_format'][fmt], group) for fmt, group in by_format.items()]:
        _check(actual.keys() == expected.keys())
        for field, counts in expected.items():
            _tally(actual[field], counts)


def _metadata_scan(tool, data):
    _check(data['status'] in ('ok', 'incomplete'))
    if tool == 'inventory_suffixes' and 'visited' not in data:
        _check(data['status'] == 'incomplete' and data['suffixes'] == {})
        return []
    _counts(data, 'visited')
    if tool in ('inventory_suffixes', 'largest_files', 'audit_metadata'):
        _counts(data, 'entries')
        _check(data['entries'] >= data['visited'] and isinstance(data['skipped'], dict)
               and all(map(_count, data['skipped'].values())))
    if tool == 'inventory_suffixes':
        _check(isinstance(data['suffixes'], dict))
        for row in data['suffixes'].values():
            _clean(row)
            _counts(row, 'files', 'logical_bytes', 'online_only')
            _check(row['online_only'] <= row['files'])
        _check(sum(r['files'] for r in data['suffixes'].values()) == data['visited'])
        return [_item(0)]
    rows = _rows(data, 'files')
    _check(len(rows) <= data['visited'])
    if tool == 'largest_files':
        _check(data.get('published', True) is True)
        if 'preview_token' in data:
            _digest(data['preview_token'])
            _check('published' not in data)
        for row in rows:
            _clean(row)
            _digest(row['id'])
            _counts(row, 'logical_bytes')
            _check(type(row['placeholder']) is bool)
        return [_item(r['id']) for r in rows]
    _check(_strings(data['limits']) and _strings(data['unprocessed']))
    if tool == 'audit_metadata':
        if data['next_cursor'] is not None:
            _digest(data['next_cursor'])
        _tally(data['status_counts'], Counter(r['status'] for r in rows))
    if tool == 'audit_sensitive_metadata':
        _check(type(data['include_values']) is bool and isinstance(data['coverage'], dict))
        _check(set(data['counts']) <= {'location', 'device_identifier'})
    if tool == 'find_missing_metadata':
        paths = {}
        for row in rows:
            paths.setdefault(row['status'], []).append(row['path'])
        _check(paths == data['paths_by_status'])
    else:
        _audit_counts(data, rows)
    items = []
    for i, row in enumerate(rows):
        _check(_text(row['path']))
        key = row['id'] if tool == 'audit_metadata' else i
        if row['status'] in ('error', 'unreadable', 'unsupported') or 'error' in row:
            items.append(_item(key, 'error', error=_category(row)))
        elif row['status'] == 'incomplete':
            items.append(_limited(key, True))
        elif tool == 'find_missing_metadata':
            _check(type(row['present']) is bool and row['status'] in ('present', 'missing', 'conflicting'))
            items.append(_limited(key, row['status'] == 'conflicting'))
        else:
            items.append(_limited(key, _read_fields(row, tool == 'inventory_document_metadata')))
    return items


_SET_FIELDS = dict(set_author='creator', set_description='description', set_copyright='copyright')


def _preview(data):
    _check(data['status'] in ('preview', 'ok'))
    if data['status'] == 'preview':
        _digest(data['preview_token'])
        _check('after' not in data and 'verified_tags' not in data)
        return True
    _check('preview_token' not in data and _text(data['destination']))
    return False


def _metadata_write(tool, data):
    preview = _preview(data)
    if tool == 'export_metadata_csv':
        _counts(data, 'file_count', 'bytes')
        _check(data['bytes'] and _text(data['destination']))
        return [_item(0)]
    if preview:
        _digest(data['source_sha256'])
    if tool == 'strip_metadata':
        _check(_text(data['coverage']) and _strings(data['checked_tags']) and data['checked_tags'])
        _check(preview or data['remaining_selected_tags'] == [])
    elif tool == 'set_gps':
        if not preview:
            _check(_strings(data['verified_tags']) and
                   {'GPS:GPSLatitude', 'GPS:GPSLongitude', 'GPS:GPSLatitudeRef',
                    'GPS:GPSLongitudeRef'} <= set(data['verified_tags']))
    elif tool == 'normalize_metadata_dates':
        _check(_text(data['original']['date']) and _text(data['normalized']['date'])
               and data['normalized']['offset'] == '+00:00')
        if not preview:
            _check(data['verified_tags'] == ['ExifIFD:DateTimeOriginal', 'ExifIFD:OffsetTimeOriginal',
                                             'ExifIFD:SubSecTimeOriginal'])
    else:
        _check(_strings(data['targets']) and data['targets'])
        _field_limits(data['before'])
        if tool == 'copy_metadata':
            _digest(data['donor_sha256'])
        else:
            _check(_strings(data['fields']) and set(data['fields']) == set(data['before']))
            if tool in _SET_FIELDS:
                _check(data['fields'] == [_SET_FIELDS[tool]])
        if not preview:
            _check(set(data['before']) == set(data['after']))
            limited = _field_limits(data['after'])
            return [_limited(0, limited or any(v['status'] != 'present' for v in data['after'].values()))]
    return [_item(0)]


def _manifest(data):
    rows = _rows(data, 'files')
    _check(rows)
    counts = Counter(r['status'] for r in rows)
    _tally(data['counts'], counts)
    _check(not (counts['preview'] and counts['ok']))
    _check(data['status'] == ('incomplete' if counts['error'] else rows[0]['status']))
    items = []
    for index, row in enumerate(rows):
        _check(_text(row['source']) and _text(row['destination']))
        if row['status'] == 'error':
            items.append(_item(index, 'error', error=_category(row)))
        else:
            _check('error' not in row and row.get('ok', True) is True and _strings(row['targets']) and row['targets'])
            if _preview(row):
                _digest(row['source_sha256'])
            items.append(_item(index, row['status']))
    return items


def _landmarks(data):
    refs, rows = _rows(data, 'references'), _rows(data, 'results')
    coverage = data['coverage']
    _check(rows and refs and _strings(data['unknown_position']))
    for name, group in (('references', refs), ('candidates', rows)):
        _counts(coverage, name, 'located_' + name, 'timed_' + name)
        _check(coverage[name] == len(group) and max(coverage['located_' + name], coverage['timed_' + name]) <= len(group))
        for row in group:
            _clean(row)
            _check(_text(row['source_id']) and row['position_status'] in
                   ('ok', 'incomplete', 'missing', 'conflicting', 'stale', 'no_reference'))
            _check(row['time_status'] in ('ok', 'floating', 'missing', 'incomplete', 'conflicting',
                                          'unknown_camera', 'no_reference', 'incompatible_clock'))
    _check(len(data['unknown_position']) == len(rows) - coverage['located_candidates'])
    items = []
    for row in rows:
        _check(type(row['within_radius']) is bool and type(row['within_window']) is bool)
        items.append(_limited(row['source_id'], row['position_status'] != 'ok'
                              or row['time_status'] not in ('ok', 'floating')))
    return items


def _metadata(tool, data, proofs):
    if tool in ('preserve_metadata', 'verify_metadata_record'):
        return _record(tool, data, proofs)
    if tool in _SET_FIELDS or tool in ('write_metadata', 'copy_metadata', 'set_gps', 'strip_metadata',
                                       'normalize_metadata_dates', 'export_metadata_csv'):
        return _metadata_write(tool, data)
    if tool == 'apply_metadata_manifest':
        return _manifest(data)
    if tool in ('inventory_suffixes', 'largest_files', 'audit_metadata', 'find_missing_metadata',
                'audit_sensitive_metadata', 'find_inconsistent_metadata', 'inventory_document_metadata'):
        return _metadata_scan(tool, data)
    if tool in ('read_document_attributes', 'read_metadata'):
        return [_limited(0, _read_fields(data, tool == 'read_document_attributes'))]
    if tool == 'compare_photo_metadata':
        return _pairs(tool, data)
    if tool == 'search_landmarks':
        return _landmarks(data)
    if tool in ('read_burst_manifest', 'read_date_manifest'):
        burst = tool == 'read_burst_manifest'
        rows = _page(data, 'results', 'next_offset') if burst else _rows(data, 'results')
        _check(rows)
        items = []
        for row in rows:
            key = row['source_id']
            if row['status'] == 'error' or 'error' in row:
                items.append(_item(key, 'error', error=_category(row)))
                continue
            _check(row['status'] in ('ok', 'incomplete') and row.get('ok', True) is True)
            if burst:
                _digest(row['sha256'])
                _counts(row, 'bytes')
                _check(isinstance(row['group_fields'], dict) and _strings(row['reasons']))
                limited = row['reasons']
            else:
                _check(type(row['filesystem_modified_ns']) is int and isinstance(row['unavailable_fields'], dict))
                _check(_strings(row['reason_codes']))
                observations = _rows(row, 'observations')
                _check(all(o['status'] in ('unavailable', 'accepted') and _text(o['source']) for o in observations))
                limited = row['reason_codes'] or any(o['status'] == 'unavailable' for o in observations)
            items.append(_limited(key, limited or row['status'] == 'incomplete'))
        return items
    if tool == 'version':
        _check(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', _string_result(data)))
    elif tool == 'capabilities':
        _check(_text(data['version']) and isinstance(data['extensions'], dict) and data['extensions']
               and _strings(data['derivative_writes']) and _strings(data['transfer_fields']))
        _counts(data, 'manifest_records', 'audit_page_size')
    elif tool == 'inspect_file':
        _clean(data['filesystem'])
        _check(data['filesystem']['status'] == 'ok')
        for key in ('content_type', 'git'):
            if key in data:
                part = data[key]
                _check(part['status'] in ('ok', 'not_repository', 'skipped', 'not_applicable',
                                          'fallback', 'error', 'unavailable'))
                if (part['status'] in ('error', 'unavailable') or 'error' in part or part.get('head_error')
                        or any('error' in (part.get(k) or {}) for k in ('last_commit', 'blame'))):
                    return [_limited(0, True)]
    elif tool == 'inspect_container':
        kind = data['detected_type']
        _check(data['status'] == 'ok' and kind in ('empty', 'all_zero', 'pdf', 'postscript', 'sqlite', 'html', 'unknown'))
        _check(data['ocr_eligible'] is (kind == 'pdf' and data['decode'] == 'ok'))
        _check(_text(data['decode']) and (kind == 'pdf' or data['decode'] == 'unsupported'))
        return [_limited(0, kind == 'pdf' and data['decode'] != 'ok')]
    elif tool == 'query_sqlite':
        _check(data['status'] == 'ok' and _strings(data['columns']) and data['columns'])
        _check(isinstance(data['rows'], list) and type(data['truncated']) is bool)
        for row in data['rows']:
            _check(isinstance(row, list) and len(row) == len(data['columns']))
            _check(all(v is None or type(v) in (int, float, str) or
                       isinstance(v, dict) and set(v) == {'blob_bytes'} and _count(v['blob_bytes']) for v in row))
        return [_limited(0, data['truncated'])]
    elif tool == 'compare_metadata':
        _check(data['status'] == 'ok' and _text(data['left_format']) and _text(data['right_format']))
        checks = data['validation']
        _check(isinstance(checks, dict) and checks and isinstance(data['differences'], dict))
        _check(all(v in ('matches', 'presence_only', 'unverified', 'changed', 'ambiguous') for v in checks.values()))
        return [_limited(0, data['differences'] or any(v != 'matches' for v in checks.values()))]
    else:
        raise ValueError('unknown_result')
    return [_item(0)]


def _mail(tool, data):
    if tool == 'capabilities':
        _check(data['format'] == 'mbox' and _count(data['max_messages']) and data['max_messages'])
        return [_item(0)]
    if tool in ('inspect_eml', 'export_attachment'):
        if tool == 'inspect_eml':
            _digest(data['source_id'])
            rows = _rows(data, 'attachments')
        else:
            _check(_text(data['output_path']))
            rows = [data]
        for row in rows:
            _clean(row)
            _counts(row, 'index', 'bytes')
            _digest(row['sha256'])
            _check(re.fullmatch(r'\.[a-z0-9]+', row['suffix']))
        return [_item(r['index']) for r in rows]
    _digest(data['source_id'])
    if tool != 'inspect_mbox':
        _check(_text(data['output_path']))
    if tool == 'export_eml':
        _digest(data['sha256'])
        _counts(data, 'offset', 'bytes')
        return [_item(data['offset'])]
    _counts(data, 'messages')
    if tool == 'export_review_index':
        _digest(data['mbox_sha256'])
        _counts(data, 'size_bytes', 'fingerprints', 'addresses', 'one_off_messages')
        _check(type(data['include_mime']) is bool and data['one_off_messages'] <= data['messages'])
    else:
        _check(tool in ('inspect_mbox', 'export_metadata_csv'))
        if tool == 'export_metadata_csv':
            _counts(data, 'rows')
            _check(data['rows'] == data['messages'])
        if data['next_cursor'] is not None:
            _check(re.fullmatch(data['source_id'] + r':[1-9][0-9]{0,19}', data['next_cursor']))
        if 'size_bytes' in data or 'scanned_bytes' in data:
            _counts(data, 'size_bytes', 'scanned_bytes')
            _check(data['scanned_bytes'] <= data['size_bytes'])
    issues = data.get('issues', {})
    _check(isinstance(issues, dict) and all(map(_count, issues.values())))
    return [_item(data['source_id'], warnings=['domain_warning'] if issues else [])]


def _workflow_steps(data, saved=False):
    rows = _rows(data, 'steps')
    _check(rows)
    for row in rows:
        _clean(row)
        for key in ('id', 'tool', 'server'):
            contract.validate('name', row[key])
        _check(_strings(row['depends']))
        _counts(row, 'retries')
        if saved:
            _check(isinstance(row['arguments'], dict))
        else:
            _check(_text(row['effect']) and type(row['private']) is bool and _number(row['timeout_seconds']))
    return [_item(r['id']) for r in rows]


def _workflow_status(data):
    status = data['status']
    steps = data['steps']
    _check(isinstance(steps, dict) and steps)
    items = []
    for key, row in steps.items():
        contract.validate('name', key)
        if isinstance(row, dict):
            _check('job_id' in data)
            state = row['status']
            _check('error' not in row or state == 'failed')
        else:
            _check('job_id' not in data)
            state = row
        _check(state in ('verified', 'failed', 'skipped', 'blocked'))
        items.append(_item(key) if state == 'verified' else _item(key, 'error', error='native_error'))
    if 'job_id' in data:
        _check(type(data['cancel_requested']) is bool)
        if any(k in data for k in ('result', 'private_result_path', 'outputs', 'file_count')):
            _check(('result' in data) != ('private_result_path' in data))
            _counts(data, 'file_count')
            _check(_strings(data['outputs']) and len(data['outputs']) == min(data['file_count'], 100))
            if 'result' in data:
                # The wrapper has no producer ID. Never interpret the payload as a receipt.
                native = data['result']
                _check(isinstance(native, dict) and native)
                rows = [native]
                for field in ('files', 'results'):
                    if field in native:
                        rows.extend(_rows(native, field))
                if any('error' in r or r.get('ok') is False or r.get('errors')
                       or r.get('verified') is False or r.get('complete') is False
                       or r.get('published') is False or r.get('partial') is True
                       or r.get('status') in ('error', 'failed', 'partial', 'incomplete', 'invalid',
                                              'deferred', 'paused', 'cancelled') for r in rows):
                    for item in items:
                        if item['status'] == 'ok':
                            item.update(status='partial', warnings=['incomplete'])
            else:
                _check(_text(data['private_result_path']))
    _check(status == 'verified')
    return items


def _coordinator(tool, data):
    if tool == 'discover_servers':
        _counts(data, 'available', 'registered', 'enabled')
        _check(type(data['in_sync']) is bool and isinstance(data['servers'], dict) and data['servers'])
        items = []
        available = enabled = 0
        for name, row in data['servers'].items():
            _check(_strings(row['host_enabled']))
            enabled += len(row['host_enabled'])
            if 'error' in row:
                items.append(_item(name, 'error', error=_category(row)))
            else:
                _check(all(_strings(row[k]) for k in ('available', 'server_missing', 'unclassified')))
                available += len(row['available'])
                items.append(_limited(name, not data['in_sync'] or row['server_missing'] or row['unclassified']
                                      or set(row['available']) != set(row['host_enabled'])))
        _check(available == data['available'] and enabled == data['enabled'])
        _check(not data['in_sync'] or available == enabled == data['registered'])
        return items
    if tool == 'describe_tool':
        _digest(data['schema_digest'])
        _check(_text(data['server']) and _text(data['tool']) and isinstance(data['input_schema'], dict)
               and _text(data['policy']['effect']) and type(data['policy']['private']) is bool)
        if 'discovery' in data:
            page = data['discovery']
            contract.validate('discovery', page)
            _check(page['status'] == 'ok' and page['server'] == data['server']
                   and [(o['tool'], o['schema_digest']) for o in page['operations']]
                   == [(data['tool'], data['schema_digest'])])
        return [_item(0)]
    if tool == 'save_workflow':
        _digest(data['workflow_id'])
        contract.validate('name', data['name'])
        return [_item(data['workflow_id'])]
    if tool == 'list_workflows':
        if 'workflow' in data:
            contract.validate('name', data['name'])
            _check('workflows' not in data and 'next_offset' not in data)
            return _workflow_steps(data['workflow'], saved=True)
        rows = _rows(data, 'workflows')
        for row in rows:
            _clean(row)
            _digest(row['workflow_id'])
            contract.validate('name', row['name'])
            _counts(row, 'steps')
            _check(row['steps'])
        return [_item(r['workflow_id']) for r in rows]
    if tool == 'validate_workflow':
        _check(data['status'] == 'valid')
        return _workflow_steps(data)
    if tool == 'verify_workflow':
        _check('job_id' not in data)
        return _workflow_status(data)
    _digest(data['job_id'])
    if tool == 'plan_workflow':
        _digest(data['token'])
        _counts(data, 'inputs')
        _check(data['status'] == 'planned' and _text(data['output_directory']))
        return _workflow_steps(data)
    if tool == 'workflow_status':
        _check(type(data['cancel_requested']) is bool and isinstance(data['steps'], dict))
        if data['status'] != 'verified':
            _check(data['status'] in ('starting', 'running', 'planned', 'interrupted'))
            return [_limited(data['job_id'], True)]
        return _workflow_status(data)
    if tool == 'cancel_workflow':
        _check(data['status'] == 'cancel_requested')
    else:
        _check(tool in ('run_workflow', 'resume_workflow') and data['status'] == 'starting')
    return [_item(data['job_id'])]


def _webp(tool, data):
    # Check the private shape. Only the independent proof can decide preservation.
    from webp_proof import VALIDATOR, SCHEMA

    def member(key, kind=None):
        schema = SCHEMA['$defs'][kind] if kind else SCHEMA['properties'][key]
        _check(VALIDATOR.evolve(schema=schema).is_valid(data[key]))

    if tool == 'transfer_webp_metadata' and data['status'] == 'preview':
        member('preview')
        _check(data['preview']['private'] is True and _text(data['preview_token']))
        return [_item(0)]
    _check(data['status'] == 'ok')
    if tool == 'inventory_webp_source':
        member('source', 'file')
        member('inventory', 'inventory')
    elif tool == 'verify_webp_pixels' and 'staged' in data:
        _check('pixels' not in data)
        member('staged', 'file')
        member('encoder', 'tool')
        member('pixel_reader', 'tool')
    else:
        key = {'verify_webp_pixels': 'pixels', 'verify_webp_metadata': 'embedded',
               'transfer_webp_metadata': 'transfer'}[tool]
        member(key)
        receipt = data[key]
        _check(receipt['status'] == 'verified')
        if key == 'transfer':
            _check(receipt['redacted'] is False and _text(data['destination']))
        elif key == 'pixels':
            _check(receipt['lossless'] and receipt['coverage'] == 'full_rgba8_including_transparent_rgb')
        else:
            _check(receipt['origin'] == 'final_webp')
    return [_item(0)]


def _items(server, tool, data, proofs):
    if tool == 'capabilities' and 'contract_version' in data:
        contract.validate('discovery', data)
        _check(data['server'] == server and data['status'] == 'ok')
        for op in data['operations']:
            _check(op == contract.operation(server, op['tool']))
        return [_item(op['tool']) for op in data['operations']]
    if tool in ('inventory_webp_source', 'transfer_webp_metadata', 'verify_webp_metadata', 'verify_webp_pixels'):
        return _webp(tool, data)
    if tool == 'list_roots':
        _check(_strings(data['input_roots']) and _strings(data['output_roots']))
        return [_item(0)]
    if server == 'pandoc':
        return _pandoc(data) if tool == 'pandoc_convert' else _pandoc_formats(data)
    if server == 'file_metadata':
        return _metadata(tool, data, proofs)
    handlers = dict(archive=_archive, mbox=_mail, gpx=_gpx, vips=_images,
                    ffmpeg=_media, orchestrator=_coordinator)
    return handlers[server](tool, data)


def _project(result, data, op, seen_cursors, is_error):
    server, tool = result['server'], result['tool']
    if is_error and not isinstance(data, dict):
        result['errors'].append('native_error')
        return
    if isinstance(data, str):
        if (server, tool) in (('file_metadata', 'version'), ('pandoc', 'list_pandoc_formats')):
            if data.lstrip().startswith(('{', '"')):
                data = contract.loads(data)
        elif (server, tool) != ('pandoc', 'pandoc_convert'):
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
    if server == 'orchestrator':
        if tool in ('list_workflows', 'save_workflow', 'discover_servers', 'describe_tool'):
            _check(status == 'ok')
    elif server == 'archive' and tool in ('extract', 'verify_extraction', 'run_extraction_job',
                                         'create_zip', 'convert_archive'):
        _check(status in ('verified', 'preview', 'paused', 'progress'))
    else:
        _check(status in ('ok', 'partial', 'incomplete') or
               status == 'preview' and server == 'file_metadata' and op['effect'] == 'preview')
    _check(data.get('ok', True) is True)
    _check(all(type(data[k]) is bool for k in ('dry_run', 'complete', 'partial') if k in data))
    page = op['continuation']
    if tool == 'capabilities' and 'contract_version' not in data:
        _check(server in ('archive', 'mbox', 'file_metadata', 'vips'))
        page = None
    if page and not (server == 'orchestrator' and tool == 'list_workflows' and 'workflow' in data):
        cursor = data[page['next']]
        if cursor is not None:
            _check(_count(cursor) if page['type'] == 'integer' else isinstance(cursor, str) and cursor)
            require(cursor not in seen_cursors, 'cursor_loop')
        result['next_cursor'] = cursor
    items = _items(server, tool, data, result['proofs'])
    result['items'] = items
    preview = (status in ('preview', 'planned') or data.get('dry_run', False)
               or tool in ('plan_extraction', 'cache_extraction_plan')
               or tool == 'largest_files' and 'preview_token' in data)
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
    if server == 'file_metadata':
        incomplete |= bool(data.get('skipped') or data.get('unprocessed') or
                           'files' in data and data.get('limits'))
    if server == 'archive':
        incomplete |= bool(data.get('rejected'))
        if 'archives' in data:
            for report in _rows(data, 'archives'):
                _check(type(report['complete']) is bool)
                incomplete |= not report['complete'] or bool(report.get('rejected') or report.get('error'))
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
        require(server != 'orchestrator', 'coordinator_artifact')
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
