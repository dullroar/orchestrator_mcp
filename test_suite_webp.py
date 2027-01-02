"""Synthetic inputs for the live WebP check and portable host checks."""
import io
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock


RGBA = bytes([5, 30, 100, 255, 17, 60, 81, 127, 90, 80, 70, 0])
EXPECTED_HOLDS = {
    'pixel_only', 'stripped_with_record', 'sidecar_reader', 'stale_preview', 'lost_gps',
    'subseconds', 'offset', 'capture_time', 'post_verification', 'title', 'duplicate_xmp',
    'unreadable', 'alpha', 'profile', 'animation', 'ancillary', 'selected_xmp', 'iptc',
    'motion', 'thumbnail', 'unknown', 'conflict', 'orientation',
}


def expected_fields():
    from suite_live import fixture
    template = fixture('metadata', 'webp')['tagged_still']['preview']['inventory']['fields']
    values = dict(capture_time=['2020:01:02 03:04:05'], subseconds=['0040'], offset=['+05:30'],
                  orientation=['1'], camera_make=['Example'], camera_model=['Camera'],
                  title=['PrivateTitle'], rights=['PrivateRights'], keywords=['red', 'blue'])
    fields = {key: dict(template[key], precision=4 if key == 'subseconds' else 0,
                        values_sha256=[sha256(v.encode()).hexdigest() for v in items])
              for key, items in values.items()}
    return dict(fields, gps='absent')


def fixtures():
    """Use the pinned metadata test's TIFF builder and the VIPS environment's Pillow."""
    metadata = Path(os.environ['ORCHESTRATOR_REPOS']) / 'metadata_mcp'
    tags = subprocess.check_output([
        os.environ['ORCHESTRATOR_METADATA_PYTHON'], '-B', '-c',
        """import json, sys
sys.path.insert(0, 'tests')
from test_webp_inventory import app, exif, jpeg, XMP
print(json.dumps(dict(xmp=XMP.hex(), gps=exif().hex(), exif=exif(gps=False).hex(),
                      thumbnail=jpeg(extra=app(b'JFXX' + bytes([0, 19, 1, 1, 5, 30, 100]), 224)).hex(),
                      orientation=exif(gps=False, orientation=6).hex(),
                      conflict=exif(gps=False, extra=[(33432, 2, b'Other' + bytes(1))]).hex(),
                      short=exif(gps=False, fraction=None).hex())))"""
    ], cwd=metadata, timeout=30)
    images = subprocess.check_output([
        os.environ['ORCHESTRATOR_VIPS_PYTHON'], '-B', '-c',
        'from test_suite_webp import make_inputs; make_inputs()',
    ], cwd=Path(__file__).parent, input=tags, timeout=30)
    return {key: bytes.fromhex(value) for key, value in json.loads(images).items()}


def make_inputs():
    """Create only synthetic inputs. The two MCP peers own conversion and verification."""
    from PIL import Image, ImageCms, PngImagePlugin

    data = json.load(sys.stdin)
    data['thumbnail.jpg'] = data.pop('thumbnail')
    image = Image.frombytes('RGBA', (3, 1), RGBA)
    changed = Image.frombytes('RGBA', image.size, RGBA[:-2] + bytes([71, 0]))

    def png(name, picture=image, exif='exif', ancillary=False, **options):
        info = PngImagePlugin.PngInfo()
        info.add_itxt('XML:com.adobe.xmp', bytes.fromhex(data['xmp']).decode())
        if ancillary:
            info.add_text('Comment', 'extra')
        stream = io.BytesIO()
        picture.save(stream, format='PNG', pnginfo=info, exif=bytes.fromhex(data[exif]), **options)
        data[name] = stream.getvalue().hex()

    png('still.png')
    png('gps.png', exif='gps')
    png('alpha.png', changed)
    png('ancillary.png', ancillary=True)
    png('profile.png', icc_profile=ImageCms.ImageCmsProfile(ImageCms.createProfile('sRGB')).tobytes())
    png('animation.png', save_all=True, append_images=[Image.new('RGBA', image.size, 'red')], loop=0)
    print(json.dumps(data))


def altered_files(final, data):
    """Build separate counterexamples from the exact payloads of the verified file."""
    def chunk(kind, value):
        return kind + len(value).to_bytes(4, 'little') + value + bytes(len(value) % 2)

    def riff(content):
        return b'RIFF' + (len(content) - 8).to_bytes(4, 'little') + content[8:]

    exif = chunk(b'EXIF', data['exif'])
    xmp = chunk(b'XMP ', data['xmp'])
    if not final.endswith(exif + xmp):
        raise AssertionError('unexpected embedded payloads')
    image = final[:-len(exif + xmp)]
    yield 'subseconds', riff(image + chunk(b'EXIF', data['short']) + xmp)
    yield 'offset', final.replace(b'+05:30', b'-05:30')
    yield 'capture_time', final.replace(b'03:04:05', b'03:04:06')
    yield 'title', final.replace(b'PrivateTitle', b'ChangedTitle')
    yield 'duplicate_xmp', riff(final + xmp)
    yield 'unreadable', riff(image + chunk(b'EXIF', b'bad') + xmp)
    for key in ('orientation', 'conflict'):
        yield key, riff(image + chunk(b'EXIF', data[key]) + xmp)
    for case, tag in [('unknown', b'JUNK'), ('iptc', b'IPTC')]:
        yield case, riff(final + chunk(tag, b'extra'))
    raw = data['xmp']
    extended = raw.replace(b'</rdf:Description>', b'<dc:MotionPhoto>1</dc:MotionPhoto></rdf:Description>')
    yield 'motion', riff(image + exif + chunk(b'XMP ', extended))
    # Leave only the title. Clear the VP8X EXIF flag.
    title = raw[:raw.index(b'<dc:rights>')] + raw[raw.index(b'</rdf:Description>'):]
    yield 'selected_xmp', riff(image[:20] + bytes([image[20] & ~8]) + image[21:] + chunk(b'XMP ', title))


class PrivateHandoff(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        import suite_webp as live
        self.live = live
        base = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        roots = {key: base / key for key in ('source', 'pairs', 'output')}
        for root in roots.values():
            root.mkdir()
        self.host = SimpleNamespace(roots=roots, call=AsyncMock())
        for root, name in [('source', 'still.png'), ('output', 'stage.webp')]:
            live.create(roots[root] / name, name.encode())
        self.source = live.receipt(self.host, 'source', 'still.png', 'fixture')
        self.stage = live.receipt(self.host, 'output', 'stage.webp', 'fixture')

    def test_approval_binds_host_observations(self):
        from copy import deepcopy
        from test_webp_proof import tagged_still
        from webp_proof import preview_digest
        proof, _ = tagged_still()
        plan = proof['preview']
        plan.update(source=self.live.identity(self.source), staged=self.live.identity(self.stage),
                    inventory=dict(plan['inventory'], fields=expected_fields()))
        token = sha256(b'synthetic preview').hexdigest()
        plan['token_sha256'] = sha256(token.encode()).hexdigest()
        tools = plan['tools']
        for role, backend in [('encoder', 'pillow'), ('pixel_reader', 'libvips'),
                              ('metadata_reader', 'exiftool'), ('writer', 'metadata_mcp.webp_transfer')]:
            tools[role]['id'] = backend
        checked = dict(encoder=tools['encoder'], pixel_reader=tools['pixel_reader'], staged=plan['staged'])
        args = (self.source, self.stage, SimpleNamespace(sha256=plan['record_sha256']),
                plan['inventory'], checked)
        preview = dict(preview_token=token, preview=plan)
        self.assertEqual(self.live.approve(preview, *args), preview_digest(plan))
        for key in ('source', 'staged', 'tools', 'record_sha256', 'inventory', 'private', 'token_sha256'):
            with self.subTest(key=key), self.assertRaises(AssertionError):
                other = deepcopy(preview)
                if key == 'tools':
                    other['preview'][key]['metadata_reader']['version'] = 'unknown'
                else:
                    other['preview'][key] = False
                self.live.approve(other, *args)

    async def test_both_grants_required_before_dispatch(self):
        roots = self.host.roots
        grants = dict(input_roots=[str(roots['pairs'])], output_roots=[str(roots['output'])])
        for key in grants:
            self.host.call.reset_mock()
            self.host.call.return_value = dict(grants, **{key: []})
            with self.live.pair(self.host, self.source, self.stage) as invoke:
                with self.assertRaisesRegex(AssertionError, 'missing grant'):
                    await invoke('vips', 'verify_webp_pixels')
            self.host.call.assert_awaited_once_with('vips', 'list_roots')

    def test_distinct_copies_and_changed_handoff(self):
        roots = self.host.roots
        source = self.source.verify(roots)
        with self.assertRaises(FileExistsError):
            self.live.create(source, b'other')
        with self.assertRaises(AssertionError):
            with self.live.pair(self.host, self.source, self.stage):
                directory, = roots['pairs'].iterdir()
                copy = directory / self.source.path
                self.assertFalse(copy.samefile(source))
                with copy.open('ab') as stream:
                    stream.write(b'changed')
        self.assertEqual(self.source.verify(roots), source)
        self.stage.sha256 = '0' * 64
        with self.assertRaisesRegex(ValueError, 'changed'):
            with self.live.pair(self.host, self.source, self.stage):
                self.fail('stale artifact accepted')
