"""S2 through S5. Exercise approved workflows with synthetic inputs."""
import asyncio
import hashlib
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import asynccontextmanager
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import runtime
import engine
import server
import suite_contract as contract
from bindings import compile_workflow, expand
from host import Fleet
from runtime import Task, Workflow, identity, read, write
from suite_advertise import REVIEWED_PROTOCOL
from suite_discovery import WORKFLOW_DIGESTS, export_descriptors
from test_suite_arguments import request, schema_for


BASE = Path(__file__).resolve().parent
SHA = 'a' * 64


def archive_python():
    # Use the same peer interpreter as production. CI installs both projects
    # in the test interpreter and has no sibling virtual environment.
    executable, _ = runtime.commands(runtime.REPOS, ['archive'])['archive']
    if 'ORCHESTRATOR_ARCHIVE_PYTHON' in os.environ or executable.is_file():
        return str(executable)
    return sys.executable


class Syntax(unittest.TestCase):
    def test_archive_interpreter_selection(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ):
            os.environ.pop('ORCHESTRATOR_ARCHIVE_PYTHON', None)
            with patch.object(runtime, 'REPOS', Path(tmp).resolve()):
                self.assertEqual(archive_python(), sys.executable)
                peer, _ = runtime.commands(runtime.REPOS, ['archive'])['archive']
                peer.parent.mkdir(parents=True)
                peer.touch()
                self.assertEqual(archive_python(), str(peer))
                override = str(peer.with_name('explicit'))
                os.environ['ORCHESTRATOR_ARCHIVE_PYTHON'] = override
                self.assertEqual(archive_python(), override)

    def test_cold_import(self):
        for order in ('suite_arguments, server', 'server, suite_arguments'):
            subprocess.run([sys.executable, '-c', f'import {order}'], cwd=BASE, check=True, timeout=30)

    def test_native_identity_and_template(self):
        data = dict(id='one', server='mbox', tool='capabilities')
        legacy = Workflow(steps=[data])
        self.assertEqual(legacy.model_dump(), dict(steps=[dict(data, arguments={}, depends=[], retries=0)]))
        for invalid in (dict(data, request=None), dict(data, request=request(), arguments={})):
            with self.assertRaises(ValueError):
                Workflow(steps=[invalid])
        template = Workflow(steps=[dict(data, tool='inspect_mbox', request=request({'$param': 'source'}))])
        flow = expand(template, dict(source=dict(path='mail.mbox')))
        self.assertEqual(flow.steps[0].request, request(dict(path='mail.mbox')))
        self.assertNotIn('arguments', flow.model_dump()['steps'][0])
        self.assertEqual(Workflow.model_validate(template.model_dump()), template)

    def test_only_reviewed_coordinator_digests_change(self):
        old = export_descriptors('orchestrator', legacy=True)
        current = export_descriptors('orchestrator')
        changes = {k: current[k]['schema_digest'] for k in old
                   if current[k]['schema_digest'] != old[k]['schema_digest']}
        self.assertEqual(changes, WORKFLOW_DIGESTS)
        self.assertEqual(set(changes), {'plan_workflow', 'save_workflow', 'validate_workflow', 'workflow_status'})
        self.assertIn('contract_version', [opt['field'] for opt in current['workflow_status']['options']])


class Workspace(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.base = Path(tmp).resolve()
        self.src, self.dst = self.base / 'source', self.base / 'output'
        self.src.mkdir()
        self.dst.mkdir()
        self.enterContext(patch.dict(os.environ, ORCHESTRATOR_STATE=str(self.base / 'state')))


class Wire(Workspace):
    @asynccontextmanager
    async def session(self):
        env = dict(ORCHESTRATOR_STATE=os.environ['ORCHESTRATOR_STATE'],
                   ORCHESTRATOR_REPOS=str(runtime.REPOS), ORCHESTRATOR_ARCHIVE_PYTHON=archive_python())
        command = StdioServerParameters(command=sys.executable, args=[str(BASE / 'server.py')],
                                        env=env, cwd=self.base)
        async with stdio_client(command) as streams, ClientSession(*streams) as client:
            info = await client.initialize()
            tools = (await client.list_tools()).tools

            async def call(name, /, **args):
                response = await client.call_tool(name, args)
                self.assertFalse(response.is_error, name)
                data = response.structured_content
                self.assertNotIn('error', data, name)
                return data

            page = await call('capabilities', contract_version=1)
            contract.validate('discovery', page)
            self.assertEqual(page['status'], 'ok')
            self.assertEqual({obj['tool']: obj['schema_digest'] for obj in page['operations']},
                             {t.name: identity([t.input_schema, t.output_schema, info.protocol_version])
                              for t in tools})
            yield call

    async def test_v1_restart_over_stdio(self):
        (self.src / 'doc.txt').write_text('example')
        item = dict(id='doc', path={'$param': 'file'}, member='doc.txt')
        target = dict(path='bundle.zip')
        steps = [dict(id='review', server='archive', tool='create_zip', request=request([item], target)),
                 dict(id='pack', server='archive', tool='create_zip',
                      request=request([item], target, token={'$result': 'review'})),
                 dict(id='check', server='archive', tool='inspect_archive',
                      request=request(dict(id='zip', path='bundle.zip', **{'$file': 'pack'})))]
        parameters = dict(file='doc.txt')
        async with asyncio.timeout(90):
            async with self.session() as call:
                spec = dict(workflow=dict(steps=steps), parameters=parameters)
                self.assertEqual((await call('validate_workflow', **spec))['status'], 'valid')
                saved = await call('save_workflow', name='sample', **spec)
                plan = await call('plan_workflow', workflow_id=saved['workflow_id'], parameters=parameters,
                                  source_root=str(self.src), output_root=str(self.dst))
                self.assertFalse(list(self.dst.iterdir()))
                ticket = dict(job_id=plan['job_id'], token=plan['token'])
                await call('run_workflow', **ticket)
                await call('cancel_workflow', job_id=plan['job_id'])
                self.assertEqual((await self.poll(call, plan))['status'], 'cancelled')
            async with self.session() as call:
                await call('resume_workflow', **ticket)
                self.assertEqual((await self.poll(call, plan))['status'], 'verified')
                job = dict(job_id=plan['job_id'])
                self.assertEqual((await call('verify_workflow', **job))['status'], 'verified')
                native = (await call('workflow_status', result_step='pack', **job))['result']
                summary = await call('workflow_status', contract_version=1, **job)
                self.assertNotIn(native['token'], str(summary))
                self.assertNotIn('bundle.zip', str(summary))
                self.assertEqual(summary['steps']['review']['summary']['status'], 'preview')
                view = (await call('workflow_status', result_step='pack', contract_version=1, **job))['result']
                self.assertEqual(view['details']['native'], native)
                self.assertEqual(view['artifacts'][0]['sha256'], native['sha256'])
                self.assertEqual(summary['steps']['pack']['summary'], engine.public_summary(view))

    async def poll(self, call, plan):
        while True:
            report = await call('workflow_status', job_id=plan['job_id'])
            if report['status'] not in ('starting', 'running'):
                return report
            await asyncio.sleep(.1)


class SyntheticFleet(Workspace):
    def use_tools(self, operations):
        self.clients = Fleet()
        self.enterContext(patch.dict(contract._operations()))
        for name, tool in operations:
            owner = runtime.public(name)
            info = NS(protocol_version=REVIEWED_PROTOCOL, server_info=NS(version='1'))
            tools = self.clients.setdefault(name, (NS(call_tool=self.call), {}, info))[1]
            for key in (tool, 'list_roots', 'capabilities'):
                schema = schema_for(owner, key) if key == tool else dict(type='object', properties={})
                tools[key] = NS(input_schema=schema, output_schema=None)
            self.clients.diagnostics[name] = dict(host_enabled=sorted(tools), revision='1',
                                                  revision_status='clean', entry_sha256=SHA,
                                                  contract_fingerprint=SHA)
            # Review the synthetic signatures once. The live check still
            # compares both schemas and the negotiated protocol on each run.
            op = contract.operation(owner, tool)
            op['schema_digest'] = runtime.contract(self.clients, name, tool)[1]
            contract._operations()[owner, tool] = op
        self.enterContext(patch('engine.connect', self.connect))

    @asynccontextmanager
    async def connect(self, names, job):
        yield self.clients


class Composition(SyntheticFleet):
    def setUp(self):
        super().setUp()
        self.calls = []
        self.permit = True
        self.partial = False
        self.large = False
        self.output_name = 'summary.csv'
        self.file = self.src / 'a.gpx'
        self.file.write_text('original')
        self.export = Task(id='export', server='gpx', tool='export_summary_csv',
                           request=request([dict(path='a.gpx')], dict(path=self.output_name)))
        self.inspect = Task(id='inspect', server='file_metadata', tool='inspect_file',
                            arguments=dict(path={'$file': 'export', 'path': self.output_name}))
        self.use_tools([('gpx', 'export_summary_csv'), ('metadata', 'inspect_file'),
                        ('mbox', 'inspect_mbox'), ('pandoc', 'pandoc_convert'),
                        ('metadata', 'verify_metadata_record'), ('metadata', 'preserve_metadata'),
                        ('ffmpeg', 'convert_video')])

    async def call(self, tool, args):
        if tool == 'list_roots':
            data = dict(input_roots=[str(self.base if self.permit else self.src)], output_roots=[str(self.dst)])
        elif tool == 'capabilities':
            data = dict(inputs=100, date_records=100)
        else:
            self.calls.append((tool, args))
            if tool == 'export_summary_csv':
                (Path(args['output_root']) / self.output_name).write_text('private')
                files = [dict(file='a.gpx', ok=True, rows=1)]
                if self.partial:
                    files.append(dict(file='b.gpx', ok=False, error='private'))
                data = dict(schema='gpx_mcp.v1', files=files, published=True,
                            output_path=str(Path(args['output_root']) / self.output_name),
                            rows=sum(row['rows'] for row in files if row['ok']),
                            columns=['file'], csv_schema='summary.v1')
            elif tool == 'inspect_file':
                data = dict(filesystem=dict(status='ok', path='private'), note='x' * (300000 if self.large else 1))
            elif tool == 'inspect_mbox':
                data = dict(source_id=SHA, messages=1, next_cursor=SHA + ':10')
            elif tool == 'verify_metadata_record':
                data = dict(status='ok', verified=True, source_sha256=runtime.digest(self.file),
                            record_sha256=SHA, coverage='private')
            elif tool == 'preserve_metadata':
                data = dict(source_sha256=runtime.digest(self.file), coverage='private')
                if args.get('preview', True):
                    data.update(status='preview', preview_token=SHA, record_sha256=hashlib.sha256(b'first').hexdigest())
                else:
                    self.assertEqual(args['expected_preview'], SHA)
                    path = Path(args['output_root']) / args['destination']
                    path.write_bytes(b'second')
                    data.update(status='ok', verified=True, record_sha256=runtime.digest(path))
            elif tool == 'pandoc_convert':
                data = dict(result='[a.md] → Written to private.html\n[b.md] → Error: private')
            else:
                self.fail(tool)
        return NS(structured_content=data, is_error=False)

    async def plan(self, *steps):
        flow = Workflow(steps=list(steps or (self.export, self.inspect)))
        result = await engine.plan_job(flow, str(self.src), str(self.dst))
        job = engine.root_for(result['job_id'])
        return job, engine.load(job, result['token'])

    async def test_handoff_approval_and_verified_receipt_reuse(self):
        job, plan = await self.plan()
        with self.assertRaisesRegex(ValueError, 'approval_required'):
            engine.start(job.name[4:], '0' * 64, 'run')
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'verified')
        self.assertEqual(self.calls[1][1]['input_root'], str(self.dst / job.name))
        self.assertEqual((await engine.run(job, plan, 'resume'))['status'], 'verified')
        receipts = engine.results(job)
        receipts['export']['key'] = '0' * 64
        write(job / 'receipts', receipts)
        for mode in ('resume', 'verify'):
            with self.assertRaisesRegex(ValueError, 'stale'):
                await engine.run(job, plan, mode)
        self.assertEqual(len(self.calls), 2)

    async def test_original_native_identity_and_private_limit(self):
        self.large = True
        task = Task(id='one', server='file_metadata', tool='inspect_file', arguments=dict(path='a.gpx'))
        job, plan = await self.plan(task)
        self.assertNotIn('mapping', plan)
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'verified')
        expected = identity(dict(version=1, workflow=identity(plan['workflow'])))
        self.assertEqual(engine.results(job)['one']['policy'], expected)
        public = engine.status(job.name[4:], contract_version=1)
        self.assertNotIn('private', str(public))
        for version in (None, 1):
            private = engine.status(job.name[4:], 'one', version)
            self.assertNotIn('result', private)
            self.assertEqual(Path(private['private_result_path']), job / 'result-one')

    async def test_legacy_partial_cannot_supply_a_file(self):
        self.partial = True
        export = Task(id='export', server='gpx', tool='export_summary_csv',
                      arguments=dict(paths=['a.gpx'], output_path='summary.csv'))
        job, plan = await self.plan(export, self.inspect)
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual(len(self.calls), 1)
        self.assertEqual(engine.status(job.name[4:], 'export', 1)['result']['status'], 'partial')

    async def test_v1_result_and_output_tampering_stop_resume(self):
        job, plan = await self.plan()
        await engine.run(job, plan, 'run')
        for path in (job / 'result-export', self.dst / job.name / 'summary.csv'):
            original = path.read_bytes()
            path.write_bytes(b'changed')
            for mode in ('resume', 'verify'):
                with self.assertRaisesRegex(ValueError, 'changed'):
                    await engine.run(job, plan, mode)
            path.write_bytes(original)
        self.assertEqual(len(self.calls), 2)

    async def test_changed_mapping_schema_policy_grant_source_and_plan(self):
        job, plan = await self.plan()
        tool = self.clients['gpx'][1][self.export.tool]
        with patch.object(tool, 'output_schema', {'type': 'object'}):
            with self.assertRaisesRegex(ValueError, 'contract_changed'):
                await engine.run(job, plan, 'run')
        op = contract._operations()['gpx', self.export.tool]
        for field, value, reason in [('meaning', 'other', 'mapping_changed'),
                                     ('effect', 'read', 'policy_changed')]:
            with patch.dict(op, {field: value}), self.assertRaisesRegex(ValueError, reason):
                await engine.run(job, plan, 'resume')
        self.permit = False
        with self.assertRaisesRegex(ValueError, 'handoff_not_granted'):
            await engine.run(job, plan, 'resume')
        self.permit = True
        self.file.write_text('changed')
        with self.assertRaisesRegex(ValueError, 'inputs_changed'):
            await engine.run(job, plan, 'verify')
        bundle = read(job / 'plan')
        bundle['plan']['workflow']['steps'][0]['request']['outputs']['destination']['path'] = 'new.csv'
        write(job / 'plan', bundle)
        with self.assertRaisesRegex(ValueError, 'changed_plan'):
            engine.load(job)
        self.assertFalse(self.calls)

    async def test_partial_item_has_no_handoff_or_write_retry(self):
        self.partial = True
        (self.src / 'b.gpx').write_text('second')
        self.export.request['inputs']['source'].append(dict(path='b.gpx'))
        job, plan = await self.plan()
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        job_id = job.name[4:]
        summary = await server.workflow_status(job_id, contract_version=1)
        self.assertNotIn('private', str(summary))
        row = summary['steps']['export']['summary']
        self.assertEqual((row['status'], row['item_count'], row['artifact_count']), ('partial', 2, 0))
        private = engine.status(job_id, 'export', 1)['result']
        self.assertEqual(engine.public_summary(private), row)
        self.assertEqual(private['details']['native'], read(job / 'result-export'))
        with self.assertRaisesRegex(ValueError, 'result_unavailable'):
            engine.status(job_id, 'export')
        with self.assertRaisesRegex(ValueError, 'uncertain_write'):
            engine.start(job_id, identity(plan), 'resume')
        self.assertEqual(len(self.calls), 1)

    async def test_wrong_file_and_false_record_proof(self):
        self.output_name = 'other.csv'
        job, plan = await self.plan()
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual(len(self.calls), 1)
        (self.src / 'proof.json').write_text('record')
        verify = Task(id='verify', server='file_metadata', tool='verify_metadata_record',
                      request=request(dict(path='a.gpx'), inputs=dict(record=dict(path='proof.json'))))
        job, plan = await self.plan(verify)
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual(engine.results(job)['verify']['status'], 'failed')
        self.assertEqual(engine.status(job.name[4:], 'verify', 1)['result']['errors'], ['verification_failed'])

    async def test_repeated_cursor_and_wrong_selection(self):
        (self.src / 'a.mbox').write_text('mail')
        page = Task(id='first', server='mbox', tool='inspect_mbox', request=request(dict(path='a.mbox')))
        more = Task(id='next', server='mbox', tool='inspect_mbox',
                    request=request(dict(path='a.mbox'), cursor={'$result': 'first'}))
        job, plan = await self.plan(page, more)
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual(self.calls[1][1]['cursor'], SHA + ':10')
        self.assertEqual(engine.status(job.name[4:], 'next', 1)['result']['errors'], ['cursor_loop'])
        more.request['inputs']['source']['path'] = 'b.mbox'
        with self.assertRaisesRegex(ValueError, 'wrong_producer'):
            await self.plan(page, more)

    async def test_apply_must_match_preview_record_even_when_output_digest_matches(self):
        source, dest = dict(path='a.gpx'), dict(path='example.metadata.json')
        review = Task(id='review', server='file_metadata', tool='preserve_metadata',
                      request=request(source, dest))
        apply = Task(id='apply', server='file_metadata', tool='preserve_metadata',
                     request=request(source, dest, preview=False, expected_preview={'$result': 'review'}))
        job, plan = await self.plan(review, apply)
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual(engine.status(job.name[4:], 'apply', 1)['result']['errors'], ['verification_failed'])
        apply.request['outputs']['destination'] = dict(path='other.metadata.json')
        with self.assertRaisesRegex(ValueError, 'wrong_producer'):
            await self.plan(review, apply)

    async def test_pandoc_host_rejects_mixed_lines_before_storage(self):
        for name in ('a.md', 'b.md'):
            (self.src / name).write_text('text')
        task = Task(id='convert', server='pandoc', tool='pandoc_convert',
                    request=request(dict(glob='*.md'), dict(directory='pages'), to='html'))
        job, plan = await self.plan(task)
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertFalse((job / 'result-convert').exists())
        self.assertEqual(engine.results(job)['convert']['outputs'], [])
        self.assertNotIn('private', str(engine.status(job.name[4:], contract_version=1)))
        self.assertEqual(len(self.calls), 1)
        with self.assertRaisesRegex(ValueError, 'uncertain_write'):
            engine.start(job.name[4:], identity(plan), 'resume')

    async def test_producer_grant_revoked_after_export(self):
        async def revoke(tool, args):
            reply = await self.call(tool, args)
            if tool == 'list_roots' and self.calls:
                reply.structured_content['output_roots'] = []
            return reply

        self.clients['gpx'][0].call_tool = revoke
        job, plan = await self.plan()
        self.assertEqual((await engine.run(job, plan, 'run'))['status'], 'failed')
        self.assertEqual([t for t, _ in self.calls], ['export_summary_csv'])
        self.assertFalse(engine.results(job)['inspect']['outputs'])

    async def test_expanded_count_and_selected_profile(self):
        for i in range(17):
            (self.src / f'{i}.mov').write_text('clip')
        task = Task(id='video', server='ffmpeg', tool='convert_video',
                    request=request(dict(glob='*.mov'), dict(directory='out'), profile='mp4_hevc'))
        with self.assertRaisesRegex(ValueError, 'selection_limit'):
            await self.plan(task)
        native, _, policy = compile_workflow(self.clients, Workflow(steps=[task]))
        self.assertEqual(native['video'].arguments['profile'], 'mp4_hevc')
        task.request['options']['profile'] = 'mp4_playback'
        self.assertNotEqual(policy['mapping'], compile_workflow(self.clients, Workflow(steps=[task]))[2]['mapping'])
