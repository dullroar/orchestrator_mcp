"""Verify the local suite with synthetic files only.

Use --wave peers for the recorded fan-out. For a release replay, set
ORCHESTRATOR_REPOS to the parent of seven clean checkouts at the published
commits in step 14. Include the baseline commits in the local Git history.
Keep the seven ORCHESTRATOR_<ID>_PYTHON settings.
Use --wave published for suite_live.py verify, suite_webp.py verify and
suite_live.py acceptance. This mode needs no wave state. It never substitutes
published copies for a missing or failed fan-out.
"""
import argparse
import asyncio
from contextlib import asynccontextmanager
from email.message import EmailMessage
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
import zlib


ROOT = Path(__file__).resolve().parent
PLAN = ROOT / 'plans/mcp-suite-contracts'
if not PLAN.is_dir():
    PLAN = ROOT / 'plans/archive' / PLAN.name


def check(ok, reason):
    if not ok:
        raise AssertionError(reason)


def candidates(wave):
    """Load the same verifier before any import of runtime or the archive host."""
    check(wave in ('peers', 'published'), 'unknown wave')
    spec = importlib.util.spec_from_file_location('check_wave', PLAN / 'tools/check_wave.py')
    loader = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(loader)
    parent = Path(os.environ['ORCHESTRATOR_REPOS']) if wave == 'published' else None
    return loader.candidates(published=parent)


def fixture(peer, name):
    from suite_contract import loads
    path = PLAN / 'seeds' / (peer + '_mcp') / 'fixtures' / (name + '.json')
    return loads(path.read_bytes())


def hashes(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob('*') if p.is_file()}


def png():
    """A small RGB fixture with only the three required chunk types."""
    def chunk(kind, payload):
        return (len(payload).to_bytes(4) + kind + payload
                + zlib.crc32(kind + payload).to_bytes(4))

    header = (3).to_bytes(4) + (2).to_bytes(4) + bytes([8, 2, 0, 0, 0])
    raw = (b'\0' + bytes([5, 50, 100]) * 3) * 2
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', header)
            + chunk(b'IDAT', zlib.compress(raw)) + chunk(b'IEND', b''))


def sources(src):
    track = b"""<gpx version="1.1" creator="fixture" xmlns="http://www.topografix.com/GPX/1/1">
<wpt lat="1" lon="2"><ele>0</ele><name>Private</name></wpt>
<trk><desc>Private</desc><trkseg>
<trkpt lat="3.25" lon="-4"><ele>-1.5</ele><time>2026-01-01T00:00:00Z</time></trkpt>
<trkpt lat="5" lon="6"/></trkseg><trkseg>
<trkpt lat="7" lon="8"/><trkpt lat="9" lon="10"><ele>11</ele></trkpt>
</trkseg></trk></gpx>"""
    (src / 'track.gpx').write_bytes(track)
    with zipfile.ZipFile(src / 'track.zip', 'x') as archive:
        archive.writestr('track.gpx', track)
    (src / 'note.md').write_text('---\ntitle: Example\n---\n\nA paragraph.\n', encoding='utf-8')
    (src / 'batch-a.md').write_text('Example', encoding='utf-8')
    (src / 'batch-b.pdf').write_bytes(b'unsupported')
    msg = EmailMessage()
    msg['Subject'] = 'Private'
    msg['Date'] = 'Thu, 01 Jan 2026 00:00:00 +0000'
    msg.set_content('Example')
    msg.add_attachment(png(), maintype='image', subtype='png', filename='small.png')
    envelope = b'From fixture Thu Jan  1 00:00:00 2026\n'
    (src / 'box.mbox').write_bytes((envelope + msg.as_bytes() + b'\n') * 2)
    # The media peer has no synthetic source generator.
    subprocess.run(['ffmpeg', '-nostdin', '-loglevel', 'error', '-n', '-f', 'lavfi', '-i',
                    'color=red:s=320x180:r=20:d=3', '-threads', '1', str(src / 'clip.mp4')],
                   check=True, timeout=30)


def file(step, path):
    return {'$file': step, 'path': path}


def step(key, server, tool, source, dest=None, **options):
    request = dict(contract_version=1, inputs=dict(source=source), options=options)
    if dest:
        request['outputs'] = dict(destination=dict(path=dest))
    return dict(id=key, server=server, tool=tool, request=request)


def examples():
    steps = []
    for peer in ('ffmpeg', 'gpx', 'mbox', 'pandoc'):
        case = fixture(peer, 'handoff')
        producer, consumer = case['producer'], case['consumer']
        producer['id'] = peer
        consumer['id'] = peer + '_check'
        consumer['request']['inputs']['source']['$file'] = peer
        if peer == 'mbox':
            # The seed tests a simulated SELECT. The live schema request omits sql.
            consumer['request']['options'] = {}
        steps.extend([producer, consumer])
    box = dict(path='box.mbox')
    message = file('message', 'first.eml')
    small = file('part', 'small.png')
    archive = [dict(id='trip', path='track.zip')]
    token = {'$result': 'review'}
    steps.extend([
        step('count', 'file_metadata', 'query_sqlite', file('mbox', 'review.sqlite'),
             sql="SELECT count(message_bytes) AS total FROM messages"),
        step('first', 'mbox', 'inspect_mbox', box, max_messages=1),
        step('second', 'mbox', 'inspect_mbox', box, max_messages=1, cursor={'$result': 'first'}),
        step('message', 'mbox', 'export_eml', box, 'first.eml', offset=0, source_id={'$result': 'first'}),
        step('mime', 'mbox', 'inspect_eml', message),
        step('part', 'mbox', 'export_attachment', message, 'small.png', index=2, source_id={'$result': 'mime'}),
        step('attachment', 'file_metadata', 'inspect_file', small),
        step('inventory', 'file_metadata', 'inventory_webp_source', small),
        step('stage', 'vips', 'convert_image', small, 'stage.webp', output_format='webp',
             webp_mode='lossless_checked', profile='preserve'),
        step('preview', 'file_metadata', 'preserve_metadata', small, 'small.metadata.json'),
        step('save', 'file_metadata', 'preserve_metadata', small, 'small.metadata.json',
             preview=False, expected_preview={'$result': 'preview'}),
        step('record', 'file_metadata', 'verify_metadata_record', small),
        step('kml', 'gpx', 'write_kml', [dict(path='track.gpx')], 'track.kml'),
        step('back', 'gpx', 'write_gpx', [file('kml', 'track.kml')], 'back.gpx'),
        step('validate', 'gpx', 'validate_gpx', [file('back', 'back.gpx')]),
        step('review', 'archive', 'plan_extraction', archive),
        step('extract', 'archive', 'extract', archive, token=token),
        dict(step('ledger', 'archive', 'verify_extraction', archive, token=token), depends=['extract']),
    ])
    by_id = {s['id']: s for s in steps}
    by_id['record']['request']['inputs']['record'] = file('save', 'small.metadata.json')
    return steps


def geometry(area):
    point = [(2, 1, 0)]
    lines = [[(-4, 3.25, -1.5), (6, 5)], [(8, 7), (10, 9, 11)]]
    kml = ET.parse(area / 'track.kml')
    coords = [[tuple(map(float, p.split(','))) for p in node.text.split()]
              for node in kml.findall('.//{*}coordinates')]
    check(coords == [point, *lines], 'KML values or boundaries')
    gpx = ET.parse(area / 'back.gpx')

    def position(node):
        ele = node.findtext('{*}ele')
        pair = float(node.attrib['lon']), float(node.attrib['lat'])
        return pair if ele is None else (*pair, float(ele))

    check([position(w) for w in gpx.findall('{*}wpt')] == point, 'waypoint')
    check([[position(p) for p in segment.findall('{*}trkpt')]
           for segment in gpx.findall('.//{*}trkseg')] == lines, 'GPX values or boundaries')
    for tree in (kml, gpx):
        check(all(tree.find('.//{*}' + k) is None for k in ('name', 'desc', 'time')), 'private geometry')


def observations(src, area, data):
    files = hashes(area)
    check(data['ffmpeg']['selected_streams'] == {'video': 0}, 'stream')
    frame = data['ffmpeg_check']
    check((frame['width'], frame['height']) == (320, 180), 'frame')
    check(data['count']['rows'] == [[2]] and data['mbox_check']['columns'] == ['name', 'type', 'sql']
          and any(r[:2] == ['messages', 'table'] for r in data['mbox_check']['rows']), 'index')
    check(not any(area.glob('review.sqlite-*')), 'open database')
    check(data['mbox']['mbox_sha256'] == hashes(src)['box.mbox'], 'mail digest')
    check(data['first']['next_cursor'] and data['second']['next_cursor'] is None
          and data['first']['messages'] == data['second']['messages'] == 1
          and data['first']['source_id'] == data['second']['source_id'] == data['message']['source_id'],
          'mail continuation')
    check(data['message']['sha256'] == files['first.eml'] == data['mime']['source_id'], 'message')
    part, = data['mime']['attachments']
    check(part['index'] == 2 and part['sha256'] == data['part']['sha256'] == files['small.png']
          == hashlib.sha256(png()).hexdigest(), 'attachment')
    check('Example' in str(data['pandoc_check']['fields']['title'])
          and '<title>Example</title>' in (area / 'note.html').read_text(encoding='utf-8'), 'document')
    check(data['inventory']['source']['sha256'] == files['small.png'] == data['record']['source_sha256']
          and data['record']['record_sha256'] == files['small.metadata.json'], 'record')
    check(data['kml']['warnings'] == ['times_omitted', 'metadata_omitted', 'grouping_omitted']
          and data['kml']['bytes'] == (area / 'track.kml').stat().st_size, 'KML warnings or size')
    validation, = data['validate']['files']
    check(validation['status'] == 'warnings' and {i['category'] for i in validation['issues']}
          == {'missing_time', 'missing_elevation'}, 'GPX validation')
    geometry(area)
    plan = data['review']
    row, = plan['rows']
    check(plan['next'] is None and plan['total'] == 1 and plan['rejected'] == 0
          and data['extract']['token'] == data['ledger']['token'] == plan['token']
          and data['ledger']['verified'] == 1 and data['ledger']['remaining'] == 0, 'ledger')
    member = plan['folder'] + '/' + row['destination']
    check(files[member] == row['sha256'] == hashes(src)['track.gpx'], 'member')
    return member


async def direct(host, src, dst, steps):
    """Run native MCP calls in order. Bind each file to its actual producer."""
    from bindings import attach_roots, compile_workflow, prepare
    from runtime import Workflow, internal
    from suite_results import project_result
    tasks, _, _ = compile_workflow(host.clients, Workflow(steps=steps))
    previous, data, pinned = {}, {}, {}
    await host.preflight('source', 'output', files=list(hashes(src)), servers=sorted(host.clients))
    for key, task in tasks.items():
        name = internal(task.server)
        args, _, _, prior = prepare(task, previous)
        for peer in ('ffmpeg', 'gpx', 'mbox', 'pandoc'):
            if key in (peer, peer + '_check'):
                expected = fixture(peer, 'handoff')['arguments' if key == peer else 'consumer_arguments']
                if key == 'mbox_check':
                    # SQLite reports no database for count(*). The metadata
                    # authorizer denies that read. Keep the exact seed case.
                    rejected = await host.clients[name][0].call_tool(task.tool, dict(expected, input_root=str(dst)))
                    check(rejected.structured_content.get('code') == 'invalid_argument', 'seed SQL refusal')
                    expected = dict(path=expected['path'])
                check(args == expected, key + ' native arguments')
        session, tools, _ = host.clients[name]
        schema = tools[task.tool].input_schema
        if prior:
            grants = await host.call(name, 'list_roots')
            check(any(dst.is_relative_to(p) for p in grants['input_roots']), key + ' grant')
        before = hashes(dst)
        check(before == pinned, 'changed derivative')
        reply = await session.call_tool(task.tool, attach_roots(schema, args, dst if prior else src, dst))
        check(not reply.is_error, key + ' direct error')
        value = reply.structured_content
        if value is None:
            value = json.loads(reply.content[0].text)
        view = project_result(task.server, task.tool, value)
        check(view['status'] in ('ok', 'preview'), key + ' direct ' + view['status'])
        pinned = hashes(dst)
        check(before.items() <= pinned.items(), key + ' replaced a derivative')
        previous[key] = dict(files=pinned.keys() - before.keys(), result=value, status=view['status'])
        data[key] = value
    member = observations(src, dst, data)
    check(member in previous['extract']['files'], 'wrong producer')
    return data, await validate_member(host, dst, member)


async def validate_member(host, dst, member):
    value = await host.call('gpx', 'validate_gpx', paths=[member], input_root=str(dst))
    row, = value['files']
    check(row['status'] == 'warnings' and row['issues'], 'extracted GPX')
    return row['issues']


async def webp_routes(host, area, data):
    """Exercise the staged read, private preview and a stale final hash. No apply."""
    from host import ToolFailure
    from runtime import identity
    from suite_results import project_result
    files = hashes(area)
    roots = dict(input_root=str(area), output_root=str(area))
    pair = dict(source='small.png', final='stage.webp', source_sha256=files['small.png'],
                final_sha256=files['stage.webp'])
    stage = await host.call('vips', 'verify_webp_pixels', **roots, **pair)
    check(project_result('vips', 'verify_webp_pixels', stage)['status'] == 'ok'
          and stage['staged']['sha256'] == pair['final_sha256'], 'stage')
    preview = await host.call('metadata', 'transfer_webp_metadata', **roots, source='small.png',
                              staged='stage.webp', destination='private.webp', preview=True,
                              record_sha256=files['small.metadata.json'], encoder=stage['encoder'],
                              pixel_reader=stage['pixel_reader'])
    check(project_result('file_metadata', 'transfer_webp_metadata', preview)['status'] == 'preview'
          and preview['preview']['inventory'] == data['inventory']['inventory']
          and preview['preview']['staged'] == stage['staged'], 'private preview')
    try:
        await host.call('metadata', 'verify_webp_metadata', **roots, **dict(pair, final_sha256='0'*64),
                        preview_sha256=identity(preview['preview']))
    except ToolFailure as exc:
        check(exc.code == 'conflict', 'unexpected WebP refusal')
    else:
        raise AssertionError('stale WebP accepted')
    check(files == hashes(area), 'preview wrote a file')


async def workflows(base, src, clients):
    from engine import prepare_host, receipt_check
    from host import Artifact
    from runtime import Host, Workflow, read
    import server
    from suite_results import project_result, public_summary

    dst, out = base / 'direct', base / 'planned'
    dst.mkdir()
    out.mkdir()
    steps = examples()
    flow = Workflow(steps=steps)
    originals = hashes(src)
    host = Host(clients, dict(source=src, output=dst), {}, base / 'state/direct')
    native, issues = await direct(host, src, dst, steps)
    check(hashes(src) == originals, 'source changed during direct calls')
    print('Native direct handoffs checked', flush=True)
    plan = await server.plan_workflow(str(src), str(out), workflow=flow)
    check(plan.get('status') == 'planned', plan.get('error', 'plan'))
    job_id = plan['job_id']
    area = Path(plan['output_directory'])
    check(not area.exists() and [(s['id'], s['server'], s['tool']) for s in plan['steps']] ==
          [(s['id'], s['server'], s['tool']) for s in steps], 'unexpected approval scope')
    report = await run_plan(plan)
    check(report['status'] == 'verified', ('planned handoff', report['steps']))
    verified = await server.verify_workflow(job_id)
    check(verified['status'] == 'verified', 'verification')
    job = base / 'state' / area.name
    data = {}
    for s in steps:
        key = s['id']
        value = read(job / ('result-' + key))
        data[key] = value
        expected = project_result(s['server'], s['tool'], native[key])
        observed = report['steps'][key]['summary']
        for field in ('status', 'item_count', 'has_more', 'warnings', 'errors'):
            check(observed[field] == public_summary(expected)[field], key + ' ' + field)
    member = observations(src, area, data)
    for path in ('frame.jpg', 'copy.gpx', 'note.html', 'first.eml', 'small.png', 'stage.webp', 'track.kml', 'back.gpx'):
        check(hashes(dst)[path] == hashes(area)[path], 'different bytes: ' + path)
    # Extraction names depend on the approved output root. Select the exact
    # receipt after verification, never a guessed path or untrusted text.
    host, manifest, _, _ = await prepare_host(job, clients, flow, str(src), str(out))
    receipt_check(host, manifest, area, True)
    producer, = (s for s in manifest.steps if s.id == 'extract')
    ref, = (Artifact.model_validate(r) for r in host.receipts['extract']['outputs']
            if r['path'] == area.name + '/' + member)
    check(await host.handoff(ref, producer, 'gpx') == area / member, 'archive handoff')
    check(await validate_member(host, area, member) == issues, 'member validation differs')
    await webp_routes(host, area, data)
    check(hashes(src) == originals, 'source changed during workflow')
    check('times_omitted' not in str(report) and 'Private' not in str(report), 'private warnings')
    print('Native planned handoffs and receipts checked', flush=True)


async def run_plan(plan):
    import server
    start = await server.run_workflow(plan['job_id'], plan['token'])
    check(start.get('status') == 'starting', 'start')
    while True:
        report = await server.workflow_status(plan['job_id'], contract_version=1)
        if report['status'] not in ('starting', 'running'):
            return report
        await asyncio.sleep(.2)


async def mixed_batch(base, src, clients):
    import server
    from runtime import Workflow, read
    from suite_results import project_result, public_summary

    args = dict(source='batch-*.*', source_is_file=True, output_file='pages', to='html5')
    direct_out = base / 'batch'
    direct_out.mkdir()
    reply = await clients['pandoc'][0].call_tool('pandoc_convert',
        dict(args, input_root=str(src), output_root=str(direct_out)))
    check(not reply.is_error, 'batch transport')
    view = project_result('pandoc', 'pandoc_convert', reply.structured_content)
    check(view['status'] == 'partial' and view['items'] == fixture('pandoc', 'handoff')['batch']['items'],
          'direct mixed batch')
    task = step('batch', 'pandoc', 'pandoc_convert', dict(glob=args['source']), to='html5')
    task['request']['outputs'] = dict(destination=dict(directory='pages'))
    consumer = step('read', 'file_metadata', 'inspect_file', file('batch', 'pages/batch-a.html'))
    for typed in (True, False):
        first = task if typed else dict(id='batch', server='pandoc', tool='pandoc_convert', arguments=args)
        flow = Workflow(steps=[first, consumer] if typed else [first])
        plan = await server.plan_workflow(str(src), str(base / 'planned'), workflow=flow)
        check(plan.get('status') == 'planned' and plan['inputs'] == 2, 'batch selection')
        report = await run_plan(plan)
        area = Path(plan['output_directory'])
        job = base / 'state' / area.name
        receipt = read(job / 'receipts')
        check(report['status'] == 'failed' and set(receipt) == {'batch'}
              and receipt['batch']['status'] == 'failed' and not receipt['batch']['outputs']
              and not (job / 'result-batch').exists(), 'unverified batch')
        check(hashes(area) == hashes(direct_out) and set(hashes(area)) == {'pages/batch-a.html'},
              'batch output')
        if typed:
            private = (await server.workflow_status(plan['job_id'], 'batch', 1))['result']
            check(private['items'] == view['items'] and private['status'] == 'partial'
                  and not private['artifacts'] and not private['details']['automatic_retry']
                  and report['steps']['batch']['summary'] == public_summary(view), 'private failure')
        else:
            check('summary' not in report['steps']['batch'], 'legacy failure')
        check('batch-a' not in str(report) and 'batch-b' not in str(report)
              and 'Written to' not in str(receipt), 'public batch detail')
        retry = await server.resume_workflow(plan['job_id'], plan['token'])
        check(retry.get('error') == 'uncertain_write', 'batch retry')
    print('Native mixed batch, legacy refusal and write hold checked', flush=True)


@asynccontextmanager
async def coordinator(base, **settings):
    from mcp import ClientSession, StdioServerParameters
    from mcp.client.stdio import stdio_client

    env = {k: v for k, v in os.environ.items() if k.startswith('ORCHESTRATOR_')}
    env.update(settings)
    params = StdioServerParameters(command=sys.executable, args=['-B', str(ROOT / 'server.py')],
                                   cwd=base, env=env)
    async with stdio_client(params) as streams, ClientSession(*streams) as session:
        info = await session.initialize()
        yield session, info


def check_listing(server, tools, info):
    from runtime import identity
    from suite_advertise import REVIEWED_PROTOCOL
    from suite_catalog import operation
    from suite_contract import _rows
    from suite_discovery import discovery_signature, export_descriptors

    expected = export_descriptors(server)
    check(tools.keys() == expected.keys(), server + ' listing')
    check(info.protocol_version == REVIEWED_PROTOCOL, 'protocol')
    cap = tools['capabilities']
    check((cap.input_schema, cap.output_schema) == discovery_signature(server), server + ' selector')
    for name, spec in tools.items():
        row = _rows()[server, name]
        digest = identity([spec.input_schema, spec.output_schema, info.protocol_version])
        actual = operation(server, spec, info.server_info.version, digest, row['policy'])
        check(actual == row and digest == expected[name]['schema_digest'], server + '.' + name)


async def pages(server, session, request=None):
    from suite_contract import validate
    from suite_discovery import export_descriptors
    from suite_results import project_result

    expected = export_descriptors(server)
    query = dict(request) if request is not None else dict(contract_version=1, limit=3)
    seen, rows = set(), []
    while True:
        reply = await session.call_tool('capabilities', query)
        data = reply.structured_content
        if data is None:
            data = json.loads(reply.content[0].text)
        validate('discovery', data)
        view = project_result(server, 'capabilities', data, seen_cursors=seen)
        check(not reply.is_error and view['status'] == 'ok' and not data['warnings']
              and 0 < len(data['operations']) <= query['limit'], server + ' discovery')
        rows.extend(data['operations'])
        cursor = view['next_cursor']
        if cursor is None:
            break
        check(len(rows) < len(expected) and cursor not in seen, server + ' cursor')
        seen.add(cursor)
        query['cursor'] = cursor
    check(rows == [expected[k] for k in sorted(expected)], server + ' descriptors')
    if request is None:
        reply = await session.call_tool('capabilities', dict(query, cursor='invalid'))
        check('stale_cursor' in str(reply), server + ' expired cursor')
    return rows, len(seen) + 1


async def discover(base, clients, heads):
    from dataclasses import asdict
    from host import Host, _tools
    from runtime import REGISTRY, public
    from smoke import check_fleet
    from suite_contract import _rows
    from suite_discovery import export_descriptors

    policies = fixture('archive', 'policies')
    actual = {public(s) + '.' + t: dict(asdict(p), retryable=p.retryable) for (s, t), p in REGISTRY.items()}
    check(len(actual) == 134 and actual == policies ==
          {s+'.'+t: r['policy'] for (s, t), r in _rows().items() if s != 'orchestrator'}, 'policy')
    host = Host(clients, {}, {}, base / 'state/discovery')
    async with coordinator(base) as (parent, info):
        check_listing('orchestrator', await _tools(parent), info)
        await pages('orchestrator', parent)
        live = (await parent.call_tool('discover_servers', {})).structured_content
        check_fleet(live)
        for name, (session, tools, info) in clients.items():
            owner = public(name)
            for diag in (clients.diagnostics[name], live['servers'][owner]):
                check(diag['revision_status'] == 'clean' and diag['revision'] == heads[name + '_mcp'],
                      owner + ' revision')
            check_listing(owner, tools, info)
            await pages(owner, session)
            expected = export_descriptors(owner)
            for tool, spec in tools.items():
                pair = owner + '.' + tool
                selected = await host.call(name, 'capabilities', contract_version=1, tool=tool, limit=20)
                check(selected == dict(contract_version=1, server=owner, status='ok', operations=[expected[tool]],
                                       next_cursor=None, warnings=[]), pair + ' host selector')
                reply = await parent.call_tool('describe_tool', dict(server=owner, tool=tool))
                desc = reply.structured_content
                check(not reply.is_error and desc == dict(server=owner, tool=tool, description=spec.description,
                      input_schema=spec.input_schema, output_schema=spec.output_schema,
                      version=info.server_info.version, schema_digest=expected[tool]['schema_digest'],
                      policy=asdict(REGISTRY[name, tool]), discovery=selected), pair + ' description')
            print(owner, len(tools), 'native schemas, selectors and descriptions checked', flush=True)


async def legacy(base, repos):
    """Replay the original peer listings from commits. Never use a live working tree."""
    from runtime import commands, fleet, internal, public, identity
    from suite_contract import _catalog, indexed
    from suite_discovery import read_peer
    baseline = _catalog(True)
    before = indexed(baseline)
    old = base / 'legacy'
    old.mkdir()
    pins = {}
    for owner, revision in baseline['revisions'].items():
        if owner == 'orchestrator':
            continue
        name = internal(owner)
        pins[name] = revision
        target = old / (name + '_mcp')
        for command in (['init', '-q', target],
                        ['-C', target, 'fetch', '-q', '--no-tags', '--depth=1', repos / target.name, revision],
                        ['-C', target, 'checkout', '--quiet', '--detach', revision]):
            subprocess.run(['git', '--no-replace-objects', *command], check=True, timeout=60)
    async with fleet(commands(old, pins), {}, base, timeout=120, pins=pins) as clients:
        actual = {}
        for name, (_, tools, info) in clients.items():
            owner = public(name)
            result = await read_peer(clients, name)
            check(result['status'] == 'ok' and result['warnings'] == ['legacy_schema']
                  and [op['tool'] for op in result['operations']] == sorted(tools), owner + ' legacy')
            for tool, spec in tools.items():
                actual[owner, tool] = identity([spec.input_schema, spec.output_schema, info.protocol_version])
        check(len(actual) == 126 and actual == {k: r['schema_digest'] for k, r in before.items()
                                                if k[0] != 'orchestrator'}, 'original roster')
    print('Native legacy discovery checked for 126 routes', flush=True)


async def verify(heads, repos, *, acceptance=False):
    from runtime import ALLOWED, connect, state_root
    from smoke import smoke
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        os.environ['ORCHESTRATOR_STATE'] = str(base / 'state')
        state_root()
        src = base / 'source'
        src.mkdir()
        sources(src)
        original = hashes(src)
        async with asyncio.timeout(1200):
            await legacy(base, repos)
            if acceptance:
                from test_suite_examples import old_host
                old_host(base / 'legacy/archive_mcp')
            async with coordinator(base, ORCHESTRATOR_GPX_PYTHON=str(base / 'absent')) as (parent, _):
                report = (await parent.call_tool('discover_servers', {})).structured_content
                check(not report['in_sync'] and {s for s, row in report['servers'].items()
                                                if 'error' in row} == {'gpx'}
                      and len(report['servers']) == 7 and not report['servers']['gpx']['host_enabled'],
                      'missing peer')
                print('Unavailable case checked: GPX offline, six peers online', flush=True)
            async with connect(ALLOWED, base) as clients:
                await discover(base, clients, heads)
                if acceptance:
                    from test_suite_examples import live_examples
                    await live_examples(base, clients)
                await workflows(base, src, clients)
                await mixed_batch(base, src, clients)
            check(hashes(src) == original, 'changed original')
            replay = base / 'smoke'
            replay.mkdir()
            await smoke(replay, True, clip=src / 'clip.mp4')


def replay(heads, repos, *, acceptance=False):
    """Run only in a fresh interpreter with the candidate environment."""
    import unittest

    names = [
        'test_suite_live', 'test_suite_discovery.Peer', 'test_suite_catalog.Discovery',
        'test_suite_workflow.Composition', 'test_engine.Jobs.test_dispatch_every_registered_pair',
    ]
    if acceptance:
        names.extend(['test_suite_examples', 'test_suite_discovery.Local.test_mcp_round_trip',
                      'test_suite_arguments', 'test_suite_results',
                      'test_result_coverage', 'test_engine.Jobs.test_approval_lock_output_and_private_results',
                      'test_engine.Jobs.test_no_source_output_or_state_overlap'])
    checks = unittest.TestSuite()
    for name in names:
        cases = unittest.defaultTestLoader.loadTestsFromName(name)
        check(cases.countTestCases(), 'missing checks: ' + name)
        checks.addTests(cases)
    results = unittest.TextTestRunner().run(checks)
    check(results.wasSuccessful() and results.testsRun and not results.skipped, 'required checks')
    print('Simulated routes and negative checks:', results.testsRun, flush=True)
    asyncio.run(verify(heads, Path(repos), acceptance=acceptance))
    if acceptance:
        import suite_webp
        suite_webp.replay(heads)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['verify', 'acceptance'])
    parser.add_argument('--wave', required=True, choices=['peers', 'published'])
    args = parser.parse_args()
    repos = os.environ['REPOS_ROOT' if args.wave == 'peers' else 'ORCHESTRATOR_REPOS']
    with candidates(args.wave) as (settings, heads):
        print(args.wave, json.dumps(heads, sort_keys=True), flush=True)
        subprocess.run([sys.executable, '-B', '-c',
                        'import json, sys, suite_live; suite_live.replay(json.loads(sys.argv[1]), '
                        'sys.argv[2], acceptance=sys.argv[3] == "acceptance")',
                        json.dumps(heads), repos, args.command], env=dict(os.environ, **settings), cwd=ROOT,
                       check=True, timeout=1650 if args.command == 'acceptance' else 1350)


if __name__ == '__main__':
    main()
