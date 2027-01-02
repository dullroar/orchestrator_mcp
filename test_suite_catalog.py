"""Test discovery with synthetic sessions. Never start a server or call a tool."""
import json
import unittest
from contextlib import asynccontextmanager, nullcontext
from types import SimpleNamespace as NS
from unittest.mock import patch

import suite_catalog as catalog
from host import Fleet, _diagnostics, _tools
from runtime import REGISTRY as installed, internal, public


REVISION = 'a' * 40
ORIGINAL = catalog.indexed(json.loads(catalog.BASELINE.read_bytes()))
REGISTRY = {(internal(s), t): installed[internal(s), t] for s, t in ORIGINAL if s != 'orchestrator'}
ALLOWED = {name: {t for s, t in REGISTRY if s == name} for name, _ in REGISTRY}


class Session:
    def __init__(self, names):
        self.tools = [NS(name=name, description='private detail', input_schema={'type': 'object'},
                         output_schema=None) for name in sorted(names)]
        self.requests = []
        self.failure = None

    async def initialize(self):
        return NS(server_info=NS(version='1.0'), protocol_version='test')

    async def list_tools(self, params=None):
        cursor = params.cursor if params else None
        self.requests.append(cursor)
        if cursor is None:
            return NS(tools=self.tools[:1], next_cursor='next' if len(self.tools) > 1 else None)
        if self.failure:
            raise self.failure
        return NS(tools=self.tools[1:], next_cursor=None)

    async def call_tool(self, *args, **kwargs):
        raise AssertionError('unexpected dispatch')


class Discovery(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        # Run the original pagination, drift and disabled tests on the original host.
        self.enterContext(patch('host.ALLOWED', ALLOWED))
        self.enterContext(patch.object(catalog, 'ALLOWED', ALLOWED))
        self.enterContext(patch.object(catalog, 'REGISTRY', REGISTRY))
        self.peers = {name: Session(tools) for name, tools in ALLOWED.items()}
        self.workflow = Session(catalog.READS | catalog.WRITES)
        self.dirty = set()
        self.disabled = set()

    @asynccontextmanager
    async def connect(self, names, cwd):
        name, = names
        session = self.peers[name]
        if session is None:
            raise ConnectionError('private detail')
        tools = await _tools(session)
        info = await session.initialize()
        clients = Fleet()
        clients[name] = session, tools, info
        status = 'dirty' if name in self.dirty else 'clean'
        diag = _diagnostics(name, tools, info, dict(revision=REVISION, revision_status=status), None)
        if name in self.disabled:
            diag['host_enabled'] = []
        clients.diagnostics[name] = diag
        yield clients

    async def collect(self):
        with (patch.object(catalog, 'connect', self.connect),
              patch.object(catalog, 'checkout', return_value=(REVISION, 'clean')),
              patch.object(catalog, 'stdio_client', return_value=nullcontext(())),
              patch.object(catalog, 'ClientSession', return_value=nullcontext(self.workflow))):
            return await catalog.collect(catalog.ROOT)

    async def test_paged_repeatable_snapshot(self):
        result = await self.collect()
        self.assertEqual(catalog.compare(*result), dict(advertised=126, registered=126, enabled=126,
                                                       workflows=11, client='unknown', problems={}))
        for session in [*self.peers.values(), self.workflow]:
            self.assertEqual(session.requests, [None, 'next'])
            session.tools.reverse()
        first = catalog.encode(result[0])
        self.assertNotIn(b'private detail', first)
        self.assertEqual(first, catalog.encode((await self.collect())[0]))

    async def test_equal_count_swap_and_unclassified_write(self):
        before = (await self.collect())[0]
        item = next(t for t in self.peers['metadata'].tools if t.name == 'inspect_file')
        item.name = 'publish_file'
        item.input_schema['properties'] = {'destination': {'type': 'string'}}
        report = catalog.compare(*await self.collect(), baseline=before)
        self.assertEqual(report['advertised'], report['registered'])
        self.assertEqual(report['enabled'], 125)
        for label in ('missing', 'removed'):
            self.assertEqual(report['problems'][label], ['file_metadata.inspect_file'])
        for label in ('added', 'unclassified', 'unexpected'):
            self.assertEqual(report['problems'][label], ['file_metadata.publish_file'])
        self.assertNotIn(('metadata', 'publish_file'), REGISTRY)

    async def test_same_version_schema_drift_even_when_field_types_match(self):
        before = (await self.collect())[0]
        item = self.peers['gpx'].tools[0]
        item.input_schema['additionalProperties'] = False
        self.workflow.tools[0].output_schema = {'type': 'object'}
        problems = catalog.compare(*await self.collect(), baseline=before)['problems']
        self.assertEqual(problems['schema_digest_changed'],
                         ['gpx.' + item.name, 'orchestrator.' + self.workflow.tools[0].name])
        self.assertNotIn('inputs_changed', problems)
        self.assertNotIn('version_changed', problems)

    async def test_missing_page_offline_and_empty_are_distinct(self):
        self.workflow.failure = TimeoutError('private detail')
        self.peers['ffmpeg'] = None
        self.peers['gpx'].tools.clear()
        report = catalog.compare(*await self.collect())
        self.assertEqual(report['problems']['probe_failed'],
                         {'orchestrator': 'TimeoutError', 'ffmpeg': 'ConnectionError'})
        self.assertEqual(report['problems']['missing'], sorted('gpx.' + t for t in ALLOWED['gpx']))
        self.assertEqual(report['enabled'], 126 - len(ALLOWED['ffmpeg']) - len(ALLOWED['gpx']))
        self.assertNotIn('private detail', str(report))

    async def test_truncated_listing_and_disabled_peer(self):
        self.peers['mbox'].tools.pop()
        self.disabled.add('vips')
        self.dirty.add('archive')
        problems = catalog.compare(*await self.collect())['problems']
        self.assertEqual(problems['missing'], ['mbox.list_roots'])
        self.assertEqual(problems['disabled'], sorted('vips.' + t for t in ALLOWED['vips']))
        self.assertEqual(problems['unclean'], ['archive'])

    async def test_client_names_are_qualified(self):
        result = await self.collect()
        client = {public(s): sorted(tools) for s, tools in ALLOWED.items()}
        self.assertEqual(catalog.compare(*result, client=client)['client'], 'current')
        client['file_metadata'].remove('export_metadata_csv')
        client['file_metadata'].append('old_export')
        report = catalog.compare(*result, client=client)
        self.assertEqual(report['client'], 'mismatch')
        self.assertEqual(report['problems'], dict(client_missing=['file_metadata.export_metadata_csv'],
                                                  client_extra=['file_metadata.old_export']))
        self.assertEqual(catalog.compare(*result, client={})['client'], 'mismatch')

    async def test_client_digest_with_current_names(self):
        result = await self.collect()
        client = {}
        for (server, tool), row in catalog.indexed(result[0]).items():
            client.setdefault(server, {})[tool] = row['schema_digest']
        self.assertEqual(catalog.compare(*result, client=client)['client'], 'current')
        client['vips']['create_contact_sheet'] = '0' * 64
        report = catalog.compare(*result, client=client)
        self.assertEqual(report['client'], 'mismatch')
        self.assertEqual(report['problems'], dict(client_schema_changed=['vips.create_contact_sheet']))

    async def test_private_default_cannot_enter_snapshot(self):
        self.peers['archive'].tools[0].input_schema['properties'] = {
            'path': {'type': 'string', 'default': '/private/example'}}
        result = await self.collect()
        self.assertIn('archive', catalog.compare(*result)['problems']['probe_failed'])
        self.assertNotIn(b'/private/example', catalog.encode(result[0]))


class Baseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = catalog.BASELINE.read_bytes()
        cls.data = json.loads(cls.raw)
        cls.rows = catalog.indexed(cls.data)

    def test_reviewed_identities_and_policy(self):
        self.assertEqual(catalog.encode(self.data), self.raw)
        self.assertEqual(list(self.rows), sorted(self.rows))
        self.assertEqual(set(self.data['revisions']), {public(s) for s in ALLOWED} | {'orchestrator'})
        self.assertEqual(len(self.rows), 126 + 11)
        for (server, tool), policy in REGISTRY.items():
            row = self.rows[public(server), tool]
            self.assertEqual(row['policy'], dict(effect=policy.effect, private=policy.private,
                                                 timeout_seconds=policy.timeout_seconds,
                                                 retryable=policy.retryable))
        self.assertEqual({tool for server, tool in self.rows if server == 'orchestrator'},
                         catalog.READS | catalog.WRITES)
        for row in self.rows.values():
            self.assertRegex(row['schema_digest'], r'^[0-9a-f]{64}$')

    def test_four_collisions(self):
        names = {}
        for server, tool in self.rows:
            names.setdefault(tool, set()).add(server)
        self.assertEqual({k: v for k, v in names.items() if len(v) > 1}, {
            'list_roots': {public(s) for s in ALLOWED},
            'capabilities': {'archive', 'file_metadata', 'mbox', 'vips'},
            'create_contact_sheet': {'ffmpeg', 'vips'},
            'export_metadata_csv': {'file_metadata', 'mbox'},
        })
        still = self.rows['vips', 'create_contact_sheet']['inputs']
        video = self.rows['ffmpeg', 'create_contact_sheet']['inputs']
        self.assertEqual(still['required'], ['input_paths', 'output_file'])
        self.assertEqual(still['paths']['input_paths'], 'array[string|null]')
        self.assertEqual(still['defaults']['order'], 'path')
        self.assertEqual(video['required'], ['input', 'output'])
        self.assertEqual(video['paths']['input'], 'string')
        mail = self.rows['mbox', 'export_metadata_csv']
        files = self.rows['file_metadata', 'export_metadata_csv']
        self.assertEqual(mail['inputs']['required'], ['output_path', 'path'])
        self.assertIn('cursor', mail['inputs']['paths'])
        self.assertEqual(files['inputs']['required'], ['destination', 'directory'])
        self.assertTrue(files['inputs']['defaults']['preview'])
        self.assertEqual((mail['policy']['effect'], files['policy']['effect']), ('write', 'preview'))

    def test_nested_paths_and_result_shapes(self):
        self.assertIn('items[].path', self.rows['archive', 'create_zip']['inputs']['required'])
        self.assertIn('pairs[].left.path', self.rows['vips', 'compare_renderings']['inputs']['paths'])
        self.assertEqual(self.rows['ffmpeg', 'join_clips']['inputs']['paths']['input'], 'array[string]')
        self.assertEqual(self.rows['pandoc', 'pandoc_convert']['result']['paths'], {'result': 'string'})
        self.assertFalse(self.rows['ffmpeg', 'probe']['result']['declared'])
        self.assertTrue(self.rows['file_metadata', 'inspect_file']['result']['declared'])
