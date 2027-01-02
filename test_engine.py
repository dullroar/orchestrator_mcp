"""Synthetic policy, binding, receipt, cancellation and restart regressions."""
import asyncio
import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import patch

import engine
from bindings import compile_steps, expand, manifest, prepare
from runtime import (ALLOWED, REGISTRY, Host, Rejected, Task, Workflow, fleet_summary, public,
                     read, safe_error, state_root, write)


def operation(**args):
    return Task(id='one', server='file_metadata', tool='inspect_file', arguments=args)


class Validation(TestCase):
    def test_status_replacement_uses_host_without_replaying_on_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            status = Path(tmp) / 'status'
            with patch.object(Host, 'replace_state', side_effect=os.replace, create=True) as replace:
                write(status, dict(status='running'))
                replace.assert_called_once()
                self.assertEqual(replace.call_args.args[1], status)
            with patch.object(Host, 'replace_state', side_effect=PermissionError, create=True) as blocked:
                with self.assertRaises(PermissionError):
                    write(status, dict(status='verified'))
                blocked.assert_called_once()
                self.assertEqual(read(status), dict(status='running'))
            with patch('runtime.Host', object):
                write(status, dict(status='cancelled'))
                self.assertEqual(read(status), dict(status='cancelled'))

    def test_fleet_requires_exact_names(self):
        peers = {public(name): dict(available=sorted(tools), host_enabled=sorted(tools),
                                    server_missing=[], unclassified=[]) for name, tools in ALLOWED.items()}
        live = fleet_summary(peers)
        self.assertTrue(live['in_sync'])
        self.assertEqual([live[k] for k in ('available', 'registered', 'enabled')], [len(REGISTRY)] * 3)
        peer = peers['file_metadata']
        peer['available'][0] = peer['host_enabled'][0] = 'other'
        self.assertFalse(fleet_summary(peers)['in_sync'])
        peers['file_metadata'] = dict(error='offline', host_enabled=[])
        self.assertFalse(fleet_summary(peers)['in_sync'])

    def test_private_metadata_bindings(self):
        for tool, effect in [('inventory_suffixes', 'read'), ('preserve_metadata', 'preview'),
                             ('verify_metadata_record', 'read')]:
            policy = REGISTRY['metadata', tool]
            self.assertTrue(policy.private)
            self.assertEqual(policy.effect, effect)
            self.assertEqual(policy.retryable, effect == 'read')
        task = Task(id='check', server='file_metadata', tool='verify_metadata_record',
                    arguments=dict(source='a.png', record='proof.metadata.json'))
        self.assertEqual(prepare(task)[2], ['a.png', 'proof.metadata.json'])
        task.arguments['record'] = '../proof.metadata.json'
        with self.assertRaises(Rejected):
            prepare(task)
        task.arguments['record'] = {'$file': 'save', 'path': 'proof.metadata.json'}
        with self.assertRaisesRegex(Rejected, 'mixed_input_roots'):
            prepare(task)
        task.arguments['source'] = {'$file': 'image', 'path': 'a.png'}
        with self.assertRaisesRegex(Rejected, 'unverified_file'):
            prepare(task, {'image': {'files': ['a.png']}, 'save': {'files': []}})
        self.assertEqual(prepare(task)[1:], (['image', 'save'], [], True))

    def test_closed_operations_and_names(self):
        with self.assertRaisesRegex(Rejected, 'unapproved_tool'):
            prepare(Task(id='x', server='orchestrator', tool='run_workflow'))
        for path in ['../x', '/tmp/x', 'a/../b', 'c:relative', 'a\\b', '~/x', '//share/x', 'NUL']:
            with self.subTest(path=path), self.assertRaises(Rejected):
                prepare(operation(path=path))
        for extra in [{'input_root': '.'}, {'root_id': 'alternate'}, {'allow_hydration': True},
                      {'overwrite': True}, {'extra_args': ['--reference-doc=../name']}]:
            with self.subTest(extra=extra), self.assertRaises(Rejected):
                prepare(operation(**extra))

    def test_reference_and_parameter_validation(self):
        template = Workflow(steps=[operation(path={'$param': 'doc'})])
        item = expand(template, {'doc': 'safe.txt'}).steps[0]
        self.assertEqual(prepare(item)[2], ['safe.txt'])
        with self.assertRaisesRegex(Rejected, 'missing_parameter'):
            expand(template, {})
        with self.assertRaisesRegex(Rejected, 'unused_parameter'):
            expand(template, {'doc': 'one', 'extra': 1})
        with self.assertRaisesRegex(Rejected, 'invalid_result_reference'):
            prepare(operation(path={'$result': 'evil'}))
        ref = operation(path={'$file': 'doc', 'path': 'file.txt'})
        with self.assertRaisesRegex(Rejected, 'dependency'):
            compile_steps({}, Workflow(steps=[ref]))
        with self.assertRaisesRegex(Rejected, 'unverified_file'):
            prepare(ref, {'doc': {'files': []}})
        with self.assertRaisesRegex(Rejected, 'mixed_input_roots'):
            prepare(operation(path=[ref.arguments['path'], 'loose.txt']))

    def test_error_privacy(self):
        self.assertEqual(safe_error(ExceptionGroup('private', [Rejected('changed')])), 'changed')
        self.assertNotIn('private', safe_error(OSError('private')))


class Jobs(IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name).resolve()
        self.src = self.base / 'source'
        self.dst = self.base / 'out'
        self.src.mkdir()
        self.dst.mkdir()
        self.item = self.src / 'tiny.txt'
        self.item.write_text('original')
        self.enterContext(patch.dict(os.environ, ORCHESTRATOR_STATE=str(self.base / 'local')))
        self.enterContext(patch('engine.connect', self.fake))
        self.calls = []
        self.revision = '1'
        self.flow = Workflow(steps=[
            operation(path='tiny.txt'),
            Task(id='two', server='vips', tool='split_channels', depends=['one'],
                 arguments=dict(input_path='tiny.txt', output_directory='.'))])

    @asynccontextmanager
    async def fake(self, names, cwd):
        info = NS(protocol_version='p', server_info=NS(version=self.revision))
        data = {}
        for name in names:
            tools = {}
            for tool in ['list_roots', 'capabilities', 'inspect_file', 'split_channels']:
                props = {key: {'type': 'string'} for key in
                         ['path','input_path','input_root','output_root','output_directory']}
                tools[tool] = NS(input_schema=dict(type='object', properties=props), output_schema=None)
            data[name] = NS(call_tool=self.dispatch), tools, info
        yield data

    async def dispatch(self, name, args):
        if name == 'list_roots':
            data = dict(input_roots=[str(self.base)], output_roots=[str(self.dst)])
        elif name == 'capabilities':
            data = dict(limits={'files': 32}, date_records=10)
        else:
            self.calls.append(name)
            self.assertEqual(Path(args['input_root']), self.src)
            dest = Path(args['output_root'])
            self.assertEqual(dest.parent, self.dst)
            if name == 'split_channels':
                (dest / 'r.png').write_bytes(b'red')
                (dest / 'b.png').write_bytes(b'blue')
            data = {'private': 'sample'}
        return NS(structured_content=data, is_error=False)

    async def plan(self):
        data = await engine.plan_job(self.flow, str(self.src), str(self.dst))
        self.assertFalse(list(self.dst.iterdir()))
        return data['job_id'], data['token']

    async def finish(self):
        await asyncio.gather(*list(engine._active))

    async def test_dispatch_every_registered_pair(self):
        # Exercise the workflow and host dispatch paths without invoking real peer writes.
        seen = []
        info = NS(protocol_version='p', server_info=NS(version='1'))
        desc = NS(input_schema=dict(type='object', properties={}), output_schema=None)

        def session(server):
            async def call(tool, args):
                seen.append((server, tool))
                return NS(structured_content={'status': 'ok'}, is_error=False)
            return NS(call_tool=call)

        clients = {s: (session(s), dict.fromkeys(names, desc), info) for s, names in ALLOWED.items()}
        pairs = sorted(REGISTRY)
        flow = Workflow(steps=[Task(id=f't{i}', server=public(s), tool=t)
                               for i, (s, t) in enumerate(pairs)])
        job = state_root()
        roots = dict(state=job, source=self.src, output=self.dst)
        host = Host(clients, roots, {}, job / 'receipts')
        compiled = compile_steps(clients, flow)
        handlers = {task.id: engine.binding(task, job, self.dst) for task in flow.steps}
        report = await host.run(manifest(host, compiled), handlers)
        self.assertEqual(seen, pairs)
        self.assertEqual(report, {t.id: 'verified' for t in flow.steps})
        host.verify()

    async def test_approval_lock_output_and_private_results(self):
        job_id, token = await self.plan()
        with self.assertRaisesRegex(Rejected, 'approval_required'):
            engine.start(job_id, 'a'*64, 'run')
        engine.start(job_id, token, 'run')
        with self.assertRaisesRegex(Rejected, 'job_busy'):
            engine.start(job_id, token, 'run')
        await self.finish()
        report = engine.status(job_id)
        self.assertEqual(report['status'], 'verified', report)
        self.assertNotIn('sample', str(report))
        details = engine.status(job_id, 'two')
        self.assertEqual(details['file_count'], 2)
        self.assertEqual(details['result']['private'], 'sample')
        job = engine.root_for(job_id)
        await engine.run(job, engine.load(job), 'verify')
        (self.dst / details['outputs'][0]).write_text('changed')
        with self.assertRaisesRegex(Rejected, 'changed'):
            await engine.run(job, engine.load(job), 'verify')

    async def test_reject_stale_plan_and_inputs(self):
        job_id, token = await self.plan()
        self.revision = '2'
        engine.start(job_id, token, 'run')
        await self.finish()
        self.assertEqual(engine.status(job_id)['error'], 'fleet_changed')
        self.revision = '1'
        self.item.write_text('different bytes')
        engine.start(job_id, token, 'resume')
        await self.finish()
        self.assertEqual(engine.status(job_id)['error'], 'inputs_changed')
        self.assertFalse(self.calls)

    async def test_interruption_and_write_hold(self):
        job_id, token = await self.plan()
        job = engine.root_for(job_id)
        write(job / 'status', dict(status='running'))
        self.assertEqual(engine.status(job_id)['status'], 'interrupted')
        write(job / 'intent', dict(step='two'))
        with self.assertRaisesRegex(Rejected, 'uncertain_write'):
            engine.start(job_id, token, 'resume')

    async def test_cancel_then_reuse_verified_step(self):
        job_id, token = await self.plan()
        job = engine.root_for(job_id)
        original = self.dispatch

        async def stop(name, args):
            result = await original(name, args)
            if name == 'inspect_file':
                write(job / 'cancel', True)
            return result

        with patch.object(self, 'dispatch', side_effect=stop):
            engine.start(job_id, token, 'run')
            await self.finish()
        self.assertEqual(engine.status(job_id)['status'], 'cancelled')
        engine.start(job_id, token, 'resume')
        await self.finish()
        self.assertEqual(engine.status(job_id)['status'], 'verified')
        self.assertEqual(self.calls, ['inspect_file', 'split_channels'])

    async def test_no_source_output_or_state_overlap(self):
        with self.assertRaisesRegex(Rejected, 'overlap'):
            await engine.plan_job(self.flow, str(self.src), str(self.src))
        with self.assertRaisesRegex(Rejected, 'overlap'):
            await engine.plan_job(self.flow, str(self.src), str(state_root()))

    async def test_invalid_schema_and_retries(self):
        for t, error in [(operation(unknown=1), 'unexpected_input'),
                         (operation(path=5), 'relative_path_required'),
                         (self.flow.steps[1].model_copy(update={'depends': [], 'retries': 1}),
                          'non_idempotent')]:
            with self.subTest(error=error), self.assertRaisesRegex(Rejected, error):
                async with self.fake({'metadata', 'vips'}, self.base) as clients:
                    compile_steps(clients, Workflow(steps=[t]))
