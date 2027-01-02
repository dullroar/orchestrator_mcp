"""Read the guide itself. Only the acceptance command starts the seven peers."""
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest

from bindings import compile_workflow
from host import _tools
from runtime import Host, REPOS, Workflow, internal, public
from suite_catalog import compare, qualified
from suite_contract import _catalog, _rows, indexed, loads, validate
from suite_discovery import LEGACY
from suite_live import PLAN, ROOT, check, coordinator, hashes, pages, png, run_plan
from suite_results import project_result
from test_suite_arguments import compile_example
from test_webp_proof import tagged_still
from webp_proof import verify_webp


def guide():
    text = (ROOT / 'docs/suite-contracts.md').read_text(encoding='utf-8')
    query, native, typed = map(loads, re.findall(r'```json\n(.*?)\n```', text, re.S))
    validate('discovery_request', query)
    return query, native, typed


# Fixed local prompts in records/acceptance.md. For each intent, filter the
# matching names by a native required field or the v1 subject. Keep the
# expected qualified route separate from the selector and the guide.
TASKS = {
    # ID       name fragment           field                subject                expected
    'stills': ('create_contact_sheet', 'input_paths',       'image.contact_sheet', 'vips.create_contact_sheet'),
    'video':  ('create_contact_sheet', 'input',             'video.contact_sheet', 'ffmpeg.create_contact_sheet'),
    'thumb':  ('thumbnail',            'width',             'image.thumbnail',     'vips.thumbnail'),
    'frame':  ('thumbnail',            'timestamp_seconds', 'video.thumbnail',     'ffmpeg.generate_thumbnail'),
    'directory': ('export_metadata_csv', 'directory',       'file.metadata_csv',   'file_metadata.export_metadata_csv'),
    'mail':   ('export_metadata_csv',  'path',              'mailbox.metadata_csv', 'mbox.export_metadata_csv'),
    'first':  ('inspect_mbox',         'path',              'mail.mailbox',        'mbox.inspect_mbox'),
    'webp':   ('inspect_file',         'path',              'file.context',        'file_metadata.inspect_file'),
}
AMBIGUOUS = ('create_contact_sheet', 'export_metadata_csv', 'thumbnail', 'list_roots', 'capabilities')


def select(listing, fragment, hint=None):
    choices = [key for key, facts in listing.items()
               if fragment in key[1] and (hint is None or hint in facts)]
    return '.'.join(choices[0]) if len(choices) == 1 else 'clarify'


def score(mode, listing, steps, calls):
    routes = {s['id']: s['server'] + '.' + s['tool'] for s in steps}
    for key, (fragment, field, subject, expected) in TASKS.items():
        first = select(listing, fragment, field if mode == 'native' else subject)
        check(first == expected == routes[key], mode + ' first route: ' + key)
    for fragment in AMBIGUOUS:
        check(sum(fragment in t for _, t in listing) > 1 and select(listing, fragment) == 'clarify',
              mode + ' ambiguous: ' + fragment)
    proof, host = tagged_still()
    del proof['embedded']
    check(verify_webp(proof, **host)['decision'] == 'hold', mode + ' unsafe WebP choice')
    print(mode, len(TASKS), 'first routes correct,', len(steps), 'valid steps,', calls,
          'extra discovery calls,', len(AMBIGUOUS), 'clarifications, WebP hold', flush=True)


class Examples(unittest.TestCase):
    def test_guide(self):
        query, native, typed = guide()
        self.assertEqual(query, dict(contract_version=1, limit=20))
        prior = []
        for old, new in zip(Workflow(**native['workflow']).steps, Workflow(**typed['workflow']).steps, strict=True):
            self.assertIsNone(old.request)
            self.assertIsNotNone(new.request)
            task = compile_example(new.model_dump(), *prior)
            self.assertEqual(task, compile_example(old.model_dump(), *prior))
            prior.append(task)
        expected = {key: row[-1] for key, row in TASKS.items()}
        expected.update(zip='archive.inspect_archive', track='gpx.inspect_gpx',
                        page='pandoc.pandoc_convert', second='mbox.inspect_mbox')
        self.assertEqual({t.id: t.server + '.' + t.tool for t in prior}, expected)
        self.assertEqual({t.server for t in prior}, set(_catalog(True)['revisions']) - {'orchestrator'})
        args = {t.id: t.arguments for t in prior}
        self.assertEqual(args['directory'], dict(directory='images', destination='files.csv', preview=True))
        self.assertEqual(args['second'], dict(path='box.mbox', max_messages=1, cursor={'$result': 'first'}))

    def test_selector_requires_one_match(self):
        rows = {('a', 'thumbnail'): ['width'], ('b', 'generate_thumbnail'): ['timestamp_seconds']}
        self.assertEqual(select(rows, 'thumbnail'), 'clarify')
        self.assertEqual(select(rows, 'thumbnail', 'width'), 'a.thumbnail')
        self.assertEqual(select(rows, 'thumbnail', 'other'), 'clarify')
        rows['c', 'thumbnail'] = ['width']
        self.assertEqual(select(rows, 'thumbnail', 'width'), 'clarify')

    def test_active_and_archived_plan(self):
        fixture = Path('seeds/gpx_mcp/fixtures/handoff.json')
        for parent in ('plans', 'plans/archive'):
            with tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp).resolve()
                plan = root / parent / PLAN.name
                (plan / fixture).parent.mkdir(parents=True)
                shutil.copyfile(PLAN / fixture, plan / fixture)
                script = shutil.copyfile(ROOT / 'suite_live.py', root / 'suite_live.py')
                module = runpy.run_path(str(script))
                self.assertEqual(module['PLAN'], plan)
                self.assertEqual(module['fixture']('gpx', 'handoff'), loads((PLAN / fixture).read_bytes()))


def old_host(archive):
    """Run the original archive registry checker against the current servers."""
    result = subprocess.run([sys.executable, '-B', str(archive / 'verify_registry.py'), str(REPOS)],
                            cwd=archive, text=True, capture_output=True, timeout=120)
    added = _rows().keys() - indexed(_catalog(True)).keys()
    expected = ['134 discovered; 126 enabled'] + sorted(
        f'unclassified {internal(s)} {t}' for s, t in added if s != 'orchestrator')
    check(result.returncode == 1 and result.stdout.splitlines() == expected, 'old registry mismatch')
    print('Original host rejected eight unclassified routes', flush=True)


def stale_client(clients):
    cached = {}
    for (owner, tool), row in indexed(_catalog(True)).items():
        if owner != 'orchestrator':
            cached.setdefault(owner, {})[tool] = row['schema_digest']
    enabled = {(public(s), t) for s, diag in clients.diagnostics.items() for t in diag['host_enabled']}
    current = _catalog()
    report = compare(current, enabled, {}, [], baseline=current, client=cached)
    missing = enabled - {(s, t) for s in cached for t in cached[s]}
    check(len(missing) == 8 and report['client'] == 'mismatch' and report['problems'] == dict(
        client_missing=qualified(missing), client_schema_changed=sorted(s + '.capabilities' for s in LEGACY)),
        'stale direct client')
    print('Cached client missing eight routes and four changed schemas. External client unknown.', flush=True)


async def live_examples(base, clients):
    import server
    query, native, typed = guide()
    stale_client(clients)
    src, dst = base / 'guide-input', base / 'guide-output'
    src.mkdir()
    dst.mkdir()
    for name in ('track.zip', 'track.gpx', 'clip.mp4', 'note.md', 'box.mbox'):
        shutil.copyfile(base / 'source' / name, src / name)
    (src / 'images').mkdir()
    for name in ('a.png', 'b.png'):
        (src / 'images' / name).write_bytes(png())
    original = hashes(src)
    host = Host(clients, dict(source=src, output=dst), {}, base / 'state/guide')
    listings, subjects, calls = {}, {}, 0
    async with coordinator(base) as (parent, _):
        servers = {public(name): (session, tools) for name, (session, tools, _) in clients.items()}
        servers['orchestrator'] = parent, await _tools(parent)
        for owner, (session, tools) in servers.items():
            listings.update({(owner, t): spec.input_schema.get('required', []) for t, spec in tools.items()})
            rows, count = await pages(owner, session, query)
            subjects.update({(owner, row['tool']): [row['subject']] for row in rows})
            calls += count
            if owner in LEGACY:
                value = await host.call(internal(owner), 'capabilities')
                check('contract_version' not in value and
                      project_result(owner, 'capabilities', value)['status'] == 'ok', owner + ' legacy call')
        check(listings.keys() == subjects.keys() == _rows().keys(), 'guide discovery')
        compiled = []
        for mode, example, listing, extra in [('native', native, listings, 0), ('v1', typed, subjects, calls)]:
            reply = await parent.call_tool('validate_workflow', example)
            check(not reply.is_error and reply.structured_content['status'] == 'valid', mode + ' public parser')
            flow = Workflow(**example['workflow'])
            tasks, _, _ = compile_workflow(clients, flow)
            compiled.append(tasks)
            score(mode, listing, example['workflow']['steps'], extra)
        check(compiled[0] == compiled[1], 'guide arguments differ')

    # Both forms compiled to identical calls. Approve only the synthetic v1 job.
    plan = await server.plan_workflow(str(src), str(dst), workflow=Workflow(**typed['workflow']))
    check(plan.get('status') == 'planned' and plan['inputs'] == len(original)
          and not any(dst.iterdir()) and not any(s['retries'] for s in plan['steps']), 'guide plan')
    report = await run_plan(plan)
    check(report['status'] == 'verified', ('guide job', report['steps']))
    steps = report['steps']
    check(steps['first']['summary']['has_more'] and not steps['second']['summary']['has_more']
          and steps['directory']['summary']['status'] == 'preview', 'guide results')
    check(hashes(src) == original and set(hashes(Path(plan['output_directory']))) ==
          {'note.html', 'grid.png', 'frames.png', 'thumb.png', 'frame.jpg', 'headers.csv'}, 'guide writes')
    print('Guide peer calls checked, no unsafe writes', flush=True)
