"""Offline examples for S3 and S5. Never call a peer or write a file."""
import json
import unittest
from copy import deepcopy

import suite_contract as contract
from bindings import prepare
from runtime import Task
from suite_arguments import compile_step


FILE = {'path': 'a.jpg'}
OUT = {'path': 'out.png'}
ITEM = dict(id='a', path='a.zip')
PAIR = dict(left=dict(source_id='a', path='a.jpg'), right=dict(source_id='b', path='b.jpg'))
REF = {'$result': 'plan'}
THUMB = dict(id='preview', server='ffmpeg', tool='generate_thumbnail')
NATIVE = dict(input='clip.mp4', output='frame.jpg', timestamp_seconds=2)


def request(source=None, destination=None, *, inputs=None, **options):
    data = dict(contract_version=1, options=options, inputs=dict(inputs or {}))
    if source is not None:
        data['inputs']['source'] = source
    if destination is not None:
        data['outputs'] = dict(destination=destination)
    return data


def step(server, tool, *args, **kwargs):
    return dict(id='call', server=server, tool=tool, request=request(*args, **kwargs))


def schema_for(server, tool, **constraints):
    # The offline catalog stores field names, types and defaults. It omits
    # native bounds and enums. Supply those separately for the boundary tests.
    fields = contract._rows()[server, tool]['inputs']
    props = {k: {} for k in fields['paths'] if '.' not in k}
    props.update(constraints)
    return dict(type='object', properties=props, additionalProperties=False,
                required=[k for k in fields['required'] if '.' not in k])


def compile_example(data, *prior, **constraints):
    key = data['server'], data['tool']
    task = compile_step(data, schema_for(*key, **constraints), producers={p.id: p for p in prior})
    try:
        contract._native_fields(contract._rows()[key]['inputs'], '', prepare(task)[0])
    except ValueError as exc:
        raise AssertionError('Compiled arguments do not match the catalog') from exc
    return task


class Arguments(unittest.TestCase):
    def test_s3_same_call_and_approval_inputs(self):
        schema = schema_for('ffmpeg', 'generate_thumbnail', timestamp_seconds=dict(type='number', minimum=0))
        typed = dict(THUMB, request=request(dict(path='clip.mp4'), dict(path='frame.jpg'), timestamp_seconds=2))
        native = dict(THUMB, arguments=NATIVE)
        expected = Task(**native)
        for data in (native, typed):
            actual = compile_step(json.dumps(data), schema)
            self.assertEqual(actual, expected)
            self.assertEqual(prepare(actual), (NATIVE, [], ['clip.mp4'], False))
            bad = deepcopy(data)
            (bad['arguments'] if 'arguments' in bad else bad['request']['options'])['timestamp_seconds'] = -1
            with self.assertRaisesRegex(ValueError, 'schema_mismatch'):
                compile_step(bad, schema)
        duplicate = json.dumps(typed).replace('"timestamp_seconds": 2', '"timestamp_seconds": 1, "timestamp_seconds": 2')
        with self.assertRaisesRegex(ValueError, 'duplicate_key'):
            compile_step(duplicate, schema)
        for bad in (dict(typed, arguments=NATIVE), THUMB, dict(typed, server=''),
                    dict(typed, server='vips'), dict(typed, tool='unknown'),
                    dict(typed, request=request(FILE, OUT, timestamp_seconds='2s')),
                    dict(typed, request=request(FILE, OUT, timestamp_seconds=2, output='other.jpg'))):
            with self.assertRaises(ValueError):
                compile_step(bad, schema)

    def test_every_peer_mapping_and_native_exception(self):
        # Independent native spellings and examples for the reviewed bindings.
        samples = {
            'item': ('item', ITEM), 'parts': ('items', [ITEM]), 'files': ('items', [ITEM]),
            'loose': ('loose', [dict(id='b', path='loose.txt')]),
            'expected': ('items', [dict(ITEM, expected_size=1, expected_sha256='0' * 64)]),
            'members': ('items', [dict(ITEM, member='box.zip')]),
            'pairs': ('pairs', [PAIR]), 'dates': ('records', [PAIR['left']]),
            'directory': ('directory', 'folder'), 'scan': ('input_directory', 'images'),
            'media': ('input', 'in.mp4'), 'media_batch': ('input', 'in.mp4'),
            'clips': ('input', ['z.mp4', 'a.mp4', 'z.mp4']), 'subtitles': ('subtitles', 'en.srt'),
            'path': ('path', 'a.jpg'), 'source': ('source', 'a.jpg'), 'donor': ('donor', 'b.jpg'),
            'record': ('record', 'a.metadata.json'), 'left': ('left', 'a.jpg'), 'right': ('right', 'b.jpg'),
            'staged': ('staged', 'stage.webp'), 'final': ('final', 'final.webp'),
            'tracks': ('paths', ['a.gpx', 'b.gpx']), 'geometry': ('paths', ['a.gpx']),
            'a': ('path_a', 'a.gpx'), 'b': ('path_b', 'b.gpx'),
            'mailbox': ('path', 'a.mbox'), 'message': ('path', 'a.eml'),
            'identities': ('identities_path', 'ids.txt'), 'document': ('source', 'doc.md'),
            'image': ('input_path', 'a.jpg'), 'overlay': ('overlay_path', 'logo.png'),
            'images': ('input_paths', ['z.jpg', 'a.jpg', 'z.jpg']), 'tiles': ('input_paths', ['a.jpg']),
        }
        destinations = dict(destination='destination', media_file='output', media_output='output',
                            output_path='output_path', document_output='output_file', image_file='output_file',
                            image_output='output_file', new_folder='output_directory', folder='output_directory')
        options = dict(encoder=dict(id='encoder', version='1'), pixel_reader=dict(id='reader', version='1'),
                       record_sha256='1'*64, preview_sha256='2'*64, source_sha256='3'*64, final_sha256='4'*64,
                       token=REF, plan_id=REF, action='verify', subtitle_index=0, timestamp_seconds=2,
                       turn='clockwise_90', start_seconds=0.5, end_seconds=3, fields=['title'],
                       author='Sample', copyright='Sample', description='Sample', latitude=1.0, longitude=2.0,
                       profile='photo_location_and_serials', operations=[dict(op='set', field='title', value='A')],
                       object_kind='track', source_id='a' * 64, offset=0, index=0, to='html', output_format='png',
                       width=100, height=80, left=0, top=2, page_index=0, background='white',
                       direction='horizontal', threshold=128, operation='crop_image',
                       recipe=dict(output_format='png'), acknowledge_partial=True, channels=['red'])
        for (server, tool), op in contract._operations().items():
            if server == 'orchestrator':
                continue
            if (server, tool) not in contract._operations(True):
                import runtime
                if (runtime.internal(server), tool) not in runtime.REGISTRY:
                    with self.assertRaisesRegex(ValueError, 'unapproved_tool'):
                        prepare(Task(id='call', server=server, tool=tool))
                    continue
            spec = contract.ROLES['operations'][server + '.' + tool]
            header = dict(id='call', server=server, tool=tool)
            with self.subTest(server=server, tool=tool):
                if op['native_only']:
                    native = spec['native_only']['example']
                    self.assertEqual(compile_example(dict(header, arguments=native)).arguments, native)
                    with self.assertRaisesRegex(ValueError, 'native_only'):
                        compile_example(dict(header, request=request()))
                    continue
                opts = {o['field']: options[o['field']] for o in op['options'] if o['required']}
                if tool == 'resize_image':
                    opts['scale_percent'] = 50
                expected, inputs = dict(opts), {}
                for name in spec['inputs']:
                    field, value = samples[name]
                    expected[field] = value
                    if name == 'document':
                        expected['source_is_file'] = True
                    rule = contract.ROLES['bindings'][name]
                    if rule['kind'] == 'directory':
                        value = dict(directory=value)
                    elif isinstance(value, str):
                        value = dict(path=value)
                    elif isinstance(value, list) and isinstance(value[0], str):
                        value = [dict(path=v) for v in value]
                    inputs[rule['role']] = value
                dest = None
                for name in spec['outputs']:
                    field = destinations[name]
                    dest = {'directory': 'out'} if field == 'output_directory' else OUT
                    expected[field] = next(iter(dest.values()))
                prior = []
                if 'token' in opts:
                    plan = 'cache_extraction_plan' if 'plan_id' in opts else 'plan_extraction'
                    prior.append(compile_example(dict(step('archive', plan, [ITEM]), id='plan')))
                typed = dict(header, request=request(inputs=inputs, destination=dest, **opts))
                task = compile_example(typed, *prior)
                self.assertEqual(task.arguments, expected)
                self.assertEqual(task, compile_example(dict(header, arguments=expected), *prior))

    def test_list_order_redactions_and_cardinality(self):
        slots = [dict(path='z.png'), {'redacted': True}, FILE, FILE]
        data = step('vips', 'create_contact_sheet', slots, OUT, order='given', tile_ids=[2, None, 4, 5])
        self.assertEqual(compile_example(data).arguments,
                         dict(input_paths=['z.png', None, 'a.jpg', 'a.jpg'], order='given',
                              tile_ids=[2, None, 4, 5], output_file='out.png'))
        for bad in (step('vips', 'create_contact_sheet', dict(path='movie.mp4'), OUT),
                    step('vips', 'create_contact_sheet', [FILE] * 33, OUT),
                    step('vips', 'create_contact_sheet', slots, OUT),
                    step('ffmpeg', 'create_contact_sheet', [FILE], OUT),
                    step('ffmpeg', 'join_clips', [FILE], OUT),
                    step('gpx', 'write_gpx', [FILE, FILE], OUT),
                    step('vips', 'compose_overlay', FILE, OUT),
                    step('vips', 'thumbnail', FILE, dict(directory='out'), width=32)):
            with self.assertRaises(ValueError):
                compile_example(bad)

    def test_globs_units_profiles_and_defaults(self):
        folder = dict(directory='out')
        data = step('ffmpeg', 'convert_video', dict(glob='clips/*.mov'), folder)
        self.assertEqual(compile_example(data).arguments, dict(input='clips/*.mov', output='out'))
        profiles = dict(enum=['mp4_playback', 'mp4_hevc', 'mpeg2_ps'])
        data['request']['options']['profile'] = 'mp4_hevc'
        self.assertEqual(compile_example(data, profile=profiles).arguments['profile'], 'mp4_hevc')
        data['request']['options']['profile'] = 'unknown'
        with self.assertRaisesRegex(ValueError, 'schema_mismatch'):
            compile_example(data, profile=profiles)
        tracks = [dict(glob='day?.gpx'), dict(path='end.gpx')]
        units = dict(distance_unit='mi', elevation_unit='ft')
        self.assertEqual(compile_example(step('gpx', 'summarize_gpx', tracks, **units)).arguments,
                         dict(paths=['day?.gpx', 'end.gpx'], **units))
        fit = dict(width=256, height=128)
        self.assertEqual(compile_example(step('vips', 'resize_image', FILE, OUT, fit=fit)).arguments,
                         dict(input_path='a.jpg', output_file='out.png', fit=fit))
        for bad in (step('gpx', 'summarize_gpx', tracks, distance_unit='miles'),
                    step('vips', 'resize_image', FILE, OUT, fit=dict(fit, width='20px')),
                    step('vips', 'resize_image', FILE, OUT, fit=dict(fit, path='../x')),
                    step('vips', 'thumbnail', dict(glob='*.jpg'), OUT, width=30),
                    step('vips', 'thumbnail', dict(path='*.jpg'), folder, width=30),
                    step('gpx', 'inspect_gpx', [dict(path='day[12].gpx')])):
            with self.assertRaises(ValueError):
                compile_example(bad)
        def defaults(server, tool):
            return contract._rows()[server, tool]['inputs']['defaults']

        self.assertEqual(defaults('ffmpeg', 'convert_video')['profile'], 'mp4_playback')
        self.assertEqual(defaults('vips', 'create_contact_sheet')['order'], 'path')
        self.assertTrue(defaults('vips', 'review_images')['dry_run'])
        self.assertFalse(defaults('vips', 'prepare_image_batch')['dry_run'])
        self.assertTrue(defaults('file_metadata', 'preserve_metadata')['preview'])

    def test_inline_and_option_paths(self):
        def doc(value, **options):
            return step('pandoc', 'pandoc_convert', value, to='docx', source_format='markdown', **options)

        flags = ['--standalone', '--reference-doc=templates/base.docx']
        inline = doc(dict(text='../literal.md'), extra_args=flags)
        task = compile_example(inline)
        self.assertEqual(task.arguments, dict(source='../literal.md', source_is_file=False,
                                              source_format='markdown', to='docx', extra_args=flags))
        self.assertEqual(prepare(task)[2], ['templates/base.docx'])
        batch = doc(dict(glob='docs/*.md'), destination=dict(directory='out'))
        self.assertEqual(compile_example(batch).arguments,
                         dict(source='docs/*.md', source_is_file=True, source_format='markdown',
                              to='docx', output_file='out'))
        for bad in (doc('a.md'), doc(dict(path='a.md'), source_is_file=False),
                    doc(dict(path='a[12].md')), doc(dict(glob='docs/**'), destination=dict(directory='out')),
                    step('pandoc', 'pandoc_convert', dict(text='a.md'), to='html'),
                    step('pandoc', 'pandoc_convert', FILE, to='../writer.lua'),
                    *(doc(FILE, extra_args=args) for args in (
                        ['--reference-doc=../x.docx'], ['--reference-doc', '/tmp/x.docx'],
                        ['--reference-doc=NUL'], ['--reference-doc=a.docx', '--reference-doc=b.docx'],
                        ['-s', '--standalone'], ['--toc', '--table-of-contents'],
                        ['--output=../doc'], ['--filter=/tmp/filter']))):
            with self.assertRaises(ValueError):
                compile_example(bad)

    def test_privileged_options_and_nested_paths(self):
        for option in ('root', 'root_id', 'input_root', 'output_root', 'include_hidden',
                       'allow_appdata_write', 'allow_hydration', 'overwrite'):
            with self.subTest(option=option), self.assertRaises(ValueError):
                compile_example(step('vips', 'thumbnail', FILE, OUT, width=20, **{option: True}))
        for bad in (step('archive', 'inspect_archive', dict(ITEM, root='other')),
                    step('archive', 'create_zip', [dict(ITEM, member='dir/NUL')], OUT),
                    step('vips', 'compare_renderings', inputs=dict(pairs=[dict(PAIR, left=dict(
                        source_id='a', path='dir/COM1.jpg'))])),
                    step('file_metadata', 'copy_metadata', FILE, OUT, inputs=dict(donor=FILE),
                         fields=['title'], expected_destination_sha256='a' * 64),
                    step('vips', 'thumbnail', FILE, {'path': '.'}, width=32)):
            with self.assertRaises(ValueError):
                compile_example(bad)


class References(unittest.TestCase):
    def test_nested_file_reference_keeps_identity_until_receipt_check(self):
        image = compile_example(dict(step('vips', 'thumbnail', FILE, OUT, width=64), id='image'))
        ref = {'$file': 'image', 'path': 'out.png'}
        pair = {key: dict(ref, source_id=key) for key in ('left', 'right')}
        data = step('vips', 'compare_renderings', inputs=dict(pairs=[pair]))
        task = compile_example(data, image)
        self.assertEqual(task.arguments['pairs'][0]['left'], dict(source_id='left', path=ref))
        self.assertEqual(prepare(task)[1:], (['image'], [], True))
        with self.assertRaisesRegex(ValueError, 'unverified_file'):
            prepare(task, {'image': {'files': []}})
        resolved = prepare(task, {'image': {'files': ['out.png']}})[0]
        self.assertEqual(resolved['pairs'][0]['left'], dict(source_id='left', path='out.png'))
        item = step('archive', 'inspect_archive', dict(ref, id='a'))
        self.assertEqual(compile_example(item, image).arguments, dict(item=dict(id='a', path=ref)))
        with self.assertRaisesRegex(ValueError, 'dependency'):
            compile_example(item)
        mixed = step('file_metadata', 'verify_metadata_record', ref, inputs={'record': FILE})
        with self.assertRaisesRegex(ValueError, 'mixed_input_roots'):
            compile_example(mixed, image)

    def test_preview_requires_same_operation_inputs_and_destination(self):
        def preview(tool='set_author', author='A', dest=OUT, **options):
            return step('file_metadata', tool, FILE, dest, author=author, **options)

        plan = compile_example(dict(preview(), id='plan'))
        apply = preview(preview=False, expected_preview=REF)
        task = compile_example(apply, plan)
        self.assertEqual(task.arguments['expected_preview'], REF)
        self.assertEqual(prepare(task, {'plan': {'result': {'preview_token': 'a' * 64}}})[0]['expected_preview'],
                         'a' * 64)
        for other in (dict(preview(author='B'), id='plan'),
                      dict(preview(dest=dict(path='other.jpg')), id='plan'),
                      dict(step('file_metadata', 'set_description', FILE, OUT, description='A'), id='plan')):
            with self.assertRaisesRegex(ValueError, 'wrong_producer'):
                compile_example(apply, compile_example(other))
        for bad in (preview(preview=False), preview(expected_preview=REF),
                    preview(preview=False, expected_preview='a' * 64),
                    dict(id='apply', server=task.server, tool=task.tool,
                         arguments=dict(task.arguments, expected_preview='a' * 64))):
            with self.assertRaises(ValueError):
                compile_example(bad, plan)

    def test_archive_approval_binds_selection_and_plan(self):
        items = [ITEM]
        plan = compile_example(dict(step('archive', 'plan_extraction', items, limit=10), id='plan'))
        apply = step('archive', 'extract', items, token=REF, limit=20)
        self.assertEqual(compile_example(apply, plan).arguments['token'], REF)
        cache = compile_example(dict(step('archive', 'cache_extraction_plan', items), id='cache'))
        job = step('archive', 'run_extraction_job', items, action='verify',
                   plan_id={'$result': 'cache'}, token=REF)
        for bad in (job, step('archive', 'extract', items, routes=True, token=REF),
                    step('archive', 'extract', items, selected=['a' * 64], token=REF),
                    step('archive', 'extract', [dict(ITEM, id='b')], token=REF),
                    step('archive', 'verify_extraction', items, token={'$result': 'cache'}),
                    step('archive', 'create_zip', [dict(ITEM, member='in.zip')], OUT, token=REF)):
            with self.assertRaisesRegex(ValueError, 'wrong_producer'):
                compile_example(bad, plan, cache)
        with self.assertRaises(ValueError):
            compile_example(step('archive', 'extract', items, token='a' * 64))
        with self.assertRaisesRegex(ValueError, 'invalid_result_reference'):
            compile_example(step('archive', 'inspect_manifest', items, previous={'token': REF}), plan)
        files = [dict(ITEM, member='in.zip')]
        pack = compile_example(dict(step('archive', 'create_zip', files, OUT), id='plan'))
        self.assertEqual(prepare(compile_example(step('archive', 'create_zip', files, OUT, token=REF),
                                                 pack))[1], ['plan'])

    def test_page_and_source_references(self):
        source = dict(path='mail.mbox')
        page = compile_example(dict(step('mbox', 'inspect_mbox', source, max_messages=20), id='plan'))
        next_page = step('mbox', 'inspect_mbox', source, max_messages=20, cursor=REF)
        self.assertEqual(compile_example(next_page, page).arguments['cursor'], REF)
        export = step('mbox', 'export_eml', source, dict(path='out.eml'), offset=0, source_id=REF)
        self.assertEqual(compile_example(export, page).arguments['source_id'], REF)
        for bad in (step('mbox', 'export_attachment', source, OUT, source_id=REF, index=0),
                    step('mbox', 'inspect_mbox', source, max_messages=10, cursor=REF),
                    step('mbox', 'inspect_mbox', dict(path='other.mbox'), max_messages=20, cursor=REF)):
            with self.assertRaisesRegex(ValueError, 'wrong_producer'):
                compile_example(bad, page)
        members = compile_example(dict(step('archive', 'list_members', [ITEM]), id='plan'))
        next_page = step('archive', 'list_members', [ITEM], start=REF, inventory_digest=REF)
        self.assertEqual(prepare(compile_example(next_page, members))[1], ['plan'])


if __name__ == '__main__':
    unittest.main()
