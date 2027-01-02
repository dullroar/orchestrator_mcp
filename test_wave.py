"""Check the archive contract, all reviewed seeds and the local fan-out boundary."""
from contextlib import ExitStack
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import suite_advertise as portable
from runtime import internal
from suite_contract import loads, operation, validate
from suite_discovery import discovery_signature, export_descriptors
from suite_results import project_result


ROOT = Path(__file__).resolve().parent
PLANS = ROOT / 'plans'
PLAN = PLANS / 'mcp-suite-contracts'
if not PLAN.is_dir():
    PLAN = PLANS / 'archive' / PLAN.name
ARCHIVE = PLAN / 'seeds/archive_mcp'
BASELINE = loads((ROOT / 'contracts/baseline.json').read_text(encoding='utf-8'))
PEERS = {internal(s) + '_mcp': s for s in BASELINE['revisions'] if s != 'orchestrator'}
WEBP = {
    'vips.verify_webp_pixels': '02-pixels',
    'file_metadata.inventory_webp_source': '02-inventory',
    'file_metadata.verify_webp_metadata': '02-inventory',
    'file_metadata.transfer_webp_metadata': '03-transfer',
}


def module(path):
    spec = importlib.util.spec_from_file_location(path.stem, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


wave = module(PLAN / 'tools/check_wave.py')


def fixture(name, repo='archive_mcp'):
    path = PLAN / 'seeds' / repo / 'fixtures' / (name + '.json')
    return loads(path.read_text(encoding='utf-8'))


def policy(effect, private, seconds):
    return dict(effect=effect, private=private, retryable=effect == 'read', timeout_seconds=seconds)


class Contracts(unittest.TestCase):
    def test_archive_examples(self):
        self.assertEqual(set(wave.SEEDS), PEERS.keys())
        self.assertEqual(len(PEERS), 7)
        self.assertEqual((ARCHIVE / 'fixtures/suite_advertise.py').read_bytes(),
                         (ROOT / 'suite_advertise.py').read_bytes())
        ops = fixture('descriptors')
        self.assertEqual(ops, export_descriptors('archive'))
        example = fixture('discovery')
        query = dict(contract_version=1, tool='capabilities', limit=20)
        signature = discovery_signature('archive')
        self.assertEqual((example['input_schema'], example['output_schema']), signature)
        self.assertEqual(example['protocol'], portable.REVIEWED_PROTOCOL)
        self.assertEqual(example['request'], query)
        schemas = {'capabilities': signature}
        for field, request in [('response', query), ('stale_response', dict(query, cursor='invalid'))]:
            reply = portable.page('archive', ops, schemas, portable.REVIEWED_PROTOCOL, request)
            validate('discovery', reply)
            self.assertEqual(example[field], reply)
        self.assertEqual(example['stale_request'], dict(query, cursor='invalid'))
        self.assertEqual(example['pagination'], dict(request=dict(contract_version=1, limit=1),
                         order=sorted(ops), terminal=None, expired=portable.error('archive', 'stale_cursor')))

    def test_cached_and_explicit_extraction(self):
        ops = fixture('descriptors')
        recovery = {'recover_album_spaces', 'recover_album_periods'}
        cached = {'cache_extraction_plan', 'run_extraction_job'}
        explicit = {'plan_extraction', 'extract', 'verify_extraction'}
        for tool in cached | explicit:
            fields = {o['field'] for o in ops[tool]['options']}
            self.assertTrue({'routes', 'selected'} <= fields)
            self.assertEqual(fields & recovery, recovery if tool in explicit else set())
            self.assertEqual('token' in fields, tool in {'run_extraction_job', 'extract', 'verify_extraction'})
            self.assertEqual('plan_id' in fields, tool == 'run_extraction_job')

    def check_policies(self, actual):
        expected = {r['server'] + '.' + r['tool']: r['policy'] for r in BASELINE['operations']
                    if r['server'] != 'orchestrator'}
        self.assertEqual(len(expected), 126)
        for name in ('ffmpeg', 'gpx', 'pandoc'):
            expected[name + '.capabilities'] = policy('read', False, 600)
        expected['gpx.write_kml'] = policy('write', True, 3600)
        for key in WEBP:
            expected[key] = (policy('preview', True, 7200) if key.endswith('transfer_webp_metadata')
                             else policy('read', True, 1800))
        self.assertEqual(len(expected), 134)
        self.assertEqual(json.dumps(actual, sort_keys=True), json.dumps(expected, sort_keys=True))

    def test_all_policies_and_staged_rosters(self):
        policies = fixture('policies')
        self.check_policies(policies)
        producers = {}
        for repo, server in PEERS.items():
            descriptors = fixture('descriptors', repo)
            self.assertEqual(descriptors, export_descriptors(server, seed=True))
            if server == 'gpx':
                self.assertNotIn('write_kml', descriptors)
                addition = fixture('write_kml', repo)
                self.assertEqual(addition, dict(descriptors['write_gpx'], tool='write_kml', subject='gpx.kml'))
                descriptors['write_kml'] = addition
            for name, op in descriptors.items():
                validate('operation', op)
                producers[server + '.' + name] = policy(op['effect'], op['private'], op['limits']['timeout_seconds'])
        self.assertEqual(producers, {k: v for k, v in policies.items() if k not in WEBP})
        for repo in ('vips_mcp', 'metadata_mcp'):
            for path in ('handoff.md', 'fixtures/webp-proof.schema.json', 'fixtures/webp.json'):
                self.assertEqual((ARCHIVE / path).read_bytes(), (PLAN / 'seeds' / repo / path).read_bytes())
        spec = (ARCHIVE / 'spec.md').read_text(encoding='utf-8')
        for key, rule in policies.items():
            if key in WEBP:
                server, tool = key.split('.')
                step = PLAN / 'seeds' / (internal(server) + '_mcp') / 'steps' / (WEBP[key] + '.md')
                text = step.read_text(encoding='utf-8')
                self.assertIn(tool, text)
                self.assertIn(f"private operation has a {rule['timeout_seconds']} second timeout", text)
            if key in WEBP or key == 'gpx.write_kml' or key in {
                    'ffmpeg.capabilities', 'gpx.capabilities', 'pandoc.capabilities'}:
                private = 'yes' if rule['private'] else 'no'
                self.assertIn(f"| {key} | {rule['effect']} | {private} | {rule['timeout_seconds']} |", spec)

    def test_unclassified_swap_or_changed_policy(self):
        for key, update in [('gpx.write_kml', dict(retryable=True)),
                            ('file_metadata.verify_webp_metadata', dict(timeout_seconds=7200)),
                            ('archive.list_roots', dict(private=False))]:
            policies = fixture('policies')
            policies[key].update(update)
            with self.assertRaises(AssertionError):
                self.check_policies(policies)
        policies = fixture('policies')
        policies['metadata.unknown'] = policies.pop('file_metadata.transfer_webp_metadata')
        with self.assertRaises(AssertionError):
            self.check_policies(policies)

    def test_consumer_contracts(self):
        routes = fixture('routes')
        self.assertEqual(routes['discovery'], {s: list(discovery_signature(s)) for s in PEERS.values()})
        digest = portable.schema_digest(*routes['write_kml'], portable.REVIEWED_PROTOCOL)
        self.assertEqual(digest, operation('gpx', 'write_gpx')['schema_digest'])
        self.assertEqual(digest, fixture('write_kml', 'gpx_mcp')['schema_digest'])
        self.assertEqual(routes['handoffs'], {s: fixture('handoff', s + '_mcp')
                                             for s in ('ffmpeg', 'gpx', 'mbox', 'pandoc')})
        batch = routes['handoffs']['pandoc']['batch']
        for value in (batch['native'], dict(result=batch['native'])):
            view = project_result('pandoc', 'pandoc_convert', value)
            self.assertEqual(view['status'], 'partial')
            self.assertEqual(view['items'], batch['items'])
            self.assertEqual(view['artifacts'], [])


class Local(unittest.TestCase):
    """Require the real runner and all seven peers in the named step gate."""

    def targets(self):
        self.assertEqual(len(wave.ready()), 7)
        with wave.runner() as (fanout, _), tempfile.TemporaryDirectory() as tmp:
            peers = wave.reviewed(fanout, PLAN)
            for repo in PEERS:
                with self.subTest(repo=repo):
                    # Test the policy of each target at main. Do not replace
                    # the implementation or compare platform diagnostics.
                    path = Path(tmp) / 'mcp_fs_policy.py'
                    path.write_bytes(fanout.blob(peers.root / repo, 'refs/heads/main', path.name))
                    with patch.object(sys, 'dont_write_bytecode', True):
                        fs = module(path)
                    self.check_storage(fs)
                    if repo == 'gpx_mcp':
                        snapshot = fanout.blob(peers.root / repo, 'refs/heads/main', 'tests/schemas.json')
                        self.assertEqual(loads(snapshot)['write_gpx'], fixture('routes')['write_kml'][0])

    def archive_reader(self):
        # Archive has no standalone check_plan.py for fanout.ready to run.
        with wave.runner() as (fanout, _), tempfile.TemporaryDirectory() as tmp:
            repo = wave.reviewed(fanout, PLAN).root / 'archive_mcp'
            root = Path(tmp)
            (root / '.git').mkdir()
            for name in ('controls.toml', 'memory/AGENTS.md', 'plans/AGENTS.md', 'scripts/AGENTS.md',
                         'scripts/ctx_common.py', 'scripts/build_indexes.py', 'scripts/check_context.py',
                         'scripts/controls-requirements.txt'):
                dest = root / name
                dest.parent.mkdir(exist_ok=True)
                dest.write_bytes(fanout.blob(repo, 'refs/heads/main', name))
            shutil.copytree(ARCHIVE, root / 'plans' / wave.CHILD)
            for script in ('build_indexes.py', 'check_context.py'):
                result = subprocess.run([sys.executable, '-B', 'scripts/' + script], cwd=root, timeout=30,
                                        text=True, capture_output=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertIn('ok   check_plan.py', result.stdout)
            self.assertIn(wave.CHILD, (root / 'plans/AGENTS.md').read_text(encoding='utf-8'))

    def check_storage(self, fs):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            src, out = root / 'input', root / 'output'
            src.mkdir()
            out.mkdir()
            (src / 'link').symlink_to(out, target_is_directory=True)
            with fs.scope(input_root=str(src), output_root=str(out)):
                self.assertEqual(fs.locate('item', roots=[root]), (src, Path('item')))
                self.assertEqual(fs.locate('new', output=True, roots=[root]), (out, Path('new')))
                for item in ('../escape', '//host/share', '.hidden', 'link/item', out / 'item'):
                    with self.assertRaises(fs.Denied):
                        fs.locate(item, roots=[root])
            with fs.scope(include_hidden=True), self.assertRaises(fs.Denied):
                fs.locate('.env.dev', roots=[root])
            with self.assertRaisesRegex(fs.Denied, 'hydration_required'):
                fs._attributes([(0x401400, 0x9000001a, 512)], src, dict(fs._FIELDS), False, False)

    def mutations(self):
        with wave.runner() as (fanout, _), tempfile.TemporaryDirectory() as tmp:
            plan = Path(tmp) / PLAN.name
            shutil.copytree(PLAN / 'seeds', plan / 'seeds')
            shutil.copytree(PLAN / 'waves', plan / 'waves')
            path = plan / 'waves/peers.tsv'
            manifest = path.read_text(encoding='utf-8')
            path.write_text(manifest + manifest.splitlines()[1] + '\n', encoding='utf-8')
            with self.assertRaisesRegex(fanout.FanoutError, 'duplicate repo'):
                wave.reviewed(fanout, plan)
            for old, new in [('main', 'other'), ('seeds/archive_mcp', 'seeds/gpx_mcp'), ('yes', 'no')]:
                path.write_text(manifest.replace(old, new, 1), encoding='utf-8')
                with self.assertRaisesRegex(ValueError, 'wrong target'):
                    wave.reviewed(fanout, plan)
            path.write_text(manifest, encoding='utf-8')
            for repo in PEERS:
                for step in (plan / 'seeds' / repo / 'steps').glob('*.md'):
                    original = step.read_text(encoding='utf-8')
                    for old, new in [('gate: ', 'gate: true # '), ('test_level: full', 'test_level: focused')]:
                        step.write_text(original.replace(old, new), encoding='utf-8')
                        with self.assertRaisesRegex(ValueError, 'changed seed'):
                            wave.reviewed(fanout, plan)
                    step.write_text(original, encoding='utf-8')


class Candidate(unittest.TestCase):
    """Exercise the real verifier against seven synthetic repositories only."""

    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        root = Path(stack.enter_context(tempfile.TemporaryDirectory())).resolve()
        repos, work = root / 'peers', root / 'work'
        repos.mkdir()
        work.mkdir()
        cls.settings = {'ORCHESTRATOR_' + internal(s).upper() + '_PYTHON': sys.executable
                        for s in PEERS.values()}
        stack.enter_context(patch.dict(os.environ, REPOS_ROOT=str(repos), RALPH_WORK=str(work),
                                       GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM='1',
                                       **cls.settings))
        cls.driver, _ = stack.enter_context(wave.runner())
        cls.peers = wave.reviewed(cls.driver, PLAN)
        cls.heads = {row['repo']: cls.make_target(row) for row in cls.peers.rows}

    @classmethod
    def make_target(cls, row):
        import checkpoint
        import evidence

        driver, peers = cls.driver, cls.peers
        repo = peers.root / row['repo']
        repo.mkdir()

        def commit(label):
            driver.git(repo, 'add', '.')
            driver.git(repo, '-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                       'commit', '-qm', label)
            return driver.ref(repo, 'HEAD')

        driver.git(repo, 'init', '-q', '-b', 'plan/' + wave.CHILD)
        (repo / 'server.py').write_text('# synthetic peer\n', encoding='utf-8')
        (repo / 'test-levels.toml').write_text(
            'schema_version = 1\n[levels.full]\ncommands = ["python3 -m unittest"]\n', encoding='utf-8')
        base = commit('base')
        driver.git(repo, 'branch', 'main', base)
        plan = repo / 'plans' / wave.CHILD
        shutil.copytree(PLAN / row['source'], plan)
        seed = commit('seed')
        driver.git(repo, 'branch', 'rollout/' + wave.CHILD, seed)
        tree = driver.git_text(repo, 'rev-parse', 'HEAD^{tree}')[:12]
        for path in (plan / 'steps').glob('*.md'):
            text = path.read_text(encoding='utf-8').replace('status: pending', 'status: done')
            text = text.replace('evidence: ""', f'evidence: gate passed 2027-01-01 at tree {tree} (driver-verified)')
            path.write_text(text, encoding='utf-8')
        head = commit('synthetic result')
        runtime = peers.runtime(row)
        (runtime / 'logs').mkdir(parents=True)
        for path in (plan / 'steps').glob('*.md'):
            (runtime / f'logs/gate-{path.stem}.out').write_text('synthetic\n', encoding='utf-8')
        target = checkpoint.Target(repo, head, runtime)
        command, declaration = target.digests('full')
        evidence.write_record(runtime, dict(kind='acceptance', exact=True, result='pass', level='full',
                                            tree=driver.git_text(repo, 'rev-parse', 'HEAD^{tree}'),
                                            command_digest=command, declaration_digest=declaration))
        peers.save(dict(row, path=str(repo), identity=driver.identity(repo), runtime=str(runtime),
                        worktree=str(peers.worktree(row)), base_sha=base, seed_commit=seed,
                        seed_digest=wave.SEEDS[repo.name], status='done', exit_code=0, final_sha=head,
                        gate_digest=driver.gate_digest(runtime)))
        return head

    def stage(self):
        with wave.candidates() as (settings, heads):
            self.assertEqual(heads, self.heads)
            parent = Path(settings.pop('ORCHESTRATOR_REPOS'))
            self.assertEqual(settings, self.settings)
            self.assertEqual(parent.parent, self.peers.work)
            self.assertEqual(parent.stat().st_mode & 0o077, 0)
            self.assertEqual({p.name for p in parent.iterdir()}, heads.keys())
            for repo, head in heads.items():
                path = parent / repo
                self.assertEqual(self.driver.ref(path, 'HEAD'), head)
                self.assertIsNone(self.driver.git_text(path, 'symbolic-ref', '-q', 'HEAD', allow_fail=True))
                self.assertEqual(self.driver.git_text(path, 'status', '--porcelain'), '')
        self.assertFalse(parent.exists())

    def reject(self):
        row = self.peers.rows[0]
        record = self.peers.record(row)
        for change in (dict(status='running'), dict(final_sha=record['seed_commit']),
                       dict(final_sha=record['final_sha'][:12]), dict(base_sha=record['seed_commit']),
                       dict(seed_digest='0' * 64), dict(gate_digest='0' * 64),
                       dict(runtime=str(self.peers.root))):
            with self.subTest(field=next(iter(change))):
                self.peers.save(dict(record, **change))
                try:
                    with self.assertRaises((ValueError, self.driver.FanoutError)):
                        wave.verified_heads(self.driver, self.peers)
                finally:
                    self.peers.save(record)
        with patch.dict(os.environ, RALPH_WORK=str(self.peers.root / 'work')):
            with self.assertRaisesRegex(self.driver.FanoutError, 'overlap'):
                wave.reviewed(self.driver, PLAN)
        with patch.dict(os.environ, ORCHESTRATOR_METADATA_PYTHON='python'):
            with self.assertRaisesRegex(ValueError, 'ORCHESTRATOR_METADATA_PYTHON'):
                wave.interpreters()
        with tempfile.NamedTemporaryFile(dir=record['path']):
            with self.assertRaisesRegex(self.driver.FanoutError, 'uncommitted'):
                wave.verified_heads(self.driver, self.peers)
        with ExitStack() as stack:
            ledger = self.peers.runtime(row) / 'evidence.jsonl'
            stack.callback(ledger.write_bytes, ledger.read_bytes())
            ledger.write_text('', encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'no fresh acceptance'):
                wave.verified_heads(self.driver, self.peers)


def load_tests(loader, tests, pattern):
    # Hosted discovery has only archive and the parent. The explicit step
    # gate always requires the runner, all targets and candidate staging.
    if pattern is None or 'REPOS_ROOT' in os.environ or 'RALPH_REPO' in os.environ:
        tests.addTests([Local('targets'), Local('archive_reader'), Local('mutations'),
                        Candidate('stage'), Candidate('reject')])
    return tests
