"""Exercise discovery and all eleven workflow tools with synthetic files and a restart."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


def check_fleet(live):
    """Check each public name against the installed registry, including equal-count swaps."""
    from runtime import ALLOWED, REGISTRY, public
    assert set(live['servers']) == {public(s) for s in ALLOWED}, live
    for name, tools in ALLOWED.items():
        peer = live['servers'][public(name)]
        assert 'error' not in peer and not peer['server_missing'] and not peer['unclassified'], (name, peer)
        assert peer['available'] == peer['host_enabled'] == sorted(tools), (name, peer)
    assert live['in_sync'] and live['available'] == live['enabled'] == live['registered'] == len(REGISTRY), live


async def smoke(base, full, *, clip=None):
    source, out = base / 'inputs', base / 'derivatives'
    source.mkdir()
    out.mkdir()
    (source / 'tiny.md').write_text('# Example')
    (source / 'tiny.ppm').write_bytes(b'P6\n2 1\n255\n\xff\x00\x00\x00\xff\x00')
    env = {k: v for k, v in os.environ.items() if k.startswith('ORCHESTRATOR_')}
    env['ORCHESTRATOR_STATE'] = str(base / 'state')
    command = StdioServerParameters(command=sys.executable, args=[str(Path(__file__).with_name('server.py'))],
                                    env=env, cwd=base)
    files = [{'id': 'doc', 'member': 'tiny.md', 'path': {'$param': 'doc'}}]
    zip_args = dict(items=files, destination='tiny.zip')
    steps = [
        dict(id='preview', server='archive', tool='create_zip', arguments=zip_args),
        dict(id='pack', server='archive', tool='create_zip',
             arguments=dict(zip_args, token={'$result': 'preview'})),
        dict(id='inspect', server='archive', tool='inspect_archive',
             arguments=dict(item=dict(id='zip', path={'$file': 'pack', 'path': 'tiny.zip'}))),
    ]
    if full:
        record = dict(source={'$file': 'small', 'path': 'small.png'}, destination='small.metadata.json')
        steps.extend([
            dict(id='doc', server='pandoc', tool='pandoc_convert',
                 arguments=dict(source='tiny.md', to='html5', output_file='page.html')),
            dict(id='metadata', server='file_metadata', tool='inspect_file',
                 arguments=dict(path={'$file': 'doc', 'path': 'page.html'})),
            dict(id='small', server='vips', tool='resize_image',
                 arguments=dict(input_path='tiny.ppm', output_file='small.png', scale_percent=100)),
            dict(id='image', server='vips', tool='verify_decode',
                 arguments=dict(input_path={'$file': 'small', 'path': 'small.png'})),
            dict(id='suffixes', server='file_metadata', tool='inventory_suffixes',
                 arguments=dict(directory='.')),
            dict(id='review_record', server='file_metadata', tool='preserve_metadata', arguments=record),
            dict(id='save_record', server='file_metadata', tool='preserve_metadata',
                 arguments=dict(record, preview=False, expected_preview={'$result': 'review_record'})),
            dict(id='verify_record', server='file_metadata', tool='verify_metadata_record',
                 arguments=dict(source=record['source'], record={'$file': 'save_record', 'path': record['destination']})),
            dict(id='media', server='ffmpeg', tool='list_media_formats'),
            dict(id='mail', server='mbox', tool='capabilities'),
            dict(id='routes', server='gpx', tool='list_roots'),
        ])
    if clip is not None:
        (source / 'sample.mp4').write_bytes(clip.read_bytes())
        steps.extend([
            dict(id='probe', server='ffmpeg', tool='probe', arguments=dict(input='sample.mp4')),
            dict(id='frame', server='ffmpeg', tool='generate_thumbnail', depends=['probe'],
                 arguments=dict(input='sample.mp4', timestamp_seconds=2, output='frame.jpg')),
            dict(id='dimensions', server='vips', tool='get_info',
                 arguments=dict(input_path={'$file': 'frame', 'path': 'frame.jpg'})),
        ])
    sample = dict(doc='tiny.md')

    async def call(name, /, **args):
        response = await client.call_tool(name, args)
        data = response.structured_content
        if response.is_error or not data or data.get('error'):
            raise AssertionError((name, data or str(response.content)[:300]))
        return data

    async def poll():
        for _ in range(1800):
            current = await call('workflow_status', job_id=job_id)
            if current['status'] not in ('running', 'starting'):
                return current
            await asyncio.sleep(.2)
        raise TimeoutError('workflow_status')

    async with stdio_client(command) as streams, ClientSession(*streams) as client:
        info = await client.initialize()
        tools = (await client.list_tools()).tools
        from runtime import identity
        from suite_catalog import READS, WRITES
        from suite_contract import validate
        names = READS | WRITES | {'capabilities'}
        assert sorted(t.name for t in tools) == sorted(names)
        page = await call('capabilities', contract_version=1)
        validate('discovery', page)
        assert page['server'] == 'orchestrator' and page['status'] == 'ok' and page['next_cursor'] is None
        assert {op['tool']: op['schema_digest'] for op in page['operations']} == {
            t.name: identity([t.input_schema, t.output_schema, info.protocol_version]) for t in tools}
        live = await call('discover_servers')
        print(live['enabled'], 'enabled', flush=True)
        if full:
            check_fleet(live)
        assert live['servers']['archive']['host_enabled']
        desc = await call('describe_tool', server='archive', tool='compare_archives')
        assert desc['policy']['effect'] == 'read'
        spec = dict(workflow=dict(steps=steps), parameters=sample)
        await call('validate_workflow', **spec)
        saved = await call('save_workflow', name='example', **spec)
        assert (await call('list_workflows'))['workflows'][0]['workflow_id'] == saved['workflow_id']
        plan = await call('plan_workflow', workflow_id=saved['workflow_id'], parameters=sample,
                          source_root=str(source), output_root=str(out))
        job_id = plan['job_id']
        ticket = dict(job_id=job_id, token=plan['token'])
        assert not list(out.iterdir())
        await call('run_workflow', **ticket)
        await call('cancel_workflow', job_id=job_id)
        report = await poll()
        assert report['status'] == 'cancelled', report

    async with stdio_client(command) as streams, ClientSession(*streams) as client:
        await client.initialize()
        await call('resume_workflow', **ticket)
        report = await poll()
        assert report['status'] == 'verified', report
        assert (await call('verify_workflow', job_id=job_id))['status'] == 'verified'
        assert (await call('workflow_status', job_id=job_id, result_step='pack'))['file_count'] == 1
        if clip is not None:
            dimensions = (await call('workflow_status', job_id=job_id, result_step='dimensions'))['result']
            assert (dimensions['width'], dimensions['height']) == (320, 180)
            assert clip.read_bytes() == (source / 'sample.mp4').read_bytes()
        if full:
            saved = await call('workflow_status', job_id=job_id, result_step='save_record')
            verified = await call('workflow_status', job_id=job_id, result_step='verify_record')
            assert saved['file_count'] == 1 and verified['result']['verified'] is True
            for key in ('source_sha256', 'record_sha256'):
                assert saved['result'][key] == verified['result'][key]
            print('All peer names match. Inventoried suffixes and verified the PNG metadata record.')
        target = Path(plan['output_directory']) / 'tiny.zip'
        assert target.is_file()
        target.write_bytes(b'changed')
        failed = await client.call_tool('verify_workflow', dict(job_id=job_id))
        assert failed.structured_content['error'] == 'changed', failed
        print('Discovery, 11 workflow tools, cancellation, restart, resume and tamper rejection passed.')


if __name__ == '__main__':
    with tempfile.TemporaryDirectory() as tmp:
        asyncio.run(smoke(Path(tmp).resolve(), '--fleet' in sys.argv))
