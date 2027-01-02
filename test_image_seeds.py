"""Check the portable fixtures and the actual image peer plan readers."""
import ast
from copy import deepcopy
from functools import cache
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tempfile
import tomllib
import unittest

import suite_advertise as portable
from scripts.plan_preflight import read_plan
from suite_contract import loads, validate
from suite_discovery import discovery_signature, export_descriptors
from test_webp_proof import approve, tagged_still
from webp_proof import verify_webp


ROOT = Path(__file__).resolve().parent
PLANS = ROOT / 'plans'
PLAN = 'mcp-suite-contracts'
SEEDS = (PLANS / PLAN if (PLANS / PLAN).is_dir() else PLANS / 'archive' / PLAN) / 'seeds'
CHILD = 'suite-contracts-v1'
PEERS = {'vips_mcp': 'vips', 'metadata_mcp': 'file_metadata'}


def discovery_fixture(server):
    inputs, output = discovery_signature(server)
    protocol = portable.REVIEWED_PROTOCOL
    descriptors = export_descriptors(server, seed=True)
    query = dict(contract_version=1, tool='capabilities', limit=20)
    schemas = {'capabilities': (inputs, output)}

    def reply(request):
        page = portable.page(server, descriptors, schemas, protocol, request)
        validate('discovery', page)
        return page

    # Use a malformed cursor for replay. Valid cursors belong to one process.
    stale = dict(query, cursor='invalid')
    return dict(protocol=protocol, input_schema=inputs, output_schema=output,
                request=query, response=reply(query), stale_request=stale,
                stale_response=reply(stale))


@cache
def proof_fixture():
    proof, host = tagged_still()
    # Publish only a placeholder for the private native token digest.
    proof['preview']['token_sha256'] = '0' * 64
    approve(proof, host)
    examples = {}
    for case in ('tagged_still', 'missing_readback', 'pixel_only', 'sidecar_only', 'title_only'):
        record = deepcopy(proof)
        embedded = record['embedded']
        if case == 'missing_readback':
            del record['embedded']
        elif case == 'pixel_only':
            embedded['status'] = 'unavailable'
            record['source_record']['status'] = 'unavailable'
        elif case == 'sidecar_only':
            embedded['origin'] = 'sidecar'
        elif case == 'title_only':
            inventory = embedded['inventory']
            inventory['blocks']['exif'] = 'absent'
            for field in inventory['fields'].keys() - {'title'}:
                inventory['fields'][field] = 'absent'
        examples[case] = verify_webp(record, **host)
    return dict(tagged_still=proof, host=host, public=examples)


DISCOVERY = '01-discovery'
PIXELS = '02-pixels'
INVENTORY = '02-inventory'
TRANSFER = '03-transfer'
STEPS = {'vips_mcp': (DISCOVERY, PIXELS), 'metadata_mcp': (DISCOVERY, INVENTORY, TRANSFER)}
RUN = 'PYTHONPATH=tests python3 -m unittest -v '
GATES = {
    DISCOVERY: 'python3 scripts/build_indexes.py && ' + RUN + 'test_suite_discovery test_tool_contract',
    PIXELS: RUN + 'test_webp_pixels test_suite_discovery test_tool_contract '
            'test_core_workflows.CoreWorkflowsTest.test_checked_webp '
            'test_core_workflows.CoreWorkflowsTest.test_long_gif_inspection '
            'test_decode.Integrity.test_checked_webp_requires_all_samples',
    INVENTORY: RUN + 'test_webp_inventory test_suite_discovery test_tool_contract '
               'test_transfer.Transfer.test_ordered_records_byte_verification_and_stale_preview '
               'test_transfer.Transfer.test_webp_label',
    TRANSFER: RUN + 'test_webp_transfer test_webp_inventory test_suite_discovery test_tool_contract test_transfer',
}
REQUIREMENTS = {DISCOVERY: 'R1, R2', PIXELS: 'R2, R3', INVENTORY: 'R2, R3', TRANSFER: 'R2, R3, R4'}
CATALOG = {'mcp_tools/descriptors.json', 'tests/test_suite_discovery.py'}
SNAPSHOT = 'tests/test_tool_contract.py'
SCOPES = {
    DISCOVERY: CATALOG | {'plans/AGENTS.md', 'server.py', 'mcp_tools/suite_advertise.py',
                          'tests/fixtures/discovery.json', 'tests/fixtures/webp.json',
                          'tests/fixtures/webp-proof.schema.json'},
    PIXELS: CATALOG | {SNAPSHOT, 'mcp_tools/contracts.py', 'mcp_tools/boundary.py',
                       'mcp_tools/worker.py', 'tests/test_webp_pixels.py'},
    INVENTORY: CATALOG | {SNAPSHOT, 'server.py', 'mcp_tools/webp_inventory.py', 'tests/test_webp_inventory.py'},
    TRANSFER: CATALOG | {SNAPSHOT, 'server.py', 'mcp_tools/webp_transfer.py', 'tests/test_webp_transfer.py'},
}


def read(path):
    return path.read_text(encoding='utf-8')


def run(root, *args):
    completed = subprocess.run(args, cwd=root, capture_output=True, text=True, timeout=30)
    if completed.returncode:
        raise AssertionError(f'{args} failed: {completed.stdout}{completed.stderr}')
    return completed.stdout


class ImageSeeds(unittest.TestCase):
    def test_generated_fixtures(self):
        expected = proof_fixture()
        for case, result in expected['public'].items():
            self.assertEqual(result['decision'], 'eligible_for_review' if case == 'tagged_still' else 'hold')
        for repo, server in PEERS.items():
            with self.subTest(repo=repo):
                fixtures = SEEDS / repo / 'fixtures'
                self.assertEqual(read(fixtures / 'suite_advertise.py'), read(ROOT / 'suite_advertise.py'))
                self.assertEqual(read(fixtures / 'webp-proof.schema.json'),
                                 read(ROOT / 'contracts/webp-proof.schema.json'))
                for name, data in [('webp', expected), ('discovery', discovery_fixture(server)),
                                   ('descriptors', export_descriptors(server, seed=True))]:
                    # Compare JSON types as well as values (True == 1 in Python).
                    actual = loads(read(fixtures / (name + '.json')))
                    self.assertEqual(json.dumps(actual, sort_keys=True), json.dumps(data, sort_keys=True), name)

    def check_plan(self, repo, plan):
        steps = read_plan(plan)
        self.assertEqual(tuple(steps), STEPS[repo])
        previous = ()
        for name, step in steps.items():
            scope = SCOPES[name]
            if name == DISCOVERY:
                scope = scope | ({SNAPSHOT, 'mcp_tools/contracts.py'} if repo == 'vips_mcp'
                                 else {'mcp_tools/boundary.py'})
            self.assertCountEqual(step.touches, scope)
            self.assertEqual(step.gate, GATES[name])
            self.assertEqual(step.depends_on, previous)
            self.assertEqual((step.status, step.lane), ('pending', 'none'))
            previous = (name,)
            text = read(plan / 'steps' / (name + '.md'))
            header = text.split('---\n', 2)[1].splitlines()
            self.assertCountEqual([line.split(':')[0] for line in header if not line.startswith(' ')],
                                  ['id', 'status', 'depends_on', 'touches', 'lane', 'gate', 'requirements',
                                   'test_level', 'claimed_by', 'claimed_at', 'evidence'])
            for key, value in [('requirements', f'[{REQUIREMENTS[name]}]'), ('test_level', 'full'),
                               ('claimed_by', '""'), ('claimed_at', '""'), ('evidence', '""')]:
                self.assertEqual([line for line in header if line.startswith(key + ':')], [f'{key}: {value}'])
            self.assertIn('Keep the gate, scope and existing assertions intact. Add no permissions.', text)

        contract = ' '.join(read(plan / 'handoff.md').split())
        for rule in (
            'If safe staging is unavailable, return `hold` before dispatch.',
            'Never widen a grant or combine roots. Never modify, replace or remove an original.',
            'Run both readers again on the source and the final WebP after the last write.',
            'Use readers independent of the encoder and writer.',
            'On apply require `preview=false`, the exact token as `expected_preview` and the saved '
            '`preview_sha256`. Recompute both.',
            'Only all seven verified scopes can yield `eligible_for_review`.',
            'Pixel-only success, sidecar only and selected XMP alone must each give `hold`.',
            'file_metadata.inventory_webp_source(source)',
            'vips.verify_webp_pixels(source, final, source_sha256, final_sha256, preview_sha256?)',
            'file_metadata.verify_webp_metadata(source, final, source_sha256, final_sha256, preview_sha256)',
            'file_metadata.transfer_webp_metadata(source, staged, destination, record_sha256, encoder, '
            'pixel_reader, preview=true, expected_preview?, preview_sha256?)',
        ):
            self.assertIn(rule, contract)
        spec = ' '.join(read(plan / 'spec.md').split())
        self.assertIn('Preserve every existing assertion and negative case.', spec)
        if repo == 'vips_mcp':
            self.assertIn('Keep lossless_checked metadata-free', spec)
            self.assertIn('Check all RGBA8 samples including transparent RGB.', spec)
            self.assertIn('Preserve the page-zero GIF inspection exception and the 32-page limit.',
                          read(plan / 'steps/02-pixels.md'))
        else:
            self.assertIn('Reject missing fractions, changed offsets, lost GPS, duplicate XMP, '
                          'conflicting tags, reordered keywords, extra tags, unreadable data, '
                          'IPTC, ICC, thumbnails, motion, animation, unknown or ancillary data.', spec)
            self.assertIn('Use an independent reader to reopen the actual final WebP.',
                          read(plan / 'steps/02-inventory.md'))
            self.assertIn('Reopen with the independent reader from step 02.',
                          read(plan / 'steps/03-transfer.md'))

    def test_complete_steps_and_paired_contract(self):
        self.assertEqual(read(SEEDS / 'vips_mcp/handoff.md'), read(SEEDS / 'metadata_mcp/handoff.md'))
        for repo in PEERS:
            with self.subTest(repo=repo):
                self.check_plan(repo, SEEDS / repo)

    def test_reject_mutated_seeds(self):
        for repo in PEERS:
            last = STEPS[repo][-1]
            step = f'steps/{last}.md'
            for path, old, new in (
                ('handoff.md', 'Run both readers again', 'Trust the writer'),
                ('handoff.md', 'Only all seven verified scopes', 'Verified pixels alone'),
                ('handoff.md', 'Never widen a grant or combine roots.', 'Allow a second root.'),
                ('handoff.md', 'the exact token as', 'any token as'),
                (step, '  - tests/test_tool_contract.py', '  - tests/**'),
                ('spec.md', 'Preserve every existing assertion', 'Relax any existing assertion'),
                (step, GATES[last], GATES[last] + ' || true'),
                (step, 'test_level: full', 'test_level: regression'),
            ):
                with self.subTest(repo=repo, change=new), tempfile.TemporaryDirectory() as tmp:
                    copy = shutil.copytree(SEEDS / repo, Path(tmp) / CHILD)
                    file = copy / path
                    self.assertIn(old, read(file))
                    file.write_text(read(file).replace(old, new), encoding='utf-8')
                    with self.assertRaises(AssertionError):
                        self.check_plan(repo, copy)

    # The focused gate requires both targets and the runner. Ordinary hosted
    # discovery has only the coordinator and archive checkouts.
    @unittest.skipUnless(__name__ in sys.argv or 'REPOS_ROOT' in os.environ or 'RALPH_REPO' in os.environ,
                         'Target integration needs REPOS_ROOT and RALPH_REPO. Run the focused gate locally.')
    def test_target_readers_and_first_ready_step(self):
        picker = Path(os.environ['RALPH_REPO']) / 'lib/pick_step.py'
        for repo in PEERS:
            with self.subTest(repo=repo), tempfile.TemporaryDirectory() as tmp:
                target = Path(os.environ['REPOS_ROOT']) / repo
                root = Path(tmp)
                # Match the fan-out runner. Do not include untracked files or
                # run a target script in the canonical checkout.
                snapshot = subprocess.check_output(['git', 'archive', '--format=tar', 'refs/heads/main'],
                                                   cwd=target, timeout=30)
                with tarfile.open(fileobj=io.BytesIO(snapshot)) as archive:
                    archive.extractall(root, filter='data')
                plan = shutil.copytree(SEEDS / repo, root / 'plans' / CHILD)
                check = run(root, sys.executable, '-B', 'scripts/check_plan.py', '.')
                self.assertIn(f'plans/{CHILD}: {DISCOVERY}=ready', check)
                preflight = run(root, sys.executable, '-B', 'scripts/plan_preflight.py', f'plans/{CHILD}')
                self.assertIn('0 error(s), 0 note(s)', preflight)
                ready = run(root, sys.executable, '-I', str(picker), 'ready', str(plan), '--max', '2')
                self.assertEqual(json.loads(ready)['id'], DISCOVERY)
                run(root, sys.executable, '-B', 'scripts/build_indexes.py', '.')
                self.assertIn(f'{CHILD}/plan.md', read(root / 'plans/AGENTS.md'))
                levels = tomllib.loads(read(root / 'test-levels.toml'))['levels']
                self.assertIn('bash scripts/test_docker.sh', levels['full']['commands'])
                self.assertIn('COPY . .', read(root / 'Dockerfile'))
                if repo == 'metadata_mcp':
                    for directory in ('mcp_tools', 'tests'):
                        self.assertIn(f'!{directory}/**', read(root / '.dockerignore'))
                self.assertIn('discover -s tests', read(root / 'scripts/test_docker.sh'))
                owner = 'SCHEMAS' if repo == 'vips_mcp' else 'TOOLS'
                tree = ast.parse(read(root / SNAPSHOT))
                catalog, = [ast.literal_eval(node.value) for node in tree.body
                            if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
                            and node.targets[0].id == owner]
                self.assertEqual(set(catalog), set(loads(read(plan / 'fixtures/descriptors.json'))))


if __name__ == '__main__':
    unittest.main()
