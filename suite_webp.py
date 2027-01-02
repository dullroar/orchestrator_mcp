"""Replay the private WebP handoff on pinned peers. Never promote a file."""
import argparse
import asyncio
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from suite_live import ROOT, candidates, check, check_listing


def create(path, data):
    with path.open('xb') as stream:
        stream.write(data)


def measure(path):
    info = path.lstat()
    check(path.resolve(strict=True) == path and path.is_file() and info.st_nlink == 1,
          'unsafe file')
    return dict(size=info.st_size, sha256=sha256(path.read_bytes()).hexdigest())


def identity(ref):
    return dict(size=ref.size, sha256=ref.sha256)


@contextmanager
def pair(host, source, other):
    """Copy two pinned artifacts into a fresh single-root scope. Check both again on exit."""
    root = Path(tempfile.mkdtemp(dir=host.roots['pairs']))
    refs = (source, other)
    for ref in refs:
        path = ref.verify(host.roots)
        check(path.stat().st_nlink == 1 and path.name == ref.path, 'unsafe input')
        create(root / ref.path, path.read_bytes())

    def verify():
        for ref in refs:
            check(measure(root / ref.path) == identity(ref) == measure(ref.verify(host.roots)),
                  'changed pair')

    async def invoke(server, tool, **args):
        verify()
        try:
            return await call(host, server, tool, root, **args)
        finally:
            verify()

    verify()
    yield invoke
    verify()


async def call(host, server, tool, root, *, status='ok', **args):
    from runtime import public
    from suite_results import project_result
    out = host.roots['output']
    grants = await host.call(server, 'list_roots')
    check(any(root.is_relative_to(p) for p in grants['input_roots'])
          and any(out.is_relative_to(p) for p in grants['output_roots']), 'missing grant')
    value = await host.call(server, tool, input_root=str(root), output_root=str(out), **args)
    check(project_result(public(server), tool, value)['status'] == status, tool + ' projection')
    return value


def receipt(host, root, name, producer):
    from runtime import artifact
    ref = artifact(host.roots, root, name, 'application/octet-stream', producer, name)
    check(measure(ref.verify(host.roots)) == identity(ref), 'invalid artifact')
    return ref


async def inventory(host, source):
    root = host.roots[source.root]
    await call(host, 'metadata', 'inspect_file', root, path=source.path)
    observed = await call(host, 'metadata', 'inventory_webp_source', root, source=source.path)
    check(observed['source'] == identity(source), 'inventory source')
    return observed['inventory']


async def record(host, source):
    root = host.roots[source.root]
    args = dict(source=source.path, destination='still.metadata.json')
    preview = await call(host, 'metadata', 'preserve_metadata', root, status='preview',
                         preview=True, **args)
    check(preview['source_sha256'] == source.sha256 and not any(host.roots['output'].iterdir()),
          'record preview')
    saved = await call(host, 'metadata', 'preserve_metadata', root, preview=False,
                       expected_preview=preview['preview_token'], **args)
    check(saved['destination'] == args['destination'], 'record destination')
    ref = receipt(host, 'output', args['destination'], 'file_metadata.preserve_metadata')
    with pair(host, source, ref) as invoke:
        read = await invoke('metadata', 'verify_metadata_record', source=source.path, record=ref.path)
    for value in (preview, saved, read):
        check(value['source_sha256'] == source.sha256 and value['record_sha256'] == ref.sha256
              and value['record_bytes'] == ref.size, 'record identity')
    check(saved['verified'] is True and read['verified'] is True, 'record coverage')
    return ref, dict(status='verified', source_sha256=read['source_sha256'],
                     record_sha256=read['record_sha256'])


def request(source, final):
    return dict(source=source.path, source_sha256=source.sha256,
                final=final.path, final_sha256=final.sha256)


async def encode(host, source, name):
    root = host.roots[source.root]
    info = await call(host, 'vips', 'get_info', root, input_path=source.path)
    check((info['width'], info['height']) == (3, 1), 'fixture dimensions')
    result = await call(host, 'vips', 'convert_image', root, input_path=source.path,
                        output_file=name, output_format='webp', webp_mode='lossless_checked',
                        profile='preserve')
    check(result['output_file'] == name and result['pixels_verified'] is True
          and result['full_decode'] is True and result['lossy'] is False
          and result['metadata_policy'] == 'sidecar_required', 'checked conversion')
    return receipt(host, 'output', name, 'vips.convert_image')


def approve(value, source, stage, record, before, checked):
    from webp_proof import preview_digest
    preview = value['preview']
    tools = preview['tools']
    expected = dict(encoder='pillow', writer='metadata_mcp.webp_transfer',
                    pixel_reader='libvips', metadata_reader='exiftool')
    check({key: item['id'] for key, item in tools.items()} == expected, 'unexpected backend')
    check(all(item['version'].lower() not in ('unknown', 'none', 'unavailable')
              for item in tools.values()), 'missing version')
    check(preview['policy'] == 'webp-preserve-v1' and preview['private'] is True
          and preview['inventory'] == before and not before['exclusions'] and not before['conflicts']
          and preview['source'] == identity(source) and preview['record_sha256'] == record.sha256
          and preview['staged'] == checked['staged'] == identity(stage)
          and all(tools[k] == checked[k] for k in ('encoder', 'pixel_reader'))
          and preview['token_sha256'] == sha256(value['preview_token'].encode('ascii')).hexdigest(),
          'unapproved transfer')
    return preview_digest(preview)


async def transfer(host, source, stage, sidecar, before):
    from host import ToolFailure
    out = host.roots['output']
    with pair(host, source, stage) as invoke:
        checked = await invoke('vips', 'verify_webp_pixels', **request(source, stage))
        args = dict(source=source.path, staged=stage.path, destination='final.webp',
                    record_sha256=sidecar.sha256, encoder=checked['encoder'],
                    pixel_reader=checked['pixel_reader'])
        value = await invoke('metadata', 'transfer_webp_metadata', status='preview', preview=True, **args)
        check({p.name for p in out.iterdir()} == {sidecar.path, stage.path}, 'preview wrote')
        approval = approve(value, source, stage, sidecar, before, checked)
        apply = dict(args, expected_preview=value['preview_token'], preview=False, preview_sha256=approval)
        # A different destination is outside this exact approval.
        try:
            await invoke('metadata', 'transfer_webp_metadata', **dict(apply, destination='stale.webp'))
        except ToolFailure as exc:
            check(exc.code == 'conflict', 'unexpected stale preview error')
        else:
            raise AssertionError('stale preview accepted')
        check({p.name for p in out.iterdir()} == {sidecar.path, stage.path}, 'stale write')
        sidecar.verify(host.roots)
        applied = await invoke('metadata', 'transfer_webp_metadata', **apply)
    check(applied['destination'] == args['destination'], 'transfer destination')
    final = receipt(host, 'output', args['destination'], 'file_metadata.transfer_webp_metadata')
    check(applied['transfer']['final'] == identity(final), 'transfer identity')
    return final, approval, value['preview'], applied['transfer']


async def read_pair(host, source, final, approval, *, changed=False):
    with pair(host, source, final) as invoke:
        args = dict(request(source, final), preview_sha256=approval)
        pixels = await invoke('vips', 'verify_webp_pixels', **args)
        tags = await invoke('metadata', 'verify_webp_metadata', status='error' if changed else 'ok', **args)
    return dict(pixels=pixels['pixels'], embedded=tags['embedded'])


def decide(proof, approval, source, published, *, failure=None):
    from webp_proof import verify_webp
    result = verify_webp(proof, approved_preview_sha256=approval, current_source=measure(source),
                         published=measure(published))
    if failure is None:
        check(result['decision'] == 'eligible_for_review' and len(result['proofs']) == 7
              and all(p['status'] == 'verified' for p in result['proofs']), 'incomplete proof')
    else:
        scope, reason = failure
        check(result['decision'] == 'hold' and any(
            p['scope'] == scope and p['limits'] == [reason] for p in result['proofs']), scope)
    return result


async def roundtrip(host, data):
    from test_suite_webp import RGBA, expected_fields
    src = host.roots['source']
    source = receipt(host, 'source', 'still.png', 'fixture')
    before = await inventory(host, source)
    check(not before['exclusions'] and not before['conflicts']
          and before['fields'] == expected_fields(), 'missing or changed source field')
    for key, value in before['blocks'].items():
        expected = (dict(mode='bytes', count=1, sha256=sha256(data[key]).hexdigest())
                    if key in ('exif', 'xmp') else 'absent')
        check(value == expected, 'source block')
    sidecar, verified = await record(host, source)
    stage = await encode(host, source, 'stage.webp')
    final, approval, preview, applied = await transfer(host, source, stage, sidecar, before)
    readers = await read_pair(host, source, final, approval)
    proof = dict(contract_version=1, preview=preview, transfer=applied, source_record=verified, **readers)
    check(readers['pixels']['source']['rgba_sha256'] == sha256(RGBA).hexdigest(), 'fixture samples')
    check(await inventory(host, source) == before, 'source metadata changed')
    sidecar.verify(host.roots)
    stage.verify(host.roots)
    decide(proof, approval, src / source.path, final.verify(host.roots))
    return source, stage, final, approval, proof


async def incomplete(host, source, stage, final, approval, proof):
    original = source.verify(host.roots)
    published = final.verify(host.roots)
    hold = set()

    # The verified stage has neither a transfer nor a final read. Even with
    # a sound record and a fresh pixel read, its embedded fields are absent.
    stripped = await read_pair(host, source, stage, approval, changed=True)
    bare = stripped['embedded']['inventory']
    check(all(v == 'absent' for group in ('fields', 'blocks') for v in bare[group].values()),
          'stage contains metadata')
    path = stage.verify(host.roots)
    decide(dict(pixels=stripped['pixels']), approval, original, path,
           failure=('pixels', 'invalid_evidence'))
    hold.add('pixel_only')
    result = decide(dict(proof, **stripped), approval, original, path, failure=('embedded', 'changed'))
    scopes = {p['scope']: p for p in result['proofs']}
    check(scopes['source_record']['status'] == 'verified' and
          stripped['pixels']['final']['rgba_sha256'] == proof['pixels']['source']['rgba_sha256']
          and scopes['pixels']['limits'] == ['stale_readback'], 'stripped control')
    hold.add('stripped_with_record')
    sidecar = dict(proof['embedded'], origin='sidecar')
    decide(dict(proof, embedded=sidecar), approval, original, published,
           failure=('embedded', 'final_embedded_required'))
    hold.add('sidecar_reader')
    decide(proof, '0' * 64, original, published, failure=('privacy', 'stale_preview'))
    hold.add('stale_preview')

    gps = receipt(host, 'source', 'gps.png', 'fixture')
    inv = await inventory(host, gps)
    check(not inv['exclusions'] and len(inv['fields']['gps']['values_sha256']) == 2, 'GPS source')
    missing = await read_pair(host, gps, final, approval, changed=True)
    check('gps_changed' in missing['embedded']['inventory']['exclusions'], 'GPS loss')
    decide(dict(proof, **missing), approval, gps.verify(host.roots), published,
           failure=('embedded', 'changed'))
    hold.add('lost_gps')
    return hold


async def changed_tags(host, data, source, final, approval, proof):
    from test_suite_webp import altered_files
    original = source.verify(host.roots)
    published = final.verify(host.roots)
    cases = host.roots['cases']
    hold = set()

    for case, content in altered_files(published.read_bytes(), data):
        name = case + '.webp'
        create(cases / name, content)
        altered = receipt(host, 'cases', name, 'fixture')
        check(altered.sha256 != final.sha256, case)
        if case == 'title':
            # Recheck fresh bytes against the original, successful receipts.
            decide(proof, approval, original, cases / name, failure=('provenance', 'changed'))
            hold.add('post_verification')
        if case in ('offset', 'subseconds', 'capture_time', 'title', 'selected_xmp'):
            readers = await read_pair(host, source, altered, approval, changed=True)
            seen = readers['embedded']['inventory']
            if case == 'selected_xmp':
                check(seen['fields']['title'] == proof['preview']['inventory']['fields']['title']
                      and all(v == 'absent' for k, v in seen['fields'].items() if k != 'title'), case)
            else:
                check(case + '_changed' in seen['exclusions'] and
                      (seen['fields'][case] == 'absent' if case == 'subseconds' else
                       isinstance(seen['fields'][case], dict)), case)
        else:
            with pair(host, source, altered) as invoke:
                raw = await invoke('metadata', 'verify_webp_metadata', status='error',
                                   preview_sha256=approval, **request(source, altered))
            seen = raw['embedded']['inventory']
            if case in ('conflict', 'duplicate_xmp'):
                reason = 'rights_unsupported' if case == 'conflict' else 'xmp_unsupported'
                check(seen['conflicts'] and reason in seen['exclusions'], case)
            elif case == 'unreadable':
                check(seen['blocks']['exif'] == 'unreadable', case)
            else:
                check(case + '_unsupported' in seen['exclusions'], case)
            readers = dict(embedded=raw['embedded'])
        decide(dict(proof, **readers), approval, original, cases / name, failure=('embedded', 'changed'))
        hold.add(case)
    return hold


async def changed_sources(host, final, approval, proof):
    from host import ToolFailure
    hold = set()
    for case, code in [('alpha', 'native_failure'), ('profile', 'unsupported_capability'),
                       ('animation', 'unsupported_capability'), ('ancillary', None), ('thumbnail', None)]:
        name = 'thumbnail.jpg' if case == 'thumbnail' else case + '.png'
        other = receipt(host, 'source', name, 'fixture')
        observed = await inventory(host, other)
        if case == 'alpha':
            check(observed == proof['preview']['inventory'], 'transparent sample control')
            control = await encode(host, other, 'alpha.webp')
            with pair(host, other, control) as invoke:
                await invoke('vips', 'verify_webp_pixels', **request(other, control))
        elif case == 'animation':
            check('reader_unreadable' in observed['exclusions'], case)
        else:
            key = 'icc' if case == 'profile' else case
            check(observed['blocks'][key] == 'unsupported', case)
        with pair(host, other, final) as invoke:
            args = dict(request(other, final), preview_sha256=approval)
            if code:
                try:
                    await invoke('vips', 'verify_webp_pixels', **args)
                except ToolFailure as exc:
                    check(exc.code == code, case + ' unexpected ' + exc.code)
                else:
                    raise AssertionError(case + ' accepted')
                # No pixel receipt exists for this pair. Do not reuse the control.
                partial = {k: v for k, v in proof.items() if k != 'pixels'}
                decide(partial, approval, other.verify(host.roots), final.verify(host.roots),
                       failure=('pixels', 'invalid_evidence'))
            else:
                denied = await invoke('metadata', 'verify_webp_metadata', status='error', **args)
                check(case + '_changed' in denied['embedded']['inventory']['exclusions'], case)
                decide(dict(proof, embedded=denied['embedded']), approval, other.verify(host.roots),
                       final.verify(host.roots), failure=('embedded', 'changed'))
        hold.add(case)
    return hold


async def verify(heads):
    from runtime import Host, connect, public
    from test_suite_webp import EXPECTED_HOLDS, fixtures
    data = fixtures()
    originals = {k: v for k, v in data.items() if k.endswith(('.png', '.jpg'))}
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp).resolve()
        roots = {key: base / key for key in ('source', 'output', 'pairs', 'cases')}
        for path in roots.values():
            path.mkdir(mode=0o700)
        for name, content in originals.items():
            create(roots['source'] / name, content)
        async with connect(['metadata', 'vips'], base) as clients:
            for name, (_, tools, info) in clients.items():
                diag = clients.diagnostics[name]
                check(diag['revision_status'] == 'clean' and diag['revision'] == heads[name + '_mcp'],
                      'peer revision')
                check_listing(public(name), tools, info)
            host = Host(clients, roots, {}, base / 'state')
            report = await host.preflight('source', 'output', files=sorted(originals), servers=sorted(clients))
            check(not report['stage_for'], 'source denied')
            for server in clients:
                grants = await host.call(server, 'list_roots')
                check(all(any(root.is_relative_to(p) for p in grants['input_roots'])
                          for root in roots.values()), 'staging denied')
            source, stage, final, approval, proof = await roundtrip(host, data)
            pinned = {p: measure(p) for p in roots['output'].iterdir()}
            held = await incomplete(host, source, stage, final, approval, proof)
            held.update(await changed_tags(host, data, source, final, approval, proof))
            held.update(await changed_sources(host, final, approval, proof))
            check(held == EXPECTED_HOLDS, 'incomplete counterexamples')
            check({p.name: p.read_bytes() for p in roots['source'].iterdir()} == originals,
                  'changed original')
            check(all(measure(path) == value for path, value in pinned.items()), 'changed output')
            check({p.name for p in roots['output'].iterdir()} ==
                  {'still.metadata.json', 'stage.webp', 'final.webp', 'alpha.webp'}, 'unexpected output')
            check(await inventory(host, source) == proof['preview']['inventory'], 'changed source tags')
            decide(proof, approval, source.verify(host.roots), final.verify(host.roots))
            print('tagged_still eligible_for_review (7 scopes)', flush=True)
            print(len(held), 'hold:', ', '.join(sorted(held)), flush=True)


def replay(heads):
    import unittest
    checks = unittest.defaultTestLoader.loadTestsFromNames(['test_suite_webp', 'test_webp_proof'])
    result = unittest.TextTestRunner().run(checks)
    check(result.wasSuccessful() and result.testsRun and not result.skipped, 'required WebP tests')
    asyncio.run(verify(heads))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['verify'])
    parser.add_argument('--wave', choices=['peers', 'published'], required=True)
    args = parser.parse_args()
    with candidates(args.wave) as (settings, heads):
        subprocess.run([sys.executable, '-B', '-c',
                        'import json, sys, suite_webp; suite_webp.replay(json.loads(sys.argv[1]))',
                        json.dumps(heads)], cwd=ROOT, env=dict(os.environ, **settings),
                       timeout=300, check=True)


if __name__ == '__main__':
    main()
