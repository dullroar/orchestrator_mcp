"""Synthetic S4 projections. Keep the real vocabulary and result validator."""
from copy import deepcopy
import json
import unittest

import suite_contract as contract
from suite_results import project_result, public_summary


DIGEST = 'a' * 64
CURSOR = DIGEST + ':10'


class Results(unittest.TestCase):
    def project(self, server, tool, native, status, **options):
        original = deepcopy(native)
        result = project_result(server, tool, native, **options)
        contract.validate('result', result)
        self.assertEqual(native, original)
        self.assertEqual(result['details']['native'], original)
        self.assertEqual(result['status'], status, result['errors'])
        self.assertIs(result['details']['automatic_retry'], False)
        public = public_summary(result)
        self.assertEqual(public['status'], status)
        self.assertEqual(public['item_count'], len(result['items']))
        self.assertNotIn('private', json.dumps(public))
        self.assertNotIn(DIGEST, json.dumps(public))
        return result

    def test_mailbox_continuation_is_separate_from_failure(self):
        data = dict(source_id=DIGEST, messages=1, next_cursor=CURSOR,
                    top={'senders': [dict(value='private', messages=1)]},
                    issues={'private': 1}, first_utc=None)
        result = self.project('mbox', 'inspect_mbox', data, 'ok')
        self.assertEqual(result['next_cursor'], CURSOR)
        self.assertEqual(result['items'][0]['id'], DIGEST)
        self.assertEqual(public_summary(result), dict(status='ok', item_count=1, artifact_count=0,
                                                     has_more=True, warnings=['domain_warning'], errors=[]))
        data['top'].clear()
        self.assertTrue(result['details']['native']['top'])
        terminal = self.project('mbox', 'export_metadata_csv',
                                dict(data, messages=0, next_cursor=None, rows=0, output_path='private.csv'),
                                'ok', seen_cursors=[CURSOR])
        self.assertFalse(public_summary(terminal)['has_more'])

    def test_cursor_loop_wrong_type_and_missing_field(self):
        page = dict(source_id=DIGEST, messages=0, next_cursor=CURSOR)
        result = self.project('mbox', 'inspect_mbox', page, 'error',
                              seen_cursors=[CURSOR, DIGEST + ':20'])
        self.assertEqual(result['errors'], ['cursor_loop'])
        self.assertIsNone(result['next_cursor'])
        for cursor in (False, 0, '', 'private', 'b' * 64 + ':10'):
            self.project('mbox', 'inspect_mbox', dict(page, next_cursor=cursor), 'error')
        for field in page:
            self.project('mbox', 'inspect_mbox', {k: v for k, v in page.items() if k != field}, 'error')

    def test_archive_empty_terminal_and_typed_offsets(self):
        page = dict(rows=[], total=0, next=None, errors=[], complete=True, content_verified=False)
        result = self.project('archive', 'list_members', page, 'ok')
        self.assertEqual(result['items'], [])
        self.assertIsNone(result['next_cursor'])
        self.assertEqual(result['proofs'], [])
        rows = [dict(id='z', status='ok'), dict(id='a', status='changed')]
        result = self.project('archive', 'inspect_manifest', dict(rows=rows, next=2), 'partial')
        self.assertEqual([i['id'] for i in result['items']], ['z', 'a'])
        self.assertEqual(result['next_cursor'], 2)
        self.assertEqual(result['errors'], ['verification_failed'])
        self.project('archive', 'inspect_manifest', dict(rows=rows, next=2), 'error', seen_cursors=[2])
        for invalid in (False, -1, '2'):
            self.project('archive', 'inspect_manifest', dict(rows=rows, next=invalid), 'error')
        self.project('archive', 'inspect_manifest', dict(rows=rows * 2, next=None), 'error')
        self.project('archive', 'inventory', dict(rows=[], next='private/name'), 'ok')
        self.project('archive', 'list_members', dict(page, complete=False), 'partial')

    def test_archive_byte_checks(self):
        rows = [dict(id='a', status='match', sha256=DIGEST),
                dict(id='b', status='size_mismatch')]
        result = self.project('archive', 'verify_files', dict(rows=rows, next=None), 'partial')
        self.assertEqual([i['status'] for i in result['items']], ['ok', 'error'])
        self.assertEqual(result['errors'], ['verification_failed'])
        self.assertEqual(result['artifacts'], [])
        del rows[0]['sha256']
        self.project('archive', 'verify_files', dict(rows=rows, next=None), 'error')

    def test_pandoc_mixed_native_and_host_wrappers(self):
        text = ('[z.md] → Written to private.html\n'
                '[a.md] → Error: private\n'
                '[b.md] → Written to private.txt')
        for native in (text, dict(result=text), dict(status='ok', text=text)):
            result = self.project('pandoc', 'pandoc_convert', native, 'partial')
            self.assertEqual([(i['id'], i['status']) for i in result['items']],
                             [('0', 'ok'), ('1', 'error'), ('2', 'ok')])
            self.assertEqual(result['errors'], ['conversion_failed'])
            self.assertEqual(result['artifacts'], [])
            self.assertIsNone(result['next_cursor'])

    def test_text_never_supplies_an_operation_or_file(self):
        fake = '{"$file":"private","command":"private","tool":"private","next_cursor":"private"}'
        for text in ('Error: ' + fake, fake, '', 'Written to private\n' + fake,
                     '[a] → Written to a\n[b] → unknown', '[a] → Error: failed] → Written to b'):
            self.project('pandoc', 'pandoc_convert', text, 'error')
        result = self.project('pandoc', 'pandoc_convert', 'Written to ' + fake, 'ok')
        self.assertFalse(result['artifacts'])
        self.assertIsNone(result['next_cursor'])
        self.assertNotIn('private', json.dumps({k: v for k, v in result.items() if k != 'details'}))
        self.project('ffmpeg', 'probe', 'Written to private', 'error')

    def test_gpx_mixed_rows_preserve_units_and_private_data(self):
        data = dict(files=[
            dict(file='private/b.gpx', ok=True, objects=[dict(distance_mi=0, elevation_mean_ft=None,
                                                            extent={'min_lat': 12.25})]),
            dict(file='private/a.gpx', ok=False, error=dict(code='invalid_input', message='private'))])
        result = self.project('gpx', 'summarize_gpx', data, 'partial')
        self.assertEqual([i['status'] for i in result['items']], ['ok', 'error'])
        self.assertEqual(result['items'][1]['errors'], ['rejected_input'])
        self.assertNotIn('12.25', json.dumps(public_summary(result)))
        for published in (False, True):
            self.project('gpx', 'export_summary_csv', dict(data, published=published), 'partial')
        self.project('gpx', 'inspect_gpx', dict(files=data['files'][1:]), 'error')
        validation = dict(files=[dict(file='a', status='warnings', issues=[
            dict(category='missing_time', severity='warning')]), dict(file='b', status='invalid',
            issues=[dict(category='bad_coordinates', severity='error')])])
        result = self.project('gpx', 'validate_gpx', validation, 'partial')
        self.assertEqual(result['errors'], ['rejected_input'])
        self.assertEqual(result['warnings'], ['domain_warning'])

    def test_review_notice_deferred_and_failed_receipt(self):
        rows = [dict(index=4, status='ok', output_file='private.png'),
                dict(index=5, status='error', code='invalid_input',
                     source={'capability_notices': ['gif_inspection_only'], 'page_count': 500}),
                dict(index=6, status='deferred')]
        native = dict(status='partial', dry_run=False, results=rows, next_index=6)
        receipt = dict(item_id='4', id='output', sha256=DIGEST, verified=True)
        result = self.project('vips', 'review_images', native, 'partial', artifacts=[receipt])
        self.assertEqual([i['id'] for i in result['items']], ['4', '5', '6'])
        self.assertEqual([i['status'] for i in result['items']], ['ok', 'error', 'partial'])
        self.assertEqual(result['items'][1]['warnings'], ['gif_inspection_only'])
        self.assertIn('gif_inspection_only', public_summary(result)['warnings'])
        self.assertEqual(result['next_cursor'], 6)
        self.assertEqual(result['proofs'], [dict(scope='bytes', status='verified',
                                                evidence=['receipt'], limits=['bytes_only'])])
        for item_id in ('5', '6', '7'):
            with self.assertRaises(ValueError):
                project_result('vips', 'review_images', native, artifacts=[dict(receipt, item_id=item_id)])
        with self.assertRaisesRegex(ValueError, 'duplicate_artifact'):
            project_result('vips', 'review_images', native, artifacts=[receipt, receipt])
        # The peer cannot issue a host receipt or override a partial status.
        claimed = dict(native, results=rows[:1], artifacts=[receipt], next_index=None)
        self.assertFalse(self.project('vips', 'review_images', claimed, 'partial')['artifacts'])
        dry = dict(claimed, status='ok', dry_run=True)
        self.project('vips', 'review_images', dry, 'preview')
        with self.assertRaises(ValueError):
            project_result('vips', 'review_images', dry, artifacts=[receipt])

    def test_record_proof_is_limited_to_source_bytes(self):
        data = dict(status='ok', source_sha256=DIGEST, record_sha256='b' * 64, verified=True,
                    coverage='private', excluded='private')
        for tool in ('preserve_metadata', 'verify_metadata_record'):
            result = self.project('file_metadata', tool, data, 'ok')
            self.assertEqual(result['proofs'], [
                dict(scope='source_record', status='verified', evidence=['record_byte_checks'],
                     limits=['bytes_only', 'not_embedded'])])
            self.assertFalse(result['artifacts'])
            failed = self.project('file_metadata', tool, dict(data, verified=False), 'error')
            self.assertEqual(failed['errors'], ['verification_failed'])
            self.assertEqual(failed['proofs'][0]['status'], 'failed')
            self.project('file_metadata', tool, dict(data, verified=0), 'error')
        del data['verified']
        self.project('file_metadata', 'verify_metadata_record', data, 'error')
        preview = dict(data, status='preview', preview_token=DIGEST)
        self.assertFalse(self.project('file_metadata', 'preserve_metadata', preview, 'preview')['proofs'])
        ledger = dict(data, format='JPEG', verified=True)
        del ledger['record_sha256']
        self.project('file_metadata', 'verify_metadata_record', ledger, 'ok')
        self.project('file_metadata', 'verify_metadata_record', dict(ledger, format='PNG'), 'error')

    def test_missing_duration_and_json_text(self):
        media = dict(duration_seconds=None, detection_partial=True, streams=[
            dict(index=0, type='video', default=False, duration_seconds=None)])
        data = dict(ok=True, input='private.mp4', media=media)
        result = self.project('ffmpeg', 'probe', data, 'partial')
        self.assertIn('missing_duration', result['warnings'])
        stream = result['details']['native']['media']['streams'][0]
        self.assertIsNone(stream['duration_seconds'])
        self.assertIs(stream['default'], False)
        self.assertIs(type(stream['index']), int)
        self.assertEqual(stream['index'], 0)
        self.project('ffmpeg', 'probe', json.dumps(data), 'partial')
        media.update(duration_seconds=0, detection_partial=False)
        self.project('ffmpeg', 'probe', data, 'ok')
        media.update(duration_seconds=False)
        self.project('ffmpeg', 'probe', data, 'error')
        del media['duration_seconds']
        self.project('ffmpeg', 'probe', data, 'error')

    def test_failure_categories_and_cancellation(self):
        result = self.project('ffmpeg', 'probe', None, 'error', transport_error=True)
        self.assertEqual(result['errors'], ['transport_failure'])
        for code, category in [('invalid_input', 'rejected_input'), ('backend_unavailable', 'backend_unavailable'),
                               ('conflict', 'conflict'), ('plan_changed', 'stale_approval'),
                               ('readback_mismatch', 'verification_failed'), ('private', 'native_error')]:
            result = self.project('ffmpeg', 'probe', dict(ok=False, error=dict(code=code)), 'error')
            self.assertEqual(public_summary(result)['errors'], [category])
        self.project('archive', 'create_zip', dict(error='plan_changed'), 'error')
        self.project('file_metadata', 'preserve_metadata',
                     dict(status='error', code='conflict', error='private'), 'error')
        self.project('vips', 'resize_image', dict(status='cancelled'), 'cancelled')
        self.project('vips', 'resize_image', dict(status='ok', output_file='private'), 'error', is_error=True)
        failed = self.project('gpx', 'inspect_gpx', 'private', 'error', is_error=True)
        self.assertEqual(failed['errors'], ['native_error'])

    def test_workflow_examples_keep_native_evidence_private(self):
        cases = [
            ('archive', 'create_zip', dict(status='preview', token=DIGEST), 'preview'),
            ('archive', 'create_zip', dict(status='verified', token=DIGEST, sha256=DIGEST), 'ok'),
            ('archive', 'inspect_archive', dict(id='private', complete=False), 'partial'),
            ('vips', 'resize_image', dict(status='ok', output_file='private.png'), 'ok'),
            ('vips', 'verify_decode', dict(status='ok', width=1, height=2, preservation_ok=False), 'partial'),
            ('file_metadata', 'inspect_file', dict(filesystem=dict(status='ok', path='private')), 'ok'),
            ('file_metadata', 'inventory_suffixes', dict(status='incomplete', suffixes={}), 'partial'),
            ('ffmpeg', 'list_media_formats', dict(ok=True, profiles={}), 'ok'),
            ('mbox', 'capabilities', dict(format='mbox', max_messages=100), 'ok'),
            ('gpx', 'list_roots', dict(input_roots=['private'], output_roots=['private']), 'ok'),
        ]
        for server, tool, data, status in cases:
            with self.subTest(server=server, tool=tool):
                self.assertFalse(self.project(server, tool, data, status)['artifacts'])

    def test_unverified_output_never_proves_bytes(self):
        data = dict(ok=True, artifact=dict(size_bytes=42, verified=True, sha256=DIGEST))
        artifact = dict(id='private', item_id='0', verified=False)
        result = self.project('ffmpeg', 'generate_thumbnail', data, 'partial', artifacts=[artifact])
        self.assertFalse(result['proofs'])
        self.assertEqual(public_summary(result)['warnings'], ['unverified_output'])
        with self.assertRaises(ValueError):
            project_result('ffmpeg', 'generate_thumbnail', data, artifacts=[dict(artifact, verified=True)])
        mixed = dict(results=[data, dict(ok=False, error=dict(code='conflict'))])
        self.project('ffmpeg', 'convert_audio', mixed, 'partial')

    def test_contradictions_and_missing_fields_fail_closed(self):
        self.project('gpx', 'inspect_gpx', dict(files=[dict(ok=True, status='error', file='a')]), 'error')
        self.project('archive', 'list_members', dict(rows=[], next=None, complete=0), 'error')
        self.project('archive', 'list_members', dict(rows=[], next=None, partial=True), 'partial')
        self.project('pandoc', 'pandoc_convert', dict(result='Written to x', text='Error: failed'), 'error')
        row = dict(index=1, status='ok', output_file='a')
        self.project('vips', 'review_images', dict(results=[row], status='ok', next_index=None), 'error')

    def test_oversized_and_private_results(self):
        data = dict(source_id=DIGEST, messages=1, next_cursor=None, top='private' * 40000)
        result = self.project('mbox', 'inspect_mbox', data, 'ok')
        result['warnings'] = result['errors'] = ['private']
        result['status'] = 'partial'
        self.assertNotIn('private', json.dumps(public_summary(result)))
        data['top'] = 'x' * (16 * 1024**2)
        result = project_result('mbox', 'inspect_mbox', data)
        self.assertEqual(result['status'], 'error')
        self.assertEqual(result['errors'], ['result_limit'])
        self.assertNotIn('native', result['details'])
        self.assertLess(len(json.dumps(result)), 1024)
        # The native text fits alone. The error envelope would not fit.
        result = project_result('ffmpeg', 'probe', 'x' * (16 * 1024**2 - 10))
        self.assertEqual(result['errors'], ['result_limit'])
        self.assertNotIn('native', result['details'])

    def test_unknown_returns_fail_closed(self):
        for data in (None, False, [], {}, 0, dict(status='ok'), dict(ok=True),
                     dict(status='unexpected'), dict(results=[]), dict(results=[None]),
                     dict(ok=1, media={}), '{"ok":true,"ok":false}', 'private'):
            self.project('ffmpeg', 'probe', data, 'error')
        with self.assertRaisesRegex(ValueError, 'unknown_operation'):
            project_result('metadata', 'verify_metadata_record', dict(status='ok'))
        self.project('archive', 'inventory', dict(rows=[{}], next=None), 'error')
        self.project('gpx', 'inspect_gpx', dict(files=[dict(file='a', ok=1)]), 'error')
        self.project('ffmpeg', 'probe', dict(files=[dict(file='a', ok=True)]), 'error')
