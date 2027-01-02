"""Synthetic native evidence for every original qualified operation."""
from copy import deepcopy
import json
import unittest

import suite_contract as contract
from suite_results import project_result, public_summary


D = 'a' * 64
E = 'b' * 64
ROOTS = dict(input_roots=['private'], output_roots=['private'], removable=[])
FOLDER = 'job-' + D[:24]
PREVIEW = dict(status='preview', preview_token=D, source_sha256=E)
FILE = dict(file='private.gpx', ok=True)
IMAGE = dict(width=16, height=16, bands=3, mime_type='image/png', has_alpha=False, icc_present=False)
PHOTO = dict(source_id='private', bytes=20, format='JPEG', sha256=D, reasons=[], status='ok')
PAIR = dict(pair_id=E, original='unknown', removal_authorized=False, reasons=[])
PLAN = dict(token=D, rows=[dict(id=E, name='private', size=20, directory=False, status='ok',
                               destination='private', sha256=E)], rejected=0, bytes=20, folder=FOLDER, total=1)
EXTRACTED = dict(token=D, verified=1, remaining=0, folder=FOLDER, status='verified')
STEP = dict(id='inspect', server='gpx', tool='inspect_gpx', depends=[], retries=0,
            effect='read', private=True, timeout_seconds=1800)
JOB = dict(job_id=D, status='verified', steps={'inspect': dict(status='verified')}, cancel_requested=False)


# Each example names a field to remove for its negative case.
def archive():
    formats = dict(read=['zip'], write=['zip', 'folder'], compression=['gz'],
                   limits=dict(entries=100, expanded=10000, layers=2))
    yield 'list_archive_formats', formats, 'write'
    yield 'capabilities', dict(inventory_formats=['zip'], conversion=formats, version='2.4.1'), 'conversion'
    yield 'create_zip', dict(token=D, status='preview', destination='private.zip',
                             entries=1, expanded_bytes=20), 'token'
    yield 'convert_archive', dict(status='preview', destination='private', to='folder',
                                  token=D, source_sha256=E, manifest_sha256=D, expanded_bytes=20,
                                  rows=[dict(name='private', directory=False, bytes=20, sha256=D)],
                                  total=1, next=None), 'manifest_sha256'
    yield 'plan_extraction', dict(PLAN, next=None), 'folder'
    yield 'cache_extraction_plan', dict(PLAN, plan_id=E, expires=100, next_cursor=None), 'plan_id'
    yield 'run_extraction_job', dict(EXTRACTED, total=1, plan_id=E), 'total'
    for tool in ('extract', 'verify_extraction'):
        yield tool, EXTRACTED, 'verified'
    summary = dict(id='private', complete=True, sha256=E, entries=1, rejected=0, reasons=[],
                   format='zip', content_verified=False)
    yield 'inspect_archive', dict(summary, inventory_digest=D), 'complete'
    yield 'list_members', dict(rows=PLAN['rows'], archives=[summary], total=1, errors=[],
                               complete=True, content_verified=False, inventory_digest=D, next=None), 'rows'
    yield 'index_blogger_page', dict(page=dict(id='private', sha256=D), total=1, next=None, comparisons=[],
                                     rows=[dict(occurrence_id=D, body_fingerprint='text-v1:' + E,
                                                warnings=[], ordinal=1)]), 'page'
    source = dict(id='private', status='ok', size=20, modified_ns=123, root='default', path='private')
    yield 'inventory', dict(rows=[dict(source, id=D)], next=None), 'rows'
    yield 'inspect_manifest', dict(rows=[dict(source, revision=D)], manifest=E, next=None), 'rows'
    yield 'verify_files', dict(rows=[dict(id='private', status='match', size=20, sha256=D)],
                               manifest=E, next=None), 'rows'
    group = dict(size=20, sha256=D, logical_repeat_bytes=20, reclaimable_bytes=None,
                 locations=[dict(source, id=k, sha256=D) for k in ('one', 'two')])
    yield 'compare_archives', dict(rows=[group], errors=[], total=1, next=None), 'errors'


def ffmpeg():
    yield 'list_media_formats', dict(ok=True, inputs=['wav'], outputs=['wav'], profiles={
        'wav': dict(tool='convert_audio', available=True, extension='.wav')}), 'profiles'
    video = dict(index=0, type='video', codec='h264', default=True)
    media = dict(duration_seconds=2.5, detection_partial=False, streams=[video], size_bytes=123, container='mp4')
    yield 'probe', dict(ok=True, input='private.mp4', media=media), 'media'
    audio = dict(media, streams=[dict(index=0, type='audio', codec='pcm_s16le')], container='wav')
    movie = dict(ok=True, input='private.mp4', output='copy.mp4', selected_streams=dict(video=0), artifact=media)
    sound = dict(movie, output='copy.wav', selected_streams=dict(audio=1), artifact=audio)
    for tool in ('compress_video', 'convert_video', 'remux_video'):
        yield tool, movie, 'artifact'
    yield 'convert_audio', sound, 'artifact'
    yield 'extract_audio', dict(sound, requested=dict(start_seconds=0, duration_seconds=None)), 'requested'
    yield 'trim_media', dict(movie, requested=dict(start_seconds=0, end_seconds=2)), 'requested'
    yield 'resize_video', dict(movie, requested=dict(width=320, height=240, mode='pad')), 'requested'
    yield 'rotate_video', dict(movie, requested=dict(turn='half_turn')), 'requested'
    yield 'burn_subtitles', dict(movie, subtitle_treatment='burned'), 'subtitle_treatment'
    yield 'extract_subtitles', dict(movie, subtitle_treatment='plain_text', output='private.srt',
                                    selected_streams=dict(subtitle=2), artifact=dict(size_bytes=50,
                                    streams=[dict(index=0, type='subtitle', codec='subrip')])), 'subtitle_treatment'
    yield 'join_clips', dict(ok=True, output='copy.mp4', artifact=media, requested=dict(mode='copy'),
                             sources=[dict(input=k, selected_streams=dict(video=0)) for k in ('a', 'b')]), 'sources'
    yield 'normalize_audio', dict(sound, requested=dict(preset='speech'), before=dict(integrated_lufs=-18),
                                  after=dict(integrated_lufs=-16)), 'after'
    yield 'trim_silence', dict(sound, requested=dict(edges='both'), original_duration_seconds=3,
                               final_duration_seconds=2.5, removed_seconds=0.5), 'removed_seconds'
    yield 'split_audio_channels', dict(ok=True, input='private', selected_streams=dict(audio=1),
                                       requested=dict(mode='split'), artifacts=[
                                           dict(output=k, artifact=audio) for k in ('left.wav', 'right.wav')]), 'artifacts'
    still = dict(size_bytes=64, streams=[dict(index=0, type='video', codec='png')])
    yield 'generate_thumbnail', dict(movie, output='private.jpg', requested=dict(timestamp_seconds=0),
                                     artifact=dict(still, streams=[dict(index=0, type='video', codec='mjpeg')])), 'artifact'
    yield 'create_contact_sheet', dict(movie, output='private.png', requested=dict(columns=2, rows=2),
                                       artifact=still), 'requested'
    yield 'create_waveform', dict(sound, output='private.png', artifact=still, requested=dict(width=320, height=240),
                                  processed_range_seconds=dict(start=0, duration=2)), 'processed_range_seconds'


def gpx():
    base = dict(schema='gpx_mcp.v1')
    one = dict(kind='track', index=0, points=2, segments=1)
    yield 'inspect_gpx', dict(base, files=[dict(FILE, gpx_version='1.1', points=2, segments=1, tracks=1,
                                                routes=0, waypoints=0, objects=[one])]), 'files'
    yield 'validate_gpx', dict(base, files=[dict(file='private', status='ok', issues=[])]), 'files'
    yield 'summarize_gpx', dict(base, files=[dict(FILE, objects=[dict(one, distance_km=1.0)], waypoints=0)]), 'files'
    yield 'summarize_timing', dict(base, policy=dict(moving_threshold_mps=0.5),
                                   files=[dict(FILE, objects=[dict(kind='track', index=0, timed=True, moving_s=2)])]), 'policy'
    yield 'aggregate_gpx', dict(base, object_kind='track', files=[dict(FILE, objects=1)],
                                aggregate=dict(object_count=1, distance_total_km=1.0)), 'aggregate'
    side = dict(objects=1, points=2, segments=1, distance_m=2)
    yield 'compare_gpx', dict(base, object_kind='track', a=dict(side, file='private'), b=dict(side, file='b'),
                              delta_b_minus_a=dict(objects=0, points=0, segments=0, distance_m=0),
                              comparability_notes=[]), 'delta_b_minus_a'
    for name, schema in [('summary_csv', 'summary'), ('points_csv', 'points'), ('waypoints_csv', 'waypoints'),
                         ('segment_csv', 'segments'), ('laps_csv', 'laps'), ('elevation_profile', 'profile')]:
        yield 'export_' + name, dict(base, csv_schema=schema + '.v1', files=[dict(FILE, rows=1)],
                                     columns=['file'], rows=1, published=True, output_path='private.csv'), 'csv_schema'
    yield 'write_gpx', dict(output_path='private.gpx', points=2, segments=1,
                            waypoints=0, bytes=123, verified=True), 'verified'


def mail():
    yield 'capabilities', dict(format='mbox', inputs=1, max_messages=100), 'max_messages'
    page = dict(messages=1, size_bytes=200, scanned_bytes=200, source_id=D, next_cursor=None, issues={})
    yield 'inspect_mbox', page, 'messages'
    yield 'export_metadata_csv', dict(page, rows=1, output_path='private.csv'), 'output_path'
    yield 'export_review_index', dict(source_id=D, messages=1, size_bytes=200, mbox_sha256=E,
                                      output_path='private.db', include_mime=True, fingerprints=1,
                                      addresses=1, one_off_messages=1), 'mbox_sha256'
    yield 'export_eml', dict(source_id=D, offset=0, output_path='private.eml', bytes=80, sha256=E), 'offset'
    part = dict(index=1, suffix='.bin', bytes=5, sha256=E)
    yield 'inspect_eml', dict(source_id=D, attachments=[part]), 'attachments'
    yield 'export_attachment', dict(part, output_path='private.bin'), 'sha256'


def pandoc():
    yield 'pandoc_convert', dict(result='Written to private.txt'), 'result'
    yield 'list_pandoc_formats', dict(result='pandoc 3.1\n\nInput formats:\nhtml, markdown\n\nOutput formats:\nhtml'), 'result'


def images():
    caps = dict(status='ok', tool='convert_image', inputs=['png'], outputs=['png'],
                formats=dict(png=dict(available=True)), profiles=dict(preserve=dict(available=True)))
    yield 'list_image_formats', caps, 'formats'
    yield 'capabilities', dict(ROOTS, status='ok', backend='libvips', version='8.17', formats=dict(png='decoded'),
                               conversions=caps), 'conversions'
    yield 'preflight_publish', dict(status='ok', operation='crop_image', extension='.png', publishable=True), 'publishable'
    yield 'get_info', dict(IMAGE, status='ok', input_path='private', capability_notices=[]), 'width'
    yield 'verify_decode', dict(IMAGE, status='ok', preservation_ok=True, full_decode=True), 'preservation_ok'
    yield 'image_histogram', dict(status='ok', channel='red', bins=16, counts=[1]*16, sample_count=16), 'counts'
    yield 'split_channels', dict(status='ok', output_directory='private', channels=[
        dict(IMAGE, channel='red', output_file='red.png')]), 'channels'
    yield 'make_image_pyramid', dict(status='ok', output_directory='private', descriptor='private/image.dzi',
                                     levels=[dict(level=0, tile_count=1)], width=1, height=1, tile_count=1), 'descriptor'
    output = dict(IMAGE, status='ok', output_file='private.png')
    for tool in ('adjust_tone', 'compose_overlay', 'convert_color_profile', 'convert_image', 'create_contact_sheet',
                 'crop_image', 'denoise_image', 'flatten_alpha', 'flip_image', 'make_mask', 'pad_image', 'resize_image',
                 'rotate_image', 'sharpen_image', 'strip_icc', 'thumbnail'):
        yield tool, output, 'output_file'
    yield 'extract_page', dict(output, page_index=0, page_count=1), 'page_count'
    yield 'trim_border', dict(output, rectangle=dict(left=0, top=0, width=16, height=16)), 'rectangle'
    yield 'make_tiled_tiff', dict(output, output_file='private.tif', mime_type='image/tiff', tile_width=256,
                                  tile_height=256, compression='deflate', levels=1), 'levels'
    yield 'recover_preview', dict(output, warnings=['PARTIAL_PREVIEW_ONLY'], preservation_ok=False,
                                  recovery='tolerant'), 'recovery'
    yield 'prepare_image_batch', dict(status='ok', dry_run=True, results=[dict(output, input_path='a')]), 'dry_run'
    yield 'review_images', dict(status='ok', dry_run=False, next_index=None,
                                results=[dict(output, index=0, source=IMAGE)]), 'next_index'
    side = dict(IMAGE, source_id='left', bytes=20, sha256=D)
    comparison = dict(PAIR, left=side, right=dict(side, source_id='right'), status='ok',
                      assessment=dict(coverage='full_extent', peak_error=0))
    yield 'compare_renderings', dict(status='ok', total=1, next_offset=None, results=[comparison]), 'total'


def metadata():
    yield 'version', dict(result='2.6.0'), 'result'
    yield 'capabilities', dict(version='2.6.0', extensions={'.jpg': 'JPEG'}, derivative_writes=['JPEG'],
                               transfer_fields=['creator'], manifest_records=25, audit_page_size=100), 'extensions'
    yield 'inspect_file', dict(filesystem=dict(status='ok', size_bytes=10), content_type=dict(status='ok'),
                               git=dict(status='not_repository')), 'filesystem'
    yield 'inspect_container', dict(status='ok', detected_type='pdf', extension='.pdf', decode='ok',
                                    ocr_eligible=True), 'decode'
    yield 'query_sqlite', dict(status='ok', columns=['name'], rows=[['private']], truncated=False), 'columns'
    missing = dict(status='missing', observations=[])
    fields = dict(creator=missing)
    read = dict(status='ok', backend='exiftool', format='JPEG', fields=fields)
    document = dict(read, backend='pandoc', format='MARKDOWN', source_format='markdown',
                    attributes={}, omitted_attributes=[])
    yield 'read_metadata', read, 'fields'
    yield 'read_document_attributes', document, 'attributes'
    yield 'compare_metadata', dict(status='ok', left_format='JPEG', right_format='PNG',
                                   differences={}, validation=dict(creator='matches')), 'validation'
    coverage = dict(status='ok', visited=1, entries=1, skipped={})
    yield 'inventory_suffixes', dict(coverage, suffixes={'.jpg': dict(files=1, logical_bytes=20, online_only=0)}), 'suffixes'
    yield 'largest_files', dict(coverage, files=[dict(id=D, logical_bytes=20, allocated_bytes=None,
                                                     placeholder=False)], preview_token=E), 'files'
    counts = dict(creator=dict(missing=1))
    scan = dict(status='ok', visited=1, limits=[], unprocessed=[], files=[dict(read, path='private')],
                counts=counts, by_format=dict(JPEG=counts))
    yield 'find_missing_metadata', dict(status='ok', visited=1, limits=[], unprocessed=[],
                                        files=[dict(missing, path='private', present=False)],
                                        paths_by_status=dict(missing=['private'])), 'paths_by_status'
    yield 'find_inconsistent_metadata', scan, 'counts'
    yield 'inventory_document_metadata', dict(scan, files=[dict(document, path='private')],
                                               by_format=dict(MARKDOWN=counts)), 'files'
    sensitive = dict(location=dict(missing=1))
    yield 'audit_sensitive_metadata', dict(scan, include_values=False, coverage={'JPEG': {'location': ['GPS']}},
                                           files=[dict(read, fields=dict(location=missing), path='private')],
                                           counts=sensitive, by_format=dict(JPEG=sensitive)), 'include_values'
    yield 'audit_metadata', dict(scan, entries=1, skipped={}, next_cursor=None, stop_reason='complete',
                                 files=[dict(read, path='private', id=D)], status_counts=dict(ok=1)), 'status_counts'
    yield 'read_date_manifest', dict(results=[dict(source_id='private', status='ok', observations=[],
                                                   unavailable_fields={}, reason_codes=[],
                                                   filesystem_modified_ns=10)]), 'results'
    yield 'read_burst_manifest', dict(total=1, next_offset=None, results=[dict(PHOTO, group_fields={},
                                                                              group_id=None)]), 'total'
    left = dict(PHOTO, capture={'ExifIFD:DateTimeOriginal': '2000:01:01 00:00:00'})
    yield 'compare_photo_metadata', dict(total=1, next_offset=None, results=[
        dict(PAIR, left=left, right=dict(left, source_id='right'), differences=[])]), 'results'
    ref = dict(source_id='a', position_status='ok', time_status='ok')
    yield 'search_landmarks', dict(references=[ref], unknown_position=[],
                                   results=[dict(ref, source_id='private', within_radius=True, within_window=True)],
                                   coverage=dict(candidates=1, references=1, located_candidates=1,
                                                 timed_candidates=1, located_references=1, timed_references=1)), 'coverage'
    yield 'export_metadata_csv', dict(status='preview', preview_token=D, destination='private.csv',
                                      bytes=100, file_count=1), 'file_count'
    record = dict(source_sha256=D, record_sha256=E, coverage='private', format='PNG')
    yield 'preserve_metadata', dict(record, status='preview', preview_token=E), 'record_sha256'
    yield 'verify_metadata_record', dict(record, status='ok', verified=True), 'verified'
    for tool, field in [('write_metadata', 'creator'), ('set_author', 'creator'),
                        ('set_copyright', 'copyright'), ('set_description', 'description')]:
        yield tool, dict(PREVIEW, targets=['private'], fields=[field], before={field: missing}), 'fields'
    yield 'copy_metadata', dict(PREVIEW, targets=['private'], before=fields, donor_sha256=D), 'donor_sha256'
    yield 'set_gps', PREVIEW, 'source_sha256'
    yield 'strip_metadata', dict(PREVIEW, checked_tags=['GPS:all'], coverage='private'), 'checked_tags'
    yield 'normalize_metadata_dates', dict(PREVIEW, original=dict(date='2000:01:01 12:00:00'),
                                           normalized=dict(date='2000:01:01 12:00:00', offset='+00:00')), 'normalized'
    yield 'apply_metadata_manifest', dict(status='preview', counts=dict(preview=1),
                                          files=[dict(PREVIEW, source='a', destination='b', targets=['private'])]), 'counts'


def coordinator():
    peer = dict(available=['inspect_gpx'], host_enabled=['inspect_gpx'], server_missing=[], unclassified=[])
    yield 'discover_servers', dict(servers=dict(gpx=peer), registered=1, enabled=1, available=1, in_sync=True), 'in_sync'
    operation = contract.operation('gpx', 'inspect_gpx')
    discovery = dict(contract_version=1, server='gpx', status='ok', operations=[operation],
                     next_cursor=None, warnings=[])
    yield 'describe_tool', dict(server='gpx', tool='inspect_gpx', description='private', input_schema={},
                                output_schema={}, schema_digest=operation['schema_digest'], version='1',
                                discovery=discovery, policy=dict(effect='read', private=True)), 'schema_digest'
    yield 'validate_workflow', dict(status='valid', steps=[STEP]), 'steps'
    yield 'save_workflow', dict(workflow_id=D, name='private'), 'workflow_id'
    yield 'list_workflows', dict(workflows=[dict(name='private', workflow_id=D, steps=1)], next_offset=None), 'workflows'
    yield 'plan_workflow', dict(job_id=D, token=E, status='planned', steps=[STEP],
                                inputs=1, output_directory='private'), 'token'
    for tool in ('run_workflow', 'resume_workflow'):
        yield tool, dict(job_id=D, status='starting'), 'job_id'
    yield 'workflow_status', dict(JOB, private_result_path='private', outputs=[], file_count=0), 'file_count'
    yield 'cancel_workflow', dict(job_id=D, status='cancel_requested'), 'status'
    yield 'verify_workflow', dict(status='verified', steps=dict(inspect='verified')), 'steps'


def examples():
    groups = dict(archive=archive, gpx=gpx, ffmpeg=ffmpeg, mbox=mail, file_metadata=metadata,
                  pandoc=pandoc, vips=images, orchestrator=coordinator)
    for server, group in groups.items():
        if server != 'orchestrator':
            yield (server, 'list_roots'), ROOTS, 'output_roots'
        for name, data, field in group():
            yield (server, name), data, field


class Coverage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.samples = list(examples())
        cls.native = {key: data for key, data, _ in cls.samples}

    def check(self, server, tool, data, expected='ok', **options):
        result = project_result(server, tool, data, **options)
        self.assertEqual(result['status'], expected, result['errors'])
        self.assertEqual(result['details']['native'], data)
        self.assertIs(result['details']['automatic_retry'], False)
        self.assertFalse(result['artifacts'])
        if tool != 'verify_metadata_record':
            self.assertFalse(result['proofs'])
        public = json.dumps(public_summary(result))
        for private in ('private', D, E):
            self.assertNotIn(private, public)
        return result

    def test_original_qualified_roster(self):
        baseline = contract.loads(contract.BASELINE.read_text(encoding='utf-8'))
        keys = [(row['server'], row['tool']) for row in baseline['operations']]
        self.assertCountEqual([key for key, _, _ in self.samples], keys)
        self.assertEqual(len(set(keys)), 137)

    def test_every_native_shape_and_missing_evidence(self):
        for (server, tool), data, field in self.samples:
            with self.subTest(server=server, tool=tool):
                status = 'ok'
                if (data.get('status') in ('preview', 'planned') or data.get('dry_run')
                        or tool in ('largest_files', 'plan_extraction', 'cache_extraction_plan')):
                    status = 'preview'
                if tool == 'recover_preview':
                    status = 'partial'
                self.check(server, tool, data, status)
                broken = deepcopy(data)
                del broken[field]
                self.check(server, tool, broken, 'error')
                for flag in (dict(ok=True), dict(status='ok')):
                    self.check(server, tool, flag, 'error')

    def test_pandoc_and_version_wrappers(self):
        formats = dict(version='3.1', readers={'md': 'markdown'}, writers={'html': 'html'},
                       unavailable_readers=['private'])
        text = json.dumps(formats)
        for value in (formats, text, dict(result=text), dict(status='ok', text=text)):
            self.check('pandoc', 'list_pandoc_formats', value)
        for value in ('private', 'Error: failed', dict(result='3.1', text=text),
                      dict(result=text + ' extra'), dict(formats, writers=[])):
            self.check('pandoc', 'list_pandoc_formats', value, 'error')
        for value in ('2.6.0', dict(result='2.6.0'), '{"result":"2.6.0"}'):
            self.check('file_metadata', 'version', value)
        self.check('file_metadata', 'version', '2.6.0\nprivate', 'error')

    def test_archive_actions_and_counts(self):
        progress = dict(status='progress', completed=1, remaining=2, total=3)
        self.check('archive', 'run_extraction_job', progress, 'partial')
        self.check('archive', 'run_extraction_job', dict(progress, remaining=0, completed=3))
        self.check('archive', 'run_extraction_job', dict(progress, total=2), 'error')
        paused = dict(EXTRACTED, status='paused', remaining=2)
        self.check('archive', 'extract', paused, 'partial')
        self.check('archive', 'verify_extraction', paused, 'error')
        self.check('archive', 'extract', dict(paused, status='verified'), 'error')
        self.check('archive', 'extract', dict(EXTRACTED, verified=True), 'error')
        self.check('archive', 'extract', progress, 'error')
        self.check('archive', 'run_extraction_job', dict(paused, total=3, plan_id=E), 'partial')
        convert = self.native['archive', 'convert_archive']
        applied = dict(convert, status='verified', sha256=None, output='private')
        self.check('archive', 'convert_archive', applied)
        self.check('archive', 'convert_archive', dict(applied, to='zip'), 'error')
        self.check('archive', 'convert_archive', dict(applied, to='zip', sha256=D))
        self.check('archive', 'convert_archive', dict(convert, expanded_bytes=21), 'error')
        self.check('archive', 'list_members', dict(rows=[], total=0, next=None,
                                                  archives=[dict(complete=False, error='private')]), 'partial')

    def test_continuation_is_separate_from_failure(self):
        page = dict(self.native['archive', 'cache_extraction_plan'], total=2, next_cursor=E + '.1')
        result = self.check('archive', 'cache_extraction_plan', page, 'preview')
        self.assertEqual(result['next_cursor'], E + '.1')
        self.check('archive', 'cache_extraction_plan', dict(page, next_cursor=D + '.1'), 'error')
        for server, tool in (('file_metadata', 'compare_photo_metadata'), ('vips', 'compare_renderings')):
            page = dict(self.native[server, tool], total=2, next_offset=1)
            self.check(server, tool, page)
            self.check(server, tool, dict(page, next_offset=2), 'error')
            result = self.check(server, tool, page, 'error', seen_cursors=[1])
            self.assertEqual(result['errors'], ['cursor_loop'])
        self.check('orchestrator', 'list_workflows', dict(workflows=[], next_offset=None))
        self.check('archive', 'compare_archives', dict(rows=[], errors=[], next=None, total=0))

    def test_file_counts_and_mixed_exports(self):
        self.check('gpx', 'inspect_gpx', dict(files=[FILE]), 'error')
        data = self.native['gpx', 'export_points_csv']
        for bad in (dict(rows=True), dict(rows=0), dict(csv_schema='summary.v1'),
                    dict(files=[dict(FILE, rows=True)]), dict(published=False)):
            self.check('gpx', 'export_points_csv', dict(data, **bad), 'error')
        failed = dict(file='bad', ok=False, error=dict(code='invalid_input'))
        mixed = dict(data, files=data['files'] + [failed])
        result = self.check('gpx', 'export_points_csv', mixed, 'partial')
        self.assertEqual([r['status'] for r in result['items']], ['ok', 'error'])
        unpublished = dict(mixed, published=False, rows=0)
        result = self.check('gpx', 'export_points_csv', unpublished, 'partial')
        self.assertEqual([r['status'] for r in result['items']], ['partial', 'error'])
        self.check('gpx', 'write_gpx', dict(self.native['gpx', 'write_gpx'], verified=False), 'error')
        self.check('mbox', 'inspect_eml', dict(source_id=D, attachments=[dict(error='private')]), 'error')

    def test_multifile_output_and_nested_failure(self):
        split = deepcopy(self.native['ffmpeg', 'split_audio_channels'])
        self.check('ffmpeg', 'split_audio_channels', dict(split, artifacts=split['artifacts'][:1]), 'error')
        split['artifacts'][1]['artifact']['size_bytes'] = 0
        self.check('ffmpeg', 'split_audio_channels', split, 'error')
        sound = self.native['ffmpeg', 'convert_audio']
        self.check('ffmpeg', 'split_audio_channels', dict(sound, requested=dict(mode='mono')))
        self.check('ffmpeg', 'convert_audio', dict(sound, artifact=dict(sound['artifact'], error='private')), 'error')
        sheet = self.native['ffmpeg', 'create_contact_sheet']
        self.check('vips', 'create_contact_sheet', sheet, 'error')
        self.check('ffmpeg', 'create_contact_sheet', self.native['vips', 'create_contact_sheet'], 'error')
        bad = dict(status='error', code='invalid_input')
        batch = dict(status='partial', results=[self.native['vips', 'crop_image'], bad])
        result = self.check('vips', 'crop_image', batch, 'partial')
        self.assertEqual(result['errors'], ['rejected_input'])
        hist = self.native['vips', 'image_histogram']
        self.check('vips', 'image_histogram', dict(hist, sample_count=15), 'error')
        self.check('vips', 'split_channels', dict(status='ok', channels=[bad], output_directory='private'), 'error')
        pair = deepcopy(self.native['file_metadata', 'compare_photo_metadata'])
        pair['results'][0]['right'].update(status='error')
        self.check('file_metadata', 'compare_photo_metadata', pair, 'error')

    def test_metadata_scans_and_nested_fields(self):
        data = self.native['file_metadata', 'audit_metadata']
        for change in (dict(status='incomplete', next_cursor=D, limits=['file_count']),
                       dict(skipped={'private': 1}), dict(unprocessed=['private'])):
            self.check('file_metadata', 'audit_metadata', dict(data, **change), 'partial')
        self.check('file_metadata', 'audit_metadata', dict(data, status_counts={'ok': True}), 'error')
        self.check('file_metadata', 'audit_metadata', dict(data, counts=dict(creator=dict(missing=0))), 'error')
        failed = dict(id=E, status='unreadable', path='private', error='private')
        by_format = dict(data['by_format'], unknown=dict(creator=dict(unreadable=1)))
        mixed = dict(data, files=data['files'] + [failed], entries=2, visited=2, by_format=by_format,
                     counts=dict(creator=dict(missing=1, unreadable=1)), status_counts=dict(ok=1, unreadable=1))
        result = self.check('file_metadata', 'audit_metadata', mixed, 'partial')
        self.assertEqual([i['id'] for i in result['items']], [D, E])
        field = dict(status='incomplete', observations=[])
        read = dict(self.native['file_metadata', 'read_metadata'], fields=dict(creator=field))
        self.check('file_metadata', 'read_metadata', read, 'partial')
        self.check('file_metadata', 'inspect_file', dict(filesystem=dict(status='ok'),
                                                        git=dict(status='error', error='private')), 'partial')
        sql = self.native['file_metadata', 'query_sqlite']
        self.check('file_metadata', 'query_sqlite', dict(sql, rows=[[1, 2]]), 'error')
        self.check('file_metadata', 'query_sqlite', dict(sql, truncated=True), 'partial')

    def test_manifest_preview_and_apply(self):
        preview = self.native['file_metadata', 'apply_metadata_manifest']['files'][0]
        failed = dict(source='c', destination='d', status='error', code='conflict', error='private')
        applied = dict(source='a', destination='b', targets=['private'], status='ok')
        for row in (preview, applied):
            state = row['status']
            data = dict(status='incomplete', files=[row, failed], counts={state: 1, 'error': 1})
            result = self.check('file_metadata', 'apply_metadata_manifest', data, 'partial')
            self.assertEqual([i['status'] for i in result['items']], [state, 'error'])
            self.check('file_metadata', 'apply_metadata_manifest', dict(data, counts={state: 2}), 'error')
        self.check('file_metadata', 'apply_metadata_manifest', dict(status='ok', files=[applied], counts={'ok': 1}))
        field = dict(status='present', observations=[dict(field='creator', status='present', value='private')])
        before = self.native['file_metadata', 'set_author']['before']
        patch = dict(status='ok', fields=['creator'], destination='private', targets=['private'],
                     before=before, after=dict(creator=field))
        self.check('file_metadata', 'set_author', patch)
        self.check('file_metadata', 'set_copyright', patch, 'error')
        self.check('file_metadata', 'set_author', dict(patch, preview_token=D), 'error')
        self.check('file_metadata', 'export_metadata_csv',
                   dict(status='ok', file_count=1, bytes=20, destination='private'))
        self.check('file_metadata', 'strip_metadata', dict(status='ok', destination='private', checked_tags=['GPS:all'],
                                                          remaining_selected_tags=['private'], coverage='private'), 'error')

    def test_private_workflow_results_and_actions(self):
        saved = dict(name='private', workflow=dict(steps=[dict(id='read', tool='inspect_gpx', server='gpx',
                                                              arguments={}, retries=0, depends=[])]))
        self.check('orchestrator', 'list_workflows', saved)
        native = dict(JOB, result=self.native['gpx', 'inspect_gpx'], outputs=[], file_count=0)
        self.check('orchestrator', 'workflow_status', native)
        self.check('orchestrator', 'workflow_status', dict(native, result=dict(ok=False)), 'partial')
        nested = dict(native, result=dict(files=[dict(file='private', ok=False)]))
        result = self.check('orchestrator', 'workflow_status', nested, 'partial')
        self.assertEqual(result['items'][0]['id'], 'inspect')
        described = self.native['orchestrator', 'describe_tool']
        self.check('orchestrator', 'describe_tool', dict(described, schema_digest=D), 'error')
        self.check('orchestrator', 'workflow_status', dict(native, private_result_path='private'), 'error')
        self.check('orchestrator', 'workflow_status', dict(JOB, status='interrupted'), 'partial')
        self.check('orchestrator', 'verify_workflow', dict(status='verified', steps={'x': 'failed'}), 'error')
        for tool in ('run_workflow', 'resume_workflow', 'cancel_workflow'):
            self.check('orchestrator', tool, dict(status='verified', job_id=D), 'error')
        with self.assertRaisesRegex(ValueError, 'coordinator_artifact'):
            project_result('orchestrator', 'workflow_status', JOB,
                           artifacts=[dict(item_id='inspect', id='out', verified=True, sha256=D)])

    def test_no_receipt_for_partial_and_preview_items(self):
        for server, tool in (('vips', 'recover_preview'), ('file_metadata', 'set_gps'),
                             ('archive', 'plan_extraction'), ('vips', 'prepare_image_batch')):
            native = self.native[server, tool]
            receipt = dict(id='out', item_id=E if tool == 'plan_extraction' else '0', verified=True, sha256=D)
            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, 'failed_artifact'):
                project_result(server, tool, native, artifacts=[receipt])
