"""Exercise the wire method and the host reader with synthetic client sessions."""
import asyncio
import json
import subprocess
import sys
import unittest
from contextlib import asynccontextmanager
from copy import deepcopy
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, patch

from mcp import ClientSession
from mcp.shared.memory import create_client_server_memory_streams

import server
import suite_advertise as portable
import suite_discovery as discovery
from host import Fleet, _diagnostics
from runtime import ALLOWED, REGISTRY, identity, public
from suite_catalog import COORDINATOR, READS, WRITES
from suite_contract import operation, validate
from suite_discovery import CAP, discovery_signature, export_descriptors, read_peer


VERSION = portable.REVIEWED_PROTOCOL
EMPTY = ({'type': 'object', 'properties': {}}, {'type': 'object', 'additionalProperties': True})
PRIVATE = '/private/input.txt'


class Local(unittest.IsolatedAsyncioTestCase):
    def test_runtime_first_keeps_local_server(self):
        # Use a new interpreter so an earlier import cannot mask a path collision.
        subprocess.run([sys.executable, '-c',
                        'from pathlib import Path; import runtime, server; '
                        'assert Path(server.__file__).samefile("server.py")'],
                       cwd=Path(__file__).resolve().parent, check=True, timeout=30)

    async def test_direct_call_without_session(self):
        query = dict(contract_version=1, tool=CAP)
        response = await server.mcp.call_tool(CAP, query)
        self.assertEqual(response.structured_content, await server.capabilities(**query))
        self.assertEqual(response.structured_content['operations'], [export_descriptors(COORDINATOR)[CAP]])

    async def test_mcp_round_trip(self):
        # Use the same handler, context and handshake as stdio without file I/O.
        service = server.mcp._lowlevel_server
        async with create_client_server_memory_streams() as (client_side, server_side):
            task = asyncio.create_task(service.run(*server_side, service.create_initialization_options()))
            try:
                async with ClientSession(*client_side) as client:
                    info = await client.initialize()
                    tools = (await client.list_tools()).tools
                    self.assertEqual(sorted(t.name for t in tools), sorted(READS | WRITES | {CAP}))
                    self.assertNotIn(COORDINATOR, ALLOWED)
                    expected = {t.name: identity([t.input_schema, t.output_schema, info.protocol_version])
                                for t in tools}
                    query = dict(contract_version=1, limit=5)
                    rows = []
                    for _ in range(3):
                        response = await client.call_tool(CAP, query)
                        self.assertFalse(response.is_error, response.content)
                        page = response.structured_content
                        validate('discovery', page)
                        self.assertEqual(page['status'], 'ok')
                        self.assertEqual(page['server'], COORDINATOR)
                        self.assertLessEqual(len(page['operations']), 5)
                        rows.extend(page['operations'])
                        query['cursor'] = page['next_cursor']
                    self.assertIsNone(query['cursor'])
                    self.assertEqual([row['tool'] for row in rows], sorted(expected))
                    self.assertEqual({row['tool']: row['schema_digest'] for row in rows}, expected)
                    filtered = await client.call_tool(CAP, dict(contract_version=1, tool='run_workflow'))
                    self.assertEqual(filtered.structured_content['operations'],
                                     [operation(COORDINATOR, 'run_workflow')])
                    for bad in [{}, dict(contract_version=2), dict(contract_version=True),
                                dict(contract_version=1, limit='20'), dict(contract_version=1, limit=101),
                                dict(contract_version=1, tool=PRIVATE), dict(contract_version=1, root=PRIVATE),
                                dict(contract_version=1, cursor=PRIVATE)]:
                        reply = await client.call_tool(CAP, bad)
                        self.assertNotIn(PRIVATE, str(reply))
                        validate('discovery', reply.structured_content)
                        self.assertEqual(reply.structured_content['status'], 'error')
            finally:
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)

    async def test_cursor_binds_server_query_contract_and_lifetime(self):
        tools = await server.mcp.list_tools()
        schemas = {t.name: (t.input_schema, t.output_schema) for t in tools}
        ops = export_descriptors(COORDINATOR)
        query = dict(contract_version=1, limit=1)

        def read(server_id=COORDINATOR, protocol=VERSION, **changed):
            return portable.page(server_id, ops, schemas, protocol, dict(query, **changed))

        with patch.object(portable.time, 'monotonic', return_value=10):
            query['cursor'] = read()['next_cursor']
            self.assertEqual(read()['operations'][0]['tool'], sorted(ops)[1])
            for page in [read(server_id='mbox'), read(tool=CAP), read(limit=2), read(protocol='other'),
                         read(cursor=query['cursor'] + '0')]:
                self.assertEqual(page, portable.error(page['server'], 'stale_cursor'))
            ops[CAP]['meaning'] = 'changed'
            self.assertEqual(read()['warnings'], ['stale_cursor'])
        with patch.object(portable.time, 'monotonic', return_value=310):
            ops[CAP]['meaning'] = 'support'
            self.assertEqual(read()['warnings'], ['stale_cursor'])
        query.pop('cursor')
        self.assertEqual(read(tool='absent')['operations'], [])
        self.assertEqual(read(protocol='other')['operations'][0]['schema_digest'],
                         identity([*schemas[sorted(ops)[0]], 'other']))
        schemas[CAP] = schemas[CAP][0], None
        self.assertEqual(read()['warnings'], ['contract_changed'])

    def test_seed_exports_for_all_seven_peers(self):
        for name, installed in ALLOWED.items():
            owner = public(name)
            tools = set(export_descriptors(owner, legacy=True))
            ops = json.loads(json.dumps(export_descriptors(owner, seed=True)))
            self.assertEqual(ops.keys(), tools | {CAP})
            self.assertIn(installed, (tools, export_descriptors(owner).keys()))
            for tool in tools - {CAP}:
                self.assertEqual(ops[tool], operation(owner, tool))
            signature = discovery_signature(owner)
            self.assertEqual('contract_version' in signature[0].get('required', []),
                             owner not in discovery.LEGACY)
            page = portable.page(owner, ops, {CAP: signature}, VERSION,
                                 dict(contract_version=1, tool=CAP, limit=20))
            validate('discovery', page)
            self.assertEqual(page['operations'], [ops[CAP]])
            self.assertEqual(ops[CAP]['schema_digest'], identity([*signature, VERSION]))
            self.assertNotIn('input_roots', str(ops))
        self.assertRaises(ValueError, export_descriptors, 'metadata')


def fleet(name, schemas, protocol=VERSION):
    tools = {key: NS(name=key, input_schema=deepcopy(inputs), output_schema=deepcopy(outputs),
                     description='public') for key, (inputs, outputs) in schemas.items()}
    info = NS(protocol_version=protocol, server_info=NS(version='2.4.1'))
    clients = Fleet()
    clients[name] = NS(call_tool=AsyncMock()), tools, info
    clients.diagnostics[name] = _diagnostics(name, tools, info,
                                             dict(revision='a' * 40, revision_status='clean'), None)
    return clients


def response(page):
    return NS(is_error=False, structured_content=page)


class Peer(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.schemas = {CAP: discovery_signature('mbox'), 'list_roots': EMPTY}
        self.clients = fleet('mbox', self.schemas)
        self.call = self.clients['mbox'][0].call_tool
        self.ops = {k: v for k, v in export_descriptors('mbox').items() if k in self.schemas}
        self.query = dict(contract_version=1, tool='list_roots', limit=20)
        self.page = portable.page('mbox', self.ops, self.schemas, VERSION, self.query)
        self.call.return_value = response(self.page)

    async def test_legacy_and_old_clients(self):
        for name, schemas in [('mbox', {CAP: EMPTY, 'list_roots': EMPTY}),
                              ('gpx', {'list_roots': EMPTY})]:
            clients = fleet(name, schemas)
            page = await read_peer(clients, name, 'list_roots')
            self.assertEqual(page['warnings'], ['legacy_schema'])
            self.assertEqual(page['operations'], [operation(name, 'list_roots')])
            clients[name][0].call_tool.assert_not_called()
        # Match the original SDK schemas, including the VIPS model description
        # and the five optional scope arguments on the archive host.
        archive, output = discovery_signature('archive')
        for key in ['contract_version', 'tool', 'cursor', 'limit']:
            archive['properties'].pop(key)
        vips = dict(type='object', properties={}, additionalProperties=False, title='Capabilities',
                    description='Discover image readers, HEIC fallback and write extensions. '
                                'Use review_images for mixed batches.')
        for name, signature in [('archive', (archive, output)), ('mbox', EMPTY), ('vips', (vips, None)),
                                ('metadata', (dict(EMPTY[0], additionalProperties=False), output))]:
            clients = fleet(name, {CAP: signature})
            page = await read_peer(clients, name, CAP)
            self.assertEqual(page['operations'], [operation(public(name), CAP, legacy=True)])
            self.assertEqual(page['server'], public(name))
            clients[name][0].call_tool.assert_not_called()
        for name, probe in [('ffmpeg', 'list_media_formats'), ('vips', 'list_image_formats'),
                            ('pandoc', 'list_pandoc_formats'), ('archive', 'list_archive_formats')]:
            self.assertIn(probe, export_descriptors(name))
        self.assertEqual(export_descriptors('ffmpeg')['convert_video']['probe'], 'list_media_formats')

    async def test_no_call_for_stale_disabled_or_unreviewed_discovery(self):
        for change in [{'const': 2}, {'type': 'integer'}, {'enum': [True]}]:
            clients = fleet('mbox', self.schemas)
            clients['mbox'][1][CAP].input_schema['properties']['contract_version'] = change
            self.assertEqual((await read_peer(clients, 'mbox', 'list_roots'))['status'], 'error')
            clients['mbox'][0].call_tool.assert_not_called()
        for name in ['gpx', 'mbox']:
            clients = fleet(name, {CAP: discovery_signature(name), 'list_roots': EMPTY})
            # Simulate the original GPX host without a discovery route.
            clients.diagnostics[name]['host_enabled'] = ['list_roots']
            self.assertEqual((await read_peer(clients, name, 'list_roots'))['status'], 'error')
            clients[name][0].call_tool.assert_not_called()
        self.clients['mbox'][1]['list_roots'].output_schema = None
        self.assertEqual((await read_peer(self.clients, 'mbox', 'list_roots'))['status'], 'error')
        self.call.assert_not_called()

    async def test_changed_policy_protocol_or_output_blocks_probe(self):
        changed = NS(effect='write', private=False, timeout_seconds=600)
        with patch.object(discovery, 'REGISTRY', {**REGISTRY, ('mbox', CAP): changed}):
            self.assertEqual((await read_peer(self.clients, 'mbox', 'list_roots'))['status'], 'error')
        self.clients['mbox'][2].protocol_version = 'other'
        self.assertEqual((await read_peer(self.clients, 'mbox', 'list_roots'))['status'], 'error')
        self.clients['mbox'][2].protocol_version = VERSION
        self.clients['mbox'][1][CAP].output_schema = None
        self.assertEqual((await read_peer(self.clients, 'mbox', 'list_roots'))['status'], 'error')
        self.call.assert_not_called()

    async def test_text_response_and_private_fields(self):
        self.call.return_value = NS(is_error=False, structured_content=None,
                                    content=[NS(text=json.dumps(self.page))])
        self.assertEqual(await read_peer(self.clients, 'mbox', 'list_roots'), self.page)
        for field in ('input_roots', 'token', 'payload'):
            self.call.return_value = response(dict(self.page, **{field: PRIVATE}))
            self.assertEqual(await read_peer(self.clients, 'mbox', 'list_roots'),
                             portable.error('mbox', 'discovery_failed'))

    async def test_preserve_unknown_and_strip_private_values(self):
        row = self.page['operations'][0]
        self.page['warnings'] = ['private_warning']
        row.update(availability='available', reason='private_credential')
        page = await read_peer(self.clients, 'mbox', 'list_roots')
        self.call.assert_awaited_once_with(CAP, self.query)
        self.assertEqual(page['operations'], [operation('mbox', 'list_roots')])
        self.assertEqual(page['warnings'], ['peer_warning'])
        self.assertNotIn('private_warning', str(page))
        self.assertNotIn('private_credential', str(page))
        row.update(availability='unavailable')
        page = await read_peer(self.clients, 'mbox', 'list_roots')
        self.assertEqual(page['operations'][0]['availability'], 'unavailable')
        row.update(native_only=PRIVATE)
        self.assertEqual(await read_peer(self.clients, 'mbox', 'list_roots'),
                         portable.error('mbox', 'discovery_failed'))

    async def test_bad_v1_never_retries_as_legacy(self):
        for reply in [response(dict(self.page, server='archive')), response(dict(self.page, operations=[])),
                      response(dict(self.page, next_cursor=PRIVATE)), response(dict(self.page, version=2)),
                      NS(is_error=True), TimeoutError(PRIVATE)]:
            self.call.side_effect = [reply]
            self.call.reset_mock()
            result = await read_peer(self.clients, 'mbox', 'list_roots')
            self.assertEqual(result, portable.error('mbox', 'discovery_failed'))
            self.call.assert_awaited_once()

    async def test_peer_pages_and_repeated_cursor(self):
        query = dict(contract_version=1, limit=1)
        first = portable.page('mbox', self.ops, self.schemas, VERSION, query)
        second = portable.page('mbox', self.ops, self.schemas, VERSION, dict(query, cursor=first['next_cursor']))
        self.call.side_effect = [response(first), response(second)]
        rows, warnings = await discovery._read_pages(self.clients, 'mbox', self.ops, query)
        self.assertEqual(warnings, [])
        self.assertEqual([op['tool'] for op in rows], [CAP, 'list_roots'])
        self.call.assert_awaited_with(CAP, dict(query, cursor=first['next_cursor']))
        self.call.side_effect = [response(first), response(dict(second, next_cursor=first['next_cursor']))]
        self.ops['other'] = {}
        with self.assertRaisesRegex(ValueError, 'invalid_page'):
            await discovery._read_pages(self.clients, 'mbox', self.ops, query)

    def test_limited_probe_cannot_confirm_an_encoder(self):
        expected = operation('ffmpeg', 'convert_video')
        claim = dict(expected, availability='available', reason='format_listed')
        page = dict(self.page, server='ffmpeg', operations=[claim], warnings=['untested_encoder'])
        validate('discovery', page)
        result = discovery._project(expected, claim)
        self.assertEqual(result['availability'], 'unknown')
        self.assertEqual(result['probe'], 'list_media_formats')

    async def test_failed_peer_and_unsolicited_write(self):
        extra = 'publish_file'
        clients = fleet('mbox', dict(self.schemas, publish_file=EMPTY))
        candidate = dict(self.page['operations'][0], tool=extra, effect='write', availability='available')
        clients['mbox'][0].call_tool.return_value = response(dict(self.page, operations=[candidate]))

        @asynccontextmanager
        async def connect(names, root):
            name, = names
            if name == 'archive':
                raise ConnectionError(PRIVATE)
            yield clients if name == 'mbox' else fleet(name, {'list_roots': EMPTY})

        with patch.object(server, 'connect', connect), patch.object(server, 'state_root'):
            live = await server.discover_servers()
            self.assertFalse(live['in_sync'])
            self.assertEqual(live['servers'].keys(), {public(s) for s in ALLOWED})
            self.assertEqual(live['servers']['archive']['error'], 'ConnectionError')
            self.assertIn('list_roots', live['servers']['file_metadata']['host_enabled'])
            self.assertNotIn(PRIVATE, str(live))
            self.assertIn(extra, live['servers']['mbox']['unclassified'])
            self.assertNotIn(extra, live['servers']['mbox']['host_enabled'])
            self.assertEqual((await server.describe_tool('mbox', extra))['error'], 'unapproved_tool')
            desc = await server.describe_tool('mbox', 'list_roots')
            self.assertEqual(desc['policy']['effect'], 'read')
            self.assertEqual(desc['input_schema'], EMPTY[0])
            self.assertEqual(desc['discovery']['status'], 'error')
            self.assertNotIn(('mbox', extra), REGISTRY)
            clients['mbox'][0].call_tool.assert_awaited_once_with(CAP, self.query)
