"""Offline checks for the reviewed delta and the synthetic live cases."""
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import suite_live as live
from bindings import prepare
from runtime import Task
from suite_contract import _catalog, _rows, indexed, loads
from suite_discovery import export_descriptors
from suite_results import project_result, public_summary
from test_webp_proof import tagged_still


class Contracts(unittest.TestCase):
    def test_only_reviewed_changes(self):
        old = indexed(_catalog(True))
        changes = indexed(loads((live.ROOT / 'contracts/v1-delta.json').read_bytes()))
        expected = {(s, 'capabilities') for s in _catalog(True)['revisions']}
        expected.update(('orchestrator', t) for t in (
            'validate_workflow', 'save_workflow', 'plan_workflow', 'workflow_status'))
        expected.update({('gpx', 'write_kml'), ('vips', 'verify_webp_pixels'),
                         ('file_metadata', 'transfer_webp_metadata'), ('file_metadata', 'inventory_webp_source'),
                         ('file_metadata', 'verify_webp_metadata')})
        self.assertEqual(changes.keys(), expected)
        self.assertEqual(_rows(), old | changes)
        for key in changes.keys() & old.keys():
            self.assertEqual(changes[key]['policy'], old[key]['policy'])
            self.assertNotEqual(changes[key]['schema_digest'], old[key]['schema_digest'])
        self.assertEqual(export_descriptors('gpx')['write_kml'], live.fixture('gpx', 'write_kml'))
        self.assertEqual({s + '.' + t: r['policy'] for (s, t), r in _rows().items() if s != 'orchestrator'},
                         live.fixture('archive', 'policies'))

    def test_equal_count_swap_and_fixture_omission(self):
        tools = dict.fromkeys(export_descriptors('gpx'))
        del tools['write_kml']
        tools['unknown'] = None
        with self.assertRaisesRegex(AssertionError, 'listing'):
            live.check_listing('gpx', tools, SimpleNamespace())
        cases = {s['id']: (s['server'], s['tool']) for s in live.examples()}
        for name in ('ffmpeg', 'gpx', 'mbox', 'pandoc'):
            fixture = live.fixture(name, 'handoff')
            for k, member in ((name, 'producer'), (name + '_check', 'consumer')):
                row = fixture[member]
                self.assertEqual(cases[k], (row['server'], row['tool']))
        self.assertEqual(cases['kml'], ('gpx', 'write_kml'))
        with patch.object(live, 'fixture', return_value={}):
            with self.assertRaises(KeyError):
                live.examples()

    def test_kml_handoff(self):
        data = dict(output_path='track.kml', resolved_count=1, points=4, segments=2, waypoints=1,
                    bytes=100, verified=True, warnings=['times_omitted', 'metadata_omitted', 'grouping_omitted'])
        view = project_result('gpx', 'write_kml', data)
        self.assertEqual(view['status'], 'ok')
        self.assertEqual(view['details']['native'], data)
        self.assertEqual(public_summary(view)['warnings'], ['domain_warning'])
        for key in data:
            broken = data.copy()
            del broken[key]
            self.assertEqual(project_result('gpx', 'write_kml', broken)['status'], 'error')
        task = Task(id='back', server='gpx', tool='write_gpx',
                    arguments=dict(paths=[live.file('kml', 'track.kml')], output_path='back.gpx'))
        for status, files in [('partial', ['track.kml']), ('ok', ['other.kml'])]:
            with self.assertRaises(ValueError):
                prepare(task, {'kml': dict(status=status, files=files)})

    def test_webp_receipts_are_private_and_distinct(self):
        proof, _ = tagged_still()
        for tool, field in [('verify_webp_pixels', 'pixels'), ('verify_webp_metadata', 'embedded'),
                            ('transfer_webp_metadata', 'transfer')]:
            owner = 'vips' if field == 'pixels' else 'file_metadata'
            data = {'status': 'ok', field: deepcopy(proof[field])}
            if field == 'transfer':
                data['destination'] = 'private.webp'
            result = project_result(owner, tool, data)
            self.assertEqual(result['status'], 'ok')
            self.assertNotIn('private', str(public_summary(result)))
            self.assertFalse(result['proofs'])
            data[field]['status'] = 'partial'
            self.assertEqual(project_result(owner, tool, data)['status'], 'error')
            del data[field]
            self.assertEqual(project_result(owner, tool, data)['status'], 'error')
