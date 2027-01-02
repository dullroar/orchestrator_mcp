"""S3 and S5. Pin directory inputs under the same grants as the peer."""
from types import SimpleNamespace as NS
from unittest.mock import patch

import bindings
import engine
from runtime import Task, Workflow, fs
from test_suite_arguments import request
from test_suite_workflow import SyntheticFleet


class Selection(SyntheticFleet):
    def setUp(self):
        super().setUp()
        self.use_tools([('vips', 'prepare_image_batch'), ('archive', 'inventory'),
                        ('metadata', 'inventory_suffixes'), ('metadata', 'largest_files'),
                        ('metadata', 'audit_metadata'), ('metadata', 'find_missing_metadata'),
                        ('metadata', 'inventory_document_metadata'), ('metadata', 'export_metadata_csv'),
                        ('vips', 'get_info')])
        self.folder = self.src / 'images'
        self.folder.mkdir()
        self.first = self.folder / 'a.JPG'
        self.first.write_bytes(b'bad image')
        self.second = self.folder / 'b.data'
        self.second.write_bytes(b'RIFF1234WEBP')
        self.batch = Task(id='batch', server='vips', tool='prepare_image_batch',
                          request=request(dict(directory='images'), dict(directory='copies'),
                                          recipe=dict(output_format='png'), dry_run=True))
        self.calls = []
        self.limit = 32
        self.aliases = ['default']
        self.change_during_call = False
        self.reported = [self.first, self.second]

    async def call(self, tool, args):
        if tool == 'list_roots':
            data = dict(input_roots=[str(self.src)], output_roots=[str(self.dst)])
        elif tool == 'capabilities':
            data = dict(limits=dict(files=self.limit), inputs=100, date_records=10,
                        input_roots=self.aliases)
        elif tool == 'prepare_image_batch':
            self.calls.append(args)
            if self.change_during_call:
                (self.folder / 'late.png').write_bytes(b'new')
            data = dict(status='ok', dry_run=True, results=[
                dict(status='ok', input_path='images/' + path.name, output_file='copies/' + path.stem + '.png',
                     width=1, height=1) for path in self.reported])
        elif tool == 'find_missing_metadata':
            self.calls.append(args)
            paths = [path.relative_to(self.src).as_posix() for path in self.reported]
            data = dict(status='ok', visited=len(paths), limits=[], unprocessed=[],
                        files=[dict(path=path, status='missing', present=False) for path in paths],
                        paths_by_status=dict(missing=paths))
        elif tool == 'export_metadata_csv':
            data = dict(status='preview', preview_token='a' * 64, destination=args['destination'],
                        file_count=len(self.reported), bytes=100)
        else:
            self.fail(tool)
        return NS(structured_content=data, is_error=False)

    async def plan(self, task, count=None):
        result = await engine.plan_job(Workflow(steps=[task]), str(self.src), str(self.dst))
        if count is not None:
            self.assertEqual(result['inputs'], count)
        job = engine.root_for(result['job_id'])
        return job, engine.load(job, result['token'])

    async def test_approved_membership_and_bytes_at_all_boundaries(self):
        ready = await self.plan(self.batch, 2)
        finished = await self.plan(self.batch, 2)
        self.assertEqual((await engine.run(*finished, 'run'))['status'], 'verified')
        for change in ('edit', 'add', 'remove'):
            file = self.folder / 'c.png' if change == 'add' else self.second
            if change == 'remove':
                file.unlink()
            else:
                file.write_bytes(b'RIFF5678WEBP')
            for mode in ('run', 'resume', 'verify'):
                with self.subTest(change=change, mode=mode), self.assertRaisesRegex(ValueError, 'inputs_changed'):
                    await engine.run(*(ready if mode == 'run' else finished), mode)
            if change == 'add':
                file.unlink()
            else:
                file.write_bytes(b'RIFF1234WEBP')
        self.assertEqual(len(self.calls), 1)
        self.assertFalse((self.dst / ready[0].name).exists())

    async def test_only_direct_eligible_files_are_pinned(self):
        child = self.folder / 'nested'
        child.mkdir()
        hidden = self.folder / '.private.jpg'
        hidden.write_bytes(b'hidden')
        other = self.folder / 'notes.txt'
        other.write_bytes(b'text')
        with patch('bindings.artifact', wraps=bindings.artifact) as pin:
            planned = await self.plan(self.batch, 2)
            self.assertEqual([call.args[2] for call in pin.call_args_list], ['images/a.JPG', 'images/b.data'])
        for path in (other, hidden, child / 'extra.jpg', self.src / 'outside.jpg'):
            path.write_bytes(b'changed')
        for mode in ('run', 'resume', 'verify'):
            self.assertEqual((await engine.run(*planned, mode))['status'], 'verified')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(self.calls[0]['input_root'], str(self.src))
        self.assertEqual(self.calls[0]['input_directory'], 'images')
        other.write_bytes(b'GIF89a')
        with self.assertRaisesRegex(ValueError, 'inputs_changed'):
            await engine.run(*planned, 'verify')

    async def test_change_during_scan_has_no_verified_receipt(self):
        self.change_during_call = True
        job, plan = await self.plan(self.batch)
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual(engine.results(job)['batch']['outputs'], [])

    async def test_peer_cannot_substitute_a_different_file(self):
        job, plan = await self.plan(self.batch)
        self.reported[0] = self.folder / 'swapped.png'
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual(engine.results(job)['batch']['outputs'], [])

    async def test_batch_ceiling_and_live_grant_before_hashing(self):
        self.limit = 1
        with patch('bindings.artifact') as pin, self.assertRaisesRegex(ValueError, 'selection_limit'):
            await self.plan(self.batch)
        pin.assert_not_called()
        self.limit = 64
        for index in range(30):
            (self.folder / f'{index}.png').write_bytes(b'image')
        await self.plan(self.batch, 32)
        (self.folder / 'more.bmp').write_bytes(b'image')
        with self.assertRaisesRegex(ValueError, 'selection_limit'):
            await self.plan(self.batch)

    async def test_links_hidden_directories_and_offline_files(self):
        outside = self.src / 'outside'
        outside.mkdir()
        target = outside / 'target.png'
        target.write_bytes(b'private')
        for path in (target, outside):
            link = self.folder / 'redirect'
            link.symlink_to(path, target_is_directory=path.is_dir())
            with self.assertRaisesRegex(ValueError, 'link'):
                await self.plan(self.batch)
            link.unlink()
        original = fs.check

        def offline(path, **options):
            if path == self.second:
                self.assertTrue(options['discover'])
                raise fs.Denied('hydration_required')
            return original(path, **options)

        with patch.object(fs, 'check', offline), self.assertRaisesRegex(ValueError, 'hydration_required'):
            await self.plan(self.batch)
        (self.src / '.hidden').mkdir()
        self.batch.request['inputs']['source']['directory'] = '.hidden'
        with self.assertRaisesRegex(ValueError, 'hidden'):
            await self.plan(self.batch)

    async def test_bounded_metadata_depth_files_and_entries(self):
        self.reported[1] = self.second.rename(self.folder / 'b.webp')
        child = self.folder / 'nested'
        grandchild = child / 'more'
        grandchild.mkdir(parents=True)
        (child / 'c.jpg').write_bytes(b'third')
        (grandchild / 'd.jpg').write_bytes(b'fourth')
        task = Task(id='scan', server='file_metadata', tool='find_missing_metadata',
                    request=request(dict(directory='images')))
        planned = await self.plan(task, 2)
        self.assertEqual((await engine.run(*planned, 'run'))['status'], 'verified')
        for depth in (1, 2):
            task.request['options']['depth'] = depth
            await self.plan(task, 2 + depth)
        csv = Task(id='csv', server='file_metadata', tool='export_metadata_csv',
                   request=request(dict(directory='images'), dict(path='report.csv'), depth=1))
        self.reported.append(child / 'c.jpg')
        preview = await self.plan(csv, 3)
        self.assertEqual((await engine.run(*preview, 'run'))['status'], 'verified')
        (grandchild / 'd.jpg').write_bytes(b'outside depth')
        self.assertEqual((await engine.run(*preview, 'verify'))['status'], 'verified')
        (child / 'c.jpg').write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'inputs_changed'):
            await engine.run(*preview, 'verify')
        task.request['options']['depth'] = 3
        with self.assertRaisesRegex(ValueError, 'depth_limit'):
            await self.plan(task)
        task.request['options']['depth'] = 0
        self.aliases.append('private')
        with self.assertRaisesRegex(ValueError, 'unbound_metadata_aliases'):
            await self.plan(task)
        self.aliases.pop()
        for index in range(99):
            (self.folder / f'{index}.jpg').touch()
        with self.assertRaisesRegex(ValueError, 'selection_limit'):
            await self.plan(task)
        for index in range(501):
            (grandchild / f'.{index}').touch()
        task.request['inputs']['source']['directory'] = 'images/nested/more'
        with self.assertRaisesRegex(ValueError, 'directory_limit'):
            await self.plan(task)

    async def test_document_format_and_size_limits_before_hashing(self):
        docs = self.src / 'docs'
        docs.mkdir()
        task = Task(id='docs', server='file_metadata', tool='inventory_document_metadata',
                    request=request(dict(directory='docs')))
        with self.assertRaisesRegex(ValueError, 'no_matches'):
            await self.plan(task)
        page = docs / 'index.HTML'
        page.write_bytes(b'example')
        await self.plan(task, 1)
        with page.open('wb') as stream:
            stream.truncate(2 * 1024**2 + 1)
        with self.assertRaisesRegex(ValueError, 'file_limit'):
            await self.plan(task)
        page.rename(docs / 'unknown.bin')
        with self.assertRaisesRegex(ValueError, 'unsupported_document'):
            await self.plan(task)

    async def test_stat_only_and_paged_requests_never_get_approval(self):
        for server, tool in [('archive', 'inventory'), ('file_metadata', 'inventory_suffixes'),
                             ('file_metadata', 'largest_files'), ('file_metadata', 'audit_metadata')]:
            task = Task(id='scan', server=server, tool=tool, request=request(dict(directory='images')))
            with self.subTest(tool=tool), self.assertRaisesRegex(ValueError, 'unsupported_directory_selection'):
                await self.plan(task)
            native = Task(id='scan', server=server, tool=tool, arguments=dict(directory='images'))
            await self.plan(native, 0)
        with self.assertRaisesRegex(ValueError, 'unsupported_directory_selection'):
            await self.plan(Task(id='scan', server='archive', tool='inventory', request=request()))

    async def test_file_and_glob_cannot_select_a_directory(self):
        for source in (dict(path='images'), dict(glob='ima*')):
            task = Task(id='file', server='vips', tool='get_info', request=request(source))
            with self.assertRaisesRegex(ValueError, 'file_required'):
                await self.plan(task)
        self.batch.request['inputs']['source']['directory'] = 'images/a.JPG'
        with self.assertRaisesRegex(ValueError, 'directory_required'):
            await self.plan(self.batch)
