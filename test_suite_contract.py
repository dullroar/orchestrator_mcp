"""Synthetic v1 contract examples. No peer calls, files or approvals."""
import unittest
from copy import deepcopy

from jsonschema import Draft202012Validator

import suite_contract as contract
from runtime import internal, public


FILE = {'path': 'in.jpg'}
OUT = {'destination': {'path': 'out.png'}}
ITEM = {'id': 'a', 'path': 'in.zip'}
PAIR = {'left': {'source_id': 'a', 'path': 'a.jpg'},
        'right': {'source_id': 'b', 'path': 'b.jpg'}}


def request(inputs=None, outputs=None, **options):
    return dict(contract_version=1, inputs=inputs or {}, outputs=outputs or {}, options=options)


class Vocabulary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = contract._catalog()
        cls.rows = contract.indexed(cls.catalog)

    def test_schema_and_every_qualified_entry(self):
        Draft202012Validator.check_schema(contract.SCHEMA)
        baseline = contract.indexed(contract._catalog(True))
        self.assertEqual(len(baseline), 137)
        self.assertEqual(baseline.keys(), contract._operations(True).keys())
        for key, original in baseline.items():
            self.assertEqual(contract.operation(*key, legacy=True)['schema_digest'], original['schema_digest'])
        self.assertEqual(len(self.rows), 146)
        self.assertEqual(set(self.rows), set(contract._operations()))
        for key, row in self.rows.items():
            with self.subTest(key=key):
                op = contract.operation(*key)
                contract.validate('operation', op)
                self.assertEqual(op['schema_digest'], row['schema_digest'])
                self.assertEqual(op['effect'], row['policy']['effect'])
                self.assertEqual(op['private'], row['policy']['private'])
                self.assertEqual(op['limits']['timeout_seconds'], row['policy']['timeout_seconds'])
                self.assertEqual(op['availability'], 'unknown')
                self.assertNotIn('example', op)
                self.assertIn(key, contract.candidates(op['action'], op['subject']))
                for b in op['inputs'] + op['outputs'] + op['options']:
                    self.assertEqual(b['required'], b['field'] in row['inputs']['required'])
                if op['native_only']:
                    spec = contract.ROLES['operations']['.'.join(key)]
                    self.assertTrue(op['native_only'].strip())
                    self.assertIsInstance(spec['native_only']['example'], dict)
                    with self.assertRaisesRegex(ValueError, 'native_only'):
                        contract.validate_request(*key, request())

    def test_qualified_selection_and_alias(self):
        self.assertEqual(public('metadata'), 'file_metadata')
        self.assertEqual(internal('file_metadata'), 'metadata')
        for server in ('', 'metadata', 'metadata_mcp', 'vips'):
            with self.assertRaises(ValueError):
                contract.operation(server, 'inspect_file')
        self.assertEqual(contract.candidates('create_contact_sheet'), [])
        for action, subject, key in [
                ('compose', 'image.contact_sheet', ('vips', 'create_contact_sheet')),
                ('compose', 'video.contact_sheet', ('ffmpeg', 'create_contact_sheet')),
                ('export', 'video.thumbnail', ('ffmpeg', 'generate_thumbnail')),
                ('export', 'image.thumbnail', ('vips', 'thumbnail')),
                ('export', 'file.metadata_csv', ('file_metadata', 'export_metadata_csv')),
                ('export', 'mailbox.metadata_csv', ('mbox', 'export_metadata_csv'))]:
            self.assertGreater(len(contract.candidates(action)), 1)
            self.assertEqual(contract.candidates(action, subject), [key])

    def test_duplicate_and_unclassified_entries(self):
        for text in ('{"inputs":{"source":1,"source":2}}', '{"options":{"width":1,"width":2}}',
                     '{"vips.thumbnail":{},"vips.thumbnail":{}}', '{"width":NaN}'):
            with self.assertRaises(ValueError):
                contract.loads(text)
        first = self.catalog['operations'][0]
        for row in (first, dict(first, tool='new_tool'), dict(first, policy=None)):
            rows = [row, *self.catalog['operations'][1:]]
            if row is first:
                rows.append(first)
            with self.assertRaises(ValueError):
                contract.build(dict(operations=rows), contract.ROLES)
        for change in (dict(inputs=['media', 'media']), dict(inputs=['clips']),
                       dict(options=['unknown'])):
            table = deepcopy(contract.ROLES)
            table['operations']['ffmpeg.probe'].update(change)
            with self.assertRaises(ValueError):
                contract.build(self.catalog, table)
        op = contract.operation('vips', 'thumbnail')
        op['options'].append(op['options'][0])
        with self.assertRaisesRegex(ValueError, 'duplicate_field'):
            contract.validate('operation', op)

    def test_collision_roles_and_effects(self):
        for server in {s for s, _ in self.rows} - {'orchestrator'}:
            for tool in ['list_roots', 'capabilities']:
                if tool == 'capabilities' and server not in {'vips', 'archive', 'mbox', 'file_metadata'}:
                    continue
                op = contract.operation(server, tool, legacy=True)
                self.assertEqual((op['inputs'], op['outputs'], op['options'], op['effect']),
                                 ([], [], [], 'read'))
        for server, tool, field, many, maximum, dest, effect, approval in [
                ('vips', 'create_contact_sheet', 'input_paths', True, 32, 'output_file', 'write', 'none'),
                ('ffmpeg', 'create_contact_sheet', 'input', False, 1, 'output', 'write', 'none'),
                ('file_metadata', 'export_metadata_csv', 'directory', False, 1, 'destination',
                 'preview', 'preview_token'),
                ('mbox', 'export_metadata_csv', 'path', False, 1, 'output_path', 'write', 'none')]:
            op = contract.operation(server, tool)
            source, = op['inputs']
            target, = op['outputs']
            self.assertEqual((source['field'], source['many'], source['glob'], source['max_resolved']),
                             (field, many, False, maximum))
            self.assertEqual((target['field'], target['kind'], target['many']), (dest, 'file', False))
            self.assertEqual((op['effect'], op['approval']), (effect, approval))
        self.assertEqual(contract.operation('vips', 'create_contact_sheet')['details'],
                         {'order': 'path', 'accepted_order': ['path', 'given']})

    def test_discovery_version_limits_and_extensions(self):
        query = dict(contract_version=1, tool='create_contact_sheet', limit=20)
        contract.validate('discovery_request', query)
        contract.validate('discovery_request', dict(contract_version=1))
        for bad in ({}, dict(query, contract_version=True), dict(query, contract_version=2),
                    dict(query, limit=0), dict(query, limit=101), dict(query, cursor=''),
                    dict(query, cursor='a' * 4097), dict(query, input_root='private')):
            with self.assertRaises(ValueError):
                contract.validate('discovery_request', bad)
        op = contract.operation('vips', query['tool'])
        page = dict(server='vips', contract_version=1, operations=[op], next_cursor=None,
                    warnings=[], status='ok')
        contract.validate('discovery', page)
        for bad in (dict(page, operations=[op, op]), dict(page, roots=[]),
                    dict(page, operations=[dict(op, details={'path': 'private'})])):
            with self.assertRaises(ValueError):
                contract.validate('discovery', bad)
        for key in op:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                contract.validate('operation', {k: v for k, v in op.items() if k != key})
        op['inputs'].clear()
        self.assertTrue(contract.operation('vips', query['tool'])['inputs'])

    def test_publication_and_continuation(self):
        for key, field, kind, out in [
                (('mbox', 'export_metadata_csv'), 'cursor', 'string', 'next_cursor'),
                (('archive', 'inventory'), 'after', 'string', 'next'),
                (('archive', 'inspect_manifest'), 'start', 'integer', 'next'),
                (('vips', 'compare_renderings'), 'offset', 'integer', 'next_offset'),
                (('vips', 'review_images'), 'start_index', 'integer', 'next_index')]:
            self.assertEqual(contract.operation(*key)['continuation'],
                             dict(field=field, type=kind, next=out, terminal=None, query='same_selection'))
        self.assertIsNone(contract.operation('mbox', 'export_eml')['continuation'])
        for server, tool, approval in [('vips', 'review_images', 'dry_run'),
                                       ('archive', 'extract', 'token'),
                                       ('orchestrator', 'run_workflow', 'job_token')]:
            self.assertEqual(contract.operation(server, tool)['approval'], approval)


class Requests(unittest.TestCase):
    def test_native_or_request(self):
        typed = request({'source': {'path': 'clip.mp4'}}, {'destination': {'path': 'frame.jpg'}},
                        timestamp_seconds=2)
        native = dict(input='clip.mp4', output='frame.jpg', timestamp_seconds=2)
        step = dict(id='preview', server='ffmpeg', tool='generate_thumbnail')
        contract.validate('step', dict(step, arguments=native))
        contract.validate('step', dict(step, request=typed))
        contract.validate_request('ffmpeg', 'generate_thumbnail', typed)
        for bad in (step, dict(step, request=typed, arguments=native),
                    dict(step, tool='unclassified', arguments=native),
                    dict(step, request=dict(typed, options={'timestamp_seconds': '2s'})),
                    dict(step, request=dict(typed, contract_version=2))):
            with self.assertRaises(ValueError):
                contract.validate('step', bad)

    def test_positive_and_negative_example_for_each_role(self):
        examples = [
            ('ffmpeg', 'burn_subtitles', request({'source': {'path': 'in.mp4'},
                                                 'subtitles': {'path': 'en.srt'}}, OUT)),
            ('vips', 'compose_overlay', request({'source': FILE, 'overlay': {'path': 'a.png'}}, OUT)),
            ('vips', 'verify_webp_pixels', request({'source': FILE, 'final': {'path': 'final.webp'}},
                                                  source_sha256='0'*64, final_sha256='1'*64)),
            ('file_metadata', 'transfer_webp_metadata',
             request({'source': FILE, 'staged': {'path': 'stage.webp'}}, OUT, record_sha256='2'*64,
                     encoder=dict(id='encoder', version='1'), pixel_reader=dict(id='reader', version='1'))),
            ('file_metadata', 'copy_metadata', request({'source': FILE, 'donor': {'path': 'a.jpg'}},
                                                       OUT, fields=['description'])),
            ('file_metadata', 'verify_metadata_record', request({'source': FILE,
                    'record': {'$file': 'save', 'path': 'a.metadata.json'}})),
            ('gpx', 'compare_gpx', request({'left': {'path': 'a.gpx'}, 'right': {'path': 'b.gpx'}})),
            ('mbox', 'export_review_index', request({'source': {'path': 'a.mbox'},
                    'identities': {'path': 'ids.txt'}}, {'destination': {'path': 'index.sqlite'}})),
            ('archive', 'compare_archives', request({'source': [ITEM], 'loose': [dict(ITEM, id='b')]})),
            ('vips', 'compare_renderings', request({'pairs': [PAIR]})),
            ('archive', 'verify_files', request({'source': [dict(ITEM, expected_size=1,
                                                                  expected_sha256='0' * 64)]})),
            ('archive', 'create_zip', request({'source': [dict(ITEM, member='a.txt')]},
                                              {'destination': {'path': 'new.zip'}})),
            ('file_metadata', 'read_date_manifest', request({'source': [PAIR['left']]})),
            ('file_metadata', 'export_metadata_csv', request({'source': {'directory': 'photos'}},
                                                              {'destination': {'path': 'files.csv'}})),
            ('mbox', 'export_attachment', request({'source': {'path': 'a.eml'}}, OUT,
                                                  source_id={'$result': 'inspect'}, index=0)),
        ]
        covered = set()
        for server, tool, valid in examples:
            with self.subTest(tool=tool):
                contract.validate_request(server, tool, valid)
                for group in ['inputs', 'outputs']:
                    for role in valid[group]:
                        covered.add(role)
                        bad = deepcopy(valid)
                        bad[group][role] = {'text': 'a.jpg'}
                        with self.assertRaises(ValueError):
                            contract.validate_request(server, tool, bad)
        # Native landmark lists carry identity and freshness. Test each list in place.
        spec = contract.ROLES['operations']['file_metadata.search_landmarks']
        native = contract._rows()['file_metadata', 'search_landmarks']['inputs']
        for role in ('references', 'candidates'):
            example = deepcopy(spec['native_only']['example'])
            contract._native_fields(native, '', example)
            del example[role][0]['path']
            with self.assertRaises(ValueError):
                contract._native_fields(native, '', example)
            covered.add(role)
        self.assertEqual(covered, {b['role'] for b in contract.ROLES['bindings'].values()})

    def test_singular_globs_and_plural_singleton(self):
        glob = {'glob': 'clips/*.mp4'}
        folder = {'destination': {'directory': 'out'}}
        for server, tool, cap, target in [('ffmpeg', 'convert_video', 16, 'existing_directory'),
                                           ('vips', 'adjust_tone', 32, 'directory'),
                                           ('pandoc', 'pandoc_convert', 4096, 'directory')]:
            op = contract.operation(server, tool)
            src, = op['inputs']
            self.assertEqual((src['glob'], src['many'], src['max_resolved']), (True, False, cap))
            self.assertEqual(op['outputs'][0]['on_glob'], target)
            options = {'to': 'html'} if server == 'pandoc' else {}
            contract.validate_request(server, tool, request({'source': glob}, folder, **options))
            with self.assertRaises(ValueError):
                contract.validate_request(server, tool, request({'source': glob}, OUT, **options))
        src, = contract.operation('gpx', 'write_gpx')['inputs']
        self.assertEqual((src['field'], src['many'], src['glob'], src['max_resolved']),
                         ('paths', True, True, 1))
        track = {'glob': 'trip/*.gpx'}
        dest = {'destination': {'path': 'one.gpx'}}
        contract.validate_request('gpx', 'write_gpx', request({'source': [track]}, dest))
        for value in (track, [], [track, track]):
            with self.assertRaises(ValueError):
                contract.validate_request('gpx', 'write_gpx', request({'source': value}, dest))

    def test_order_and_redactions(self):
        for value in ([FILE, FILE], [FILE, {'redacted': True}]):
            contract.validate_request('vips', 'create_contact_sheet',
                                      request({'source': value}, OUT, order='given'))
        for value in ([FILE] * 33, FILE, [{'glob': '*.jpg'}], [FILE, {'redacted': True}]):
            with self.assertRaises(ValueError):
                contract.validate_request('vips', 'create_contact_sheet', request({'source': value}, OUT))
        with self.assertRaises(ValueError):
            contract.validate_request('ffmpeg', 'create_contact_sheet', request({'source': [FILE]}, OUT))

    def test_inline_options_and_references(self):
        inline = {'source': {'text': 'a.md'}}
        contract.validate_request('pandoc', 'pandoc_convert',
                                  request(inline, source_format='markdown', to='html'))
        for invalid in (request(inline, to='html'), request(inline, source_is_file=True, to='html'),
                        request({'source': {'path': '../doc.md'}}, to='html'),
                        request({'source': {'path': '*.md'}}, to='html'),
                        request({'source': FILE}, to='html', extra_args=['--reference-doc=../x.docx'])):
            with self.assertRaises(ValueError):
                contract.validate_request('pandoc', 'pandoc_convert', invalid)
        for options in ({'input_root': '.'}, {'output_file': 'other'}, {'allow_hydration': True},
                        {'width': '10px'}, {'fit': {'width': 1, 'height': 2, 'other': 3}}):
            with self.assertRaises(ValueError):
                contract.validate_request('vips', 'resize_image', request({'source': FILE}, OUT, **options))
        items = {'source': [ITEM]}
        contract.validate_request('archive', 'extract', request(items, token={'$result': 'plan'}))
        with self.assertRaises(ValueError):
            contract.validate_request('archive', 'extract', request(items, token='unbound'))

    def test_apply_needs_a_preview_and_offset_is_not_always_a_page(self):
        export = request({'source': {'directory': 'photos'}}, {'destination': {'path': 'files.csv'}},
                         preview=False, expected_preview={'$result': 'preview'})
        contract.validate_request('file_metadata', 'export_metadata_csv', export)
        for options in ({'preview': False}, {'expected_preview': {'$result': 'preview'}}):
            with self.assertRaisesRegex(ValueError, 'preview_mismatch'):
                contract.validate_request('file_metadata', 'export_metadata_csv', dict(export, options=options))
        eml = request({'source': {'path': 'archive.mbox'}}, {'destination': {'path': 'one.eml'}},
                      offset=0, source_id={'$result': 'inspect'})
        contract.validate_request('mbox', 'export_eml', eml)
        eml['options']['offset'] = {'$result': 'page'}
        with self.assertRaisesRegex(ValueError, 'invalid_continuation'):
            contract.validate_request('mbox', 'export_eml', eml)

    def test_units(self):
        for server, tool, field, unit in [
                ('ffmpeg', 'generate_thumbnail', 'timestamp_seconds', 'seconds'),
                ('vips', 'resize_image', 'fit.height', 'pixels'),
                ('file_metadata', 'set_gps', 'longitude', 'degrees'),
                ('gpx', 'summarize_timing', 'moving_threshold_mps', 'm/s'),
                ('gpx', 'export_laps_csv', 'lap_length', 'lap_unit')]:
            self.assertEqual(contract.operation(server, tool)['units'][field], unit)
        tracks = {'source': [{'path': 'trip.gpx'}]}
        for unit in ('m', 'km', 'mi'):
            contract.validate_request('gpx', 'summarize_gpx',
                                      request(tracks, distance_unit=unit, elevation_unit='ft'))
        for options in ({'distance_unit': 'miles'}, {'elevation_unit': 'km'}):
            with self.assertRaises(ValueError):
                contract.validate_request('gpx', 'summarize_gpx', request(tracks, **options))


class Results(unittest.TestCase):
    def test_results_and_proofs(self):
        proof = dict(scope='bytes', status='verified', evidence=['receipt'], limits=['bytes_only'])
        contract.validate('proof', proof)
        for bad in (dict(proof, status='ok'), dict(proof, evidence=[]), dict(proof, delete=True)):
            with self.assertRaises(ValueError):
                contract.validate('proof', bad)
        result = dict(contract_version=1, server='vips', tool='review_images', status='partial',
                      items=[dict(id='a', status='ok', details={'index': 0}),
                             dict(id='b', status='error', details={}, errors=['decode_failed'])],
                      artifacts=[dict(id='preview', item_id='a', verified=True, sha256='a' * 64)],
                      warnings=['limited'], errors=[], next_cursor=2, proofs=[proof],
                      details={'native': {'complete': False, 'duration': None}})
        original = deepcopy(result)
        contract.validate('result', result)
        self.assertEqual(result, original)
        for key in result:
            with self.subTest(missing=key), self.assertRaises(ValueError):
                contract.validate('result', {k: v for k, v in result.items() if k != key})
        for bad in (dict(result, status='ok'), dict(result, status='unknown'),
                    dict(result, artifacts=[dict(result['artifacts'][0], item_id='b')]),
                    dict(result, artifacts=[dict(id='preview', item_id='a', verified=True)])):
            with self.assertRaises(ValueError):
                contract.validate('result', bad)
        for status in ('ok', 'preview', 'cancelled', 'error'):
            contract.validate('result', dict(result, status=status, items=[], artifacts=[], proofs=[]))


if __name__ == '__main__':
    unittest.main()
