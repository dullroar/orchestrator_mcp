"""Check portable domain seeds. The named step gate also runs the four target parsers."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from bindings import prepare
from scripts.ctx_common import split_frontmatter
from suite_advertise import REVIEWED_PROTOCOL, error, page
from suite_contract import loads, operation, validate
from suite_discovery import discovery_signature, export_descriptors
from suite_results import project_result
from test_suite_arguments import compile_example


ROOT = Path(__file__).resolve().parent
PLANS = ROOT / 'plans'
PLAN = PLANS / 'mcp-suite-contracts'
SEEDS = (PLAN if PLAN.exists() else PLANS / 'archive' / PLAN.name) / 'seeds'
CHILD = 'suite-contracts-v1'
STEPS = ('01-discovery', '02-handoff')
GATES = {
    'ffmpeg': (
        'python3 scripts/build_indexes.py && python3 scripts/check_context.py && PYTHONPATH=tests '
        'python3 -m unittest -v test_suite_discovery test_stdio '
        'test_tool_contract.ToolContractTest.test_discovery_has_flat_closed_schemas',
        'PYTHONPATH=tests python3 -m unittest -v test_suite_handoff '
        'test_tool_contract.ToolContractTest.test_discovery_checks_readers_and_does_not_advertise_failed_writers '
        'test_core_workflows.CoreWorkflowTest.test_verified_thumbnail '
        'test_expanded_workflows.ExpandedWorkflowTest.test_contact_sheet_sampling_and_rotation',
    ),
    'gpx': (
        'python3 scripts/build_indexes.py && python3 scripts/check_context.py && python3 -m '
        'pytest -v tests/test_suite_discovery.py tests/test_tool_contract.py',
        'python3 -m pytest -v tests/test_suite_handoff.py tests/test_workflows.py::test_write_gpx '
        'tests/test_workflows.py::test_kind_filter_does_not_mix '
        'tests/test_workflows.py::test_export_publishes_nothing_on_failure '
        'tests/test_tool_contract.py::test_batch_partial_failure_and_order',
    ),
    'mbox': (
        'python3 scripts/build_indexes.py && python3 scripts/check_context.py && .venv/bin/python '
        '-m unittest -v test_mail.SuiteDiscoveryTests test_mail.MailTests.test_real_stdio',
        '.venv/bin/python -m unittest -v test_mail.SuiteHandoffTests '
        'test_mail.MailTests.test_page_and_resume test_mail.MailTests.test_eml_attachment '
        'test_mail.MailTests.test_source_change_during_export_discards_staged_file '
        'test_mail.MailTests.test_no_overwrite_including_publish_race '
        'test_mail.MailTests.test_index_is_global_private_and_uses_explicit_rules_before_the_catch_all',
    ),
    'pandoc': (
        'python3 scripts/build_indexes.py && python3 scripts/check_context.py && PYTHONPATH=tests '
        'python3 -m unittest -v test_suite_discovery test_stdio',
        'PYTHONPATH=tests python3 -m unittest -v test_suite_handoff test_stdio '
        'test_fs_policy.StoragePolicy.test_no_replace_without_hard_links',
    ),
}

# Keep independent expectations for the examples and native regression cases.
ROUTES = {
    'ffmpeg': ('generate_thumbnail', 'frame.jpg', 'vips', 'get_info'),
    'gpx': ('write_gpx', 'copy.gpx', 'file_metadata', 'inspect_file'),
    'mbox': ('export_review_index', 'review.sqlite', 'file_metadata', 'query_sqlite'),
    'pandoc': ('pandoc_convert', 'note.html', 'file_metadata', 'read_document_attributes'),
}
CASES = {
    'ffmpeg': ('missing encoder', 'named profiles', 'video_index', 'sample times in seconds',
               'ffmpeg.create_contact_sheet', 'vips.create_contact_sheet', 'ffprobe'),
    'gpx': ('resolved input counts', 'track and route', 'object_kind', 'm, km, mi', 'm, ft',
            'exactly one resolved GPX or standalone KML', 'summary bounds', 'DTD refusal'),
    'mbox': ('whole review index from one page', 'same source_id', 'next_cursor to null',
             'message byte offset', 'part index', 'closed database', 'publication race'),
    'pandoc': ('inline text distinct from a path', 'source_is_file=false', 'standalone HTML',
               'title in the head', 'A failed batch item stays an error.', 'no handoff'),
}
DISCOVERY_HOOKS = {
    'ffmpeg': {'tests/test_tool_contract.py', 'tests/test_stdio.py'},
    'gpx': {'tests/test_tool_contract.py', 'tests/schemas.json', 'scripts/test_docker.sh'},
    'mbox': set(),
    'pandoc': {'tests/test_stdio.py'},
}


def seed(server):
    return SEEDS / (server + '_mcp')


def fixture(server, name):
    return loads((seed(server) / 'fixtures' / (name + '.json')).read_text(encoding='utf-8'))


class DomainSeeds(unittest.TestCase):
    def test_pending_steps_and_protected_gates(self):
        for server, gates in GATES.items():
            with self.subTest(server=server):
                folder = seed(server) / 'steps'
                names = list(STEPS) + (['03-write-kml'] if server == 'gpx' else [])
                self.assertEqual(sorted(p.stem for p in folder.glob('*.md')), names)
                for index, name in enumerate(STEPS):
                    meta, body = split_frontmatter((folder / (name + '.md')).read_text(encoding='utf-8'))
                    self.assertEqual(meta['id'], name)
                    self.assertEqual(meta['depends_on'], list(STEPS[:index]))
                    self.assertEqual(meta['status'], 'pending')
                    self.assertEqual(meta['evidence'], '')
                    self.assertEqual(meta['gate'], gates[index])
                    self.assertEqual(meta['test_level'], 'full')
                    self.assertEqual(meta['requirements'], ['R2', 'R3'] if index else ['R1'])
                    test = 'test_mail.py' if server == 'mbox' else f'tests/test_suite_{name[3:]}.py'
                    paths = {test}
                    if not index:
                        package = {'ffmpeg': 'mcp_tools/', 'gpx': 'gpx_tools/'}.get(server, '')
                        paths.update({'plans/AGENTS.md', 'server.py', package + 'suite_advertise.py',
                                      package + 'suite_descriptors.py'}, DISCOVERY_HOOKS[server])
                        self.assertIn('stale_cursor', body)
                    else:
                        if server == 'gpx':
                            paths.add('gpx_tools/tools.py')
                        self.assertIn('fixtures/handoff.json', body)
                        self.assertIn('missing receipt', body)
                        self.assertIn('denied grant', body)
                    self.assertCountEqual(meta['touches'], paths)

    def test_kml_export_addition(self):
        step = seed('gpx') / 'steps/03-write-kml.md'
        meta, body = split_frontmatter(step.read_text(encoding='utf-8'))
        self.assertEqual(meta['id'], '03-write-kml')
        self.assertEqual(meta['depends_on'], ['02-handoff'])
        self.assertEqual(meta['status'], 'pending')
        self.assertEqual(meta['evidence'], '')
        self.assertEqual(meta['requirements'], ['R4'])
        self.assertEqual(meta['test_level'], 'full')
        self.assertEqual(meta['gate'], 'python3 -m pytest -v tests/test_write_kml.py '
                         'tests/test_suite_discovery.py tests/test_tool_contract.py tests/test_workflows.py')
        self.assertIn('GPX to KML to GPX and KML to GPX to KML', body)
        self.assertIn('tests/test_write_kml.py', meta['touches'])
        self.assertNotIn('write_kml', fixture('gpx', 'descriptors'))
        op = fixture('gpx', 'write_kml')
        self.assertEqual(op, dict(operation('gpx', 'write_gpx'), tool='write_kml', subject='gpx.kml'))
        validate('operation', op)

    def check_cases(self, server, spec):
        text = ' '.join(spec.split())
        for case in CASES[server]:
            self.assertIn(case, text)

    def test_domain_requirements(self):
        for server in CASES:
            with self.subTest(server=server):
                spec = (seed(server) / 'spec.md').read_text(encoding='utf-8')
                self.check_cases(server, spec)
                for term in CASES[server]:
                    with self.assertRaises(AssertionError):
                        self.check_cases(server, ' '.join(spec.split()).replace(term, ''))

    def test_portable_roster_and_discovery_examples(self):
        helper = (ROOT / 'suite_advertise.py').read_bytes()
        for server in ROUTES:
            with self.subTest(server=server):
                self.assertEqual((seed(server) / 'fixtures/suite_advertise.py').read_bytes(), helper)
                ops = fixture(server, 'descriptors')
                self.assertEqual(ops, export_descriptors(server, seed=True))
                for op in ops.values():
                    validate('operation', op)
                example = fixture(server, 'discovery')
                signature = discovery_signature(server)
                self.assertEqual((example['input_schema'], example['output_schema']), signature)
                self.assertEqual(example['protocol'], REVIEWED_PROTOCOL)
                query = dict(contract_version=1, tool='capabilities', limit=20)
                self.assertEqual(example['request'], query)
                validate('discovery_request', query)
                expected = page(server, ops, {'capabilities': signature}, REVIEWED_PROTOCOL, query)
                validate('discovery', expected)
                self.assertEqual(expected['status'], 'ok')
                self.assertEqual(example['response'], expected)
                self.assertEqual(example['pagination'], dict(
                    request=dict(contract_version=1, limit=1), order=sorted(ops),
                    terminal=None, expired=error(server, 'stale_cursor')))

    def check_handoff(self, server, case):
        tool, path, peer, consumer = ROUTES[server]
        validate('step', case['producer'])
        validate('step', case['consumer'])
        source = compile_example(case['producer'])
        target = compile_example(case['consumer'], source)
        self.assertEqual((source.server, source.tool, target.server, target.tool),
                         (server, tool, peer, consumer))
        self.assertEqual(source.arguments, case['arguments'])
        self.assertEqual(case['verified_file'], path)
        output = operation(server, tool)['outputs'][0]['field']
        self.assertEqual(source.arguments[output], path)
        self.assertEqual(case['consumer_schema_digest'], operation(peer, consumer)['schema_digest'])
        receipt = dict(status='ok', files=[path])
        self.assertEqual(prepare(target, {source.id: receipt}),
                         (case['consumer_arguments'], [source.id], [], True))
        for invalid in (dict(receipt, files=[]), dict(receipt, status='partial')):
            with self.assertRaisesRegex(ValueError, 'unverified_file|incomplete_producer'):
                prepare(target, {source.id: invalid})

    def test_exact_handoffs(self):
        for server in ROUTES:
            with self.subTest(server=server):
                self.check_handoff(server, fixture(server, 'handoff'))

    def test_reject_stale_alias_and_wrong_file(self):
        case = fixture('ffmpeg', 'handoff')
        case['producer']['tool'] = 'thumbnail'
        with self.assertRaisesRegex(ValueError, 'unknown_peer_operation'):
            self.check_handoff('ffmpeg', case)
        case = fixture('mbox', 'handoff')
        case['consumer']['server'] = 'metadata'
        with self.assertRaisesRegex(ValueError, 'invalid_step'):
            self.check_handoff('mbox', case)
        case = fixture('ffmpeg', 'handoff')
        case['consumer']['request']['inputs']['source']['path'] = 'other.jpg'
        with self.assertRaisesRegex(ValueError, 'unverified_file'):
            self.check_handoff('ffmpeg', case)

    def check_batch(self, batch):
        result = project_result('pandoc', 'pandoc_convert', batch['native'])
        self.assertEqual(result['status'], 'partial')
        self.assertEqual([item['status'] for item in result['items']], ['ok', 'error'])
        self.assertEqual({key: result[key] for key in ('status', 'items', 'artifacts')},
                         {key: batch[key] for key in ('status', 'items', 'artifacts')})

    def test_mixed_batch_cannot_claim_success(self):
        batch = fixture('pandoc', 'handoff')['batch']
        self.check_batch(batch)
        batch['items'][1]['status'] = 'ok'
        with self.assertRaises(AssertionError):
            self.check_batch(batch)


def check_target(server):
    """Run only the target's plan readers in a disposable plan tree."""
    target = Path(os.environ['REPOS_ROOT']) / (server + '_mcp')
    def copy_base(path, dest):
        dest.write_bytes(subprocess.check_output(['git', 'show', 'refs/heads/main:' + path],
                                                  cwd=target, timeout=10))

    with tempfile.TemporaryDirectory() as temp:
        root = Path(temp)
        # Stop ctx_common.repo_root at the copy, even inside another checkout.
        (root / '.git').mkdir()
        scripts = root / 'scripts'
        scripts.mkdir()
        plan = Path('plans') / CHILD
        shutil.copytree(seed(server), root / plan)
        (root / 'memory').mkdir()
        for folder in ('plans', 'memory', 'scripts'):
            copy_base(folder + '/AGENTS.md', root / folder / 'AGENTS.md')
        names = ['ctx_common.py', 'build_indexes.py', 'plan_preflight.py']
        if server in ('ffmpeg', 'pandoc'):
            names.append('build_context_indexes.py')
        if server == 'mbox':
            # Mailbox uses the pinned plans.schema and plans.graph controls.
            names.extend(['check_context.py', 'controls-requirements.txt'])
            copy_base('controls.toml', root / 'controls.toml')
        else:
            names.append('check_plan.py')
        for name in names:
            copy_base('scripts/' + name, scripts / name)

        def run(script, *args):
            process = subprocess.run([sys.executable, 'scripts/' + script, *args], cwd=root,
                                     capture_output=True, text=True, timeout=30)
            if process.returncode:
                raise AssertionError(f'{server} {script}: {process.stdout}{process.stderr}')
            return process.stdout

        run('build_indexes.py')
        if CHILD not in (root / 'plans/AGENTS.md').read_text(encoding='utf-8'):
            raise AssertionError(f'{server} did not index the seed')
        if server == 'mbox':
            if 'ok   check_plan.py' not in run('check_context.py'):
                raise AssertionError('missing mailbox plan checks')
        elif '01-discovery=ready, 02-handoff=waiting' not in run('check_plan.py'):
            raise AssertionError(f'{server} has no ready discovery step')
        if f'{CHILD}: 0 error(s), 0 note(s)' not in run('plan_preflight.py', plan):
            raise AssertionError(f'{server} did not report clean preflight')


class TargetPlans(unittest.TestCase):
    def ffmpeg(self):
        check_target('ffmpeg')

    def gpx(self):
        check_target('gpx')

    def mbox(self):
        check_target('mbox')

    def pandoc(self):
        check_target('pandoc')


def load_tests(loader, tests, pattern):
    # Hosted discovery has only the orchestrator and archive. An explicit
    # module run (the step gate) always requires the real target checkouts.
    if pattern is None or 'REPOS_ROOT' in os.environ:
        for server in ROUTES:
            tests.addTest(TargetPlans(server))
    return tests
