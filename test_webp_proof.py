"""Synthetic private records for the paired WebP producers and the host."""
import hashlib
import json
import unittest
from copy import deepcopy

import suite_contract
from webp_proof import SCHEMA, VALIDATOR, preview_digest, verify_webp


def digest(label):
    return hashlib.sha256(label.encode()).hexdigest()


def tagged_still():
    """Return the manifest and the separate host observations for a tagged JPEG."""
    def field(*values, namespace='exif', representation='ascii', precision=0, unit='none'):
        return dict(mode='typed', namespace=namespace, representation=representation,
                    precision=precision, unit=unit, count=1, values_sha256=list(map(digest, values)))

    def block(name):
        return dict(mode='bytes', count=1, sha256=digest(name))

    fields = dict(title=field('Test', namespace='xmp.dc', representation='utf8'),
                  capture_time=field('2001:02:03 04:05:06', unit='seconds'),
                  subseconds=field('007', precision=3, unit='seconds'),
                  offset=field('+01:00', unit='minutes'),
                  orientation=field('1', representation='uint16'),
                  camera_make=field('Synthetic'), camera_model=field('Model A'),
                  rights=field('Example', namespace='xmp.dc', representation='utf8'),
                  keywords=field('red', 'blue', namespace='xmp.dc', representation='utf8'),
                  gps=field('synthetic pair', representation='rational', precision=6, unit='degrees'))
    blocks = dict(exif=block('exif'), xmp=block('xmp'), iptc='absent', icc='absent',
                  thumbnail='absent', unknown='absent', motion='absent', ancillary='absent')
    inventory = dict(fields=fields, blocks=blocks, conflicts=False, exclusions=[])
    tools = {name: dict(id=name, version='1.0') for name in
             ('encoder', 'writer', 'pixel_reader', 'metadata_reader')}
    source = dict(size=1234, sha256=digest('source'))
    final = dict(size=987, sha256=digest('final'))
    preview = dict(policy='webp-preserve-v1', source=source, inventory=inventory,
                   record_sha256=digest('sidecar'),
                   staged=dict(size=456, sha256=digest('stage')), tools=tools,
                   private=True, token_sha256=digest('native preview'))
    approval = preview_digest(preview)
    readback = dict(status='verified', source_sha256=source['sha256'],
                    final_sha256=final['sha256'], preview_sha256=approval)
    decoded = dict(layout='jpeg', structure_valid=True, width=3, height=2, frames=1,
                   orientation=1, color='unprofiled_srgb', samples=24, rgba_sha256=digest('rgba'))
    proof = dict(
        contract_version=1, preview=preview,
        transfer=dict(status='verified', preview_sha256=approval, encoder=tools['encoder'].copy(),
                      writer=tools['writer'].copy(), final=final, redacted=False),
        source_record=dict(status='verified', source_sha256=source['sha256'],
                           record_sha256=digest('sidecar')),
        pixels=dict(readback, reader=tools['pixel_reader'].copy(), lossless=True,
                    coverage='full_rgba8_including_transparent_rgb',
                    source=decoded, final=dict(decoded, layout='webp')),
        embedded=dict(readback, reader=tools['metadata_reader'].copy(), origin='final_webp',
                      inventory=deepcopy(inventory)))
    return proof, dict(approved_preview_sha256=approval, current_source=source.copy(),
                       published=final.copy())


def approve(proof, host):
    """Model a fresh approval so a stale digest cannot mask a policy failure."""
    host['approved_preview_sha256'] = preview_digest(proof['preview'])
    for key in ('transfer', 'pixels', 'embedded'):
        proof[key]['preview_sha256'] = host['approved_preview_sha256']


class WebPProof(unittest.TestCase):
    def setUp(self):
        self.proof, self.host = tagged_still()

    def result(self, decision='hold', proof=None, host=None):
        result = verify_webp(self.proof if proof is None else proof,
                             **(self.host if host is None else host))
        self.assertEqual(set(result), {'decision', 'proofs'})
        self.assertEqual(result['decision'], decision)
        checks = {p['scope']: p for p in result['proofs']}
        self.assertEqual(set(checks), {'source_record', 'embedded', 'pixels', 'color',
                                       'privacy', 'provenance', 'policy'})
        self.assertEqual(len(checks), len(result['proofs']))
        self.assertEqual(all(p['status'] == 'verified' for p in checks.values()),
                         decision == 'eligible_for_review')
        return checks

    def test_complete_tagged_still_and_public_contract(self):
        VALIDATOR.check_schema(SCHEMA)
        VALIDATOR.validate(self.proof)
        original = deepcopy(self.proof)
        checks = self.result('eligible_for_review')
        self.assertEqual(self.proof, original)
        self.assertEqual(self.result('eligible_for_review', json.dumps(original)), checks)
        for scope, check in checks.items():
            suite_contract.validate('proof', check)
            self.assertEqual(check, dict(scope=scope, status='verified', evidence=[scope], limits=[]))

    def test_absence_is_a_positive_observation(self):
        for inventory in (self.proof['preview']['inventory'], self.proof['embedded']['inventory']):
            inventory['fields']['gps'] = 'absent'
        approve(self.proof, self.host)
        self.result('eligible_for_review')

    def test_every_missing_check_holds(self):
        def omissions(obj, path=()):
            for key, value in obj.items():
                yield path + (key,)
                if isinstance(value, dict):
                    yield from omissions(value, path + (key,))

        for path in omissions(self.proof):
            with self.subTest(path=path):
                proof = deepcopy(self.proof)
                obj = proof
                for key in path[:-1]:
                    obj = obj[key]
                del obj[path[-1]]
                self.assertFalse(VALIDATOR.is_valid(proof))
                self.result(proof=proof)
        for key in self.host:
            with self.subTest(host=key):
                self.result(host={k: v for k, v in self.host.items() if k != key})

    def test_untrusted_json_never_supplies_public_fields_or_actions(self):
        wire = json.dumps(self.proof)
        for bad in ('{', 'null', wire.replace('"gps":', '"gps":"absent","gps":', 1),
                    dict(self.proof, delete=True), dict(self.proof, contract_version=True),
                    dict(self.proof, private_value='private example')):
            self.result(proof=bad)
        self.proof['embedded']['inventory']['exclusions'] = ['private example']
        checks = self.result()
        for check in checks.values():
            suite_contract.validate('proof', check)
        self.assertNotIn('private example', json.dumps(checks))
        self.assertNotIn(self.proof['transfer']['final']['sha256'], json.dumps(checks))

    def test_perfect_pixels_and_verified_sidecar_with_only_title_hold(self):
        inventory = self.proof['embedded']['inventory']
        inventory['blocks']['exif'] = 'absent'
        for name in inventory['fields']:
            if name != 'title':
                inventory['fields'][name] = 'absent'
        checks = self.result()
        self.assertEqual(checks['embedded']['status'], 'failed')
        for scope in ('source_record', 'pixels', 'color'):
            self.assertEqual(checks[scope]['status'], 'verified')
        inventory['fields']['title'] = inventory['blocks']['xmp'] = 'absent'
        self.result()

    def test_omissions_changes_and_order(self):
        for name in self.proof['preview']['inventory']['fields']:
            for value in ('absent', digest('altered')):
                with self.subTest(name=name, value=value):
                    proof = deepcopy(self.proof)
                    fields = proof['embedded']['inventory']['fields']
                    if value == 'absent':
                        fields[name] = value
                    else:
                        fields[name]['values_sha256'][0] = value
                    self.assertEqual(self.result(proof=proof)['embedded']['status'], 'failed')
        for name, key, value in (
                ('subseconds', 'precision', 2), ('offset', 'unit', 'seconds'),
                ('gps', 'representation', 'ascii'), ('title', 'namespace', 'xmp.xmp'),
                ('keywords', 'values_sha256', [digest('blue'), digest('red')]),
                ('keywords', 'values_sha256', [digest('red')])):
            with self.subTest(name=name, key=key):
                proof = deepcopy(self.proof)
                proof['embedded']['inventory']['fields'][name][key] = value
                VALIDATOR.validate(proof)
                self.result(proof=proof)
        for name in ('exif', 'xmp'):
            proof = deepcopy(self.proof)
            proof['embedded']['inventory']['blocks'][name]['sha256'] = digest('changed block')
            self.result(proof=proof)
        self.proof['preview']['inventory']['fields']['rights'] = 'absent'
        approve(self.proof, self.host)
        self.result()  # Synthesized rights.

    def test_equal_but_blocking_inventories(self):
        def both(section, name, value):
            proof, host = tagged_still()
            for inventory in (proof['preview']['inventory'], proof['embedded']['inventory']):
                inventory[section][name] = value
            approve(proof, host)
            VALIDATOR.validate(proof)
            return self.result(proof=proof, host=host)

        inventory = self.proof['preview']['inventory']
        for block in ('icc', 'iptc', 'thumbnail', 'unknown', 'motion', 'ancillary'):
            with self.subTest(block=block):
                checks = both('blocks', block, inventory['blocks']['exif'])
                self.assertEqual(checks['embedded']['limits'], ['unsupported_block'])
                if block == 'icc':
                    self.assertEqual(checks['color']['status'], 'failed')
        for section, key in (('blocks', 'xmp'), ('fields', 'title')):
            both(section, key, dict(inventory[section][key], count=2))
            for status in ('unavailable', 'unreadable', 'unknown', 'unsupported', 'changed'):
                with self.subTest(section=section, status=status):
                    checks = both(section, key, status)
                    self.assertEqual(checks['embedded']['limits'], [status])
        both('fields', 'title', dict(inventory['fields']['title'], values_sha256=[digest('a')] * 2))
        both('fields', 'capture_time', 'absent')
        both('blocks', 'exif', 'absent')
        for key, value in (('conflicts', True), ('exclusions', ['gps'])):
            proof, host = tagged_still()
            proof['preview']['inventory'][key] = proof['embedded']['inventory'][key] = value
            approve(proof, host)
            self.result(proof=proof, host=host)

    def test_pinned_approval_and_post_write_tampering(self):
        for section, key in (('source', 'sha256'), ('source', 'size'), ('staged', 'sha256'),
                             ('staged', 'size'), ('inventory', 'conflicts')):
            with self.subTest(section=section, key=key):
                proof = deepcopy(self.proof)
                proof['preview'][section][key] = dict(size=12, sha256=digest('other'),
                                                      conflicts=True)[key]
                self.assertEqual(self.result(proof=proof)['privacy']['limits'], ['stale_preview'])
        for section in ('current_source', 'published'):
            for key, value in (('sha256', digest('tamper')), ('size', 123), ('size', True)):
                host = deepcopy(self.host)
                host[section][key] = value
                self.result(host=host)
        self.result(host=dict(self.host, approved_preview_sha256=digest('stale')))
        for section in ('transfer', 'pixels', 'embedded', 'source_record'):
            for key in self.proof[section]:
                if key.endswith('_sha256'):
                    with self.subTest(section=section, key=key):
                        proof = deepcopy(self.proof)
                        proof[section][key] = digest('stale')
                        self.result(proof=proof)
            proof = deepcopy(self.proof)
            proof[section]['status'] = 'partial'
            self.result(proof=proof)
        for key, value in (('token_sha256', digest('other')), ('policy', 'old'), ('private', False)):
            proof = deepcopy(self.proof)
            proof['preview'][key] = value
            self.result(proof=proof)
        self.proof['transfer']['redacted'] = True
        self.result()

    def test_fresh_approval_cannot_authorize_noncanonical_or_public_evidence(self):
        for key, value in (('size', 1234.0), ('size', True), ('sha256', 'bad')):
            proof, host = tagged_still()
            proof['preview']['source'][key] = host['current_source'][key] = value
            approve(proof, host)
            self.assertFalse(VALIDATOR.is_valid(proof))
            self.result(proof=proof, host=host)
        self.proof['preview']['private'] = False
        approve(self.proof, self.host)
        self.assertEqual(self.result()['privacy']['limits'], ['private_preservation_required'])

    def test_independent_final_readers_and_exact_versions(self):
        for section, key in (('transfer', 'writer'), ('transfer', 'encoder'),
                             ('pixels', 'reader'), ('embedded', 'reader')):
            with self.subTest(section=section, key=key):
                proof = deepcopy(self.proof)
                proof[section][key]['version'] = '2.0'
                self.result(proof=proof)
        for section, role, producer in (('pixels', 'pixel_reader', 'encoder'),
                                        ('embedded', 'metadata_reader', 'writer')):
            proof, host = tagged_still()
            proof[section]['reader']['id'] = proof['preview']['tools'][role]['id'] = producer
            approve(proof, host)
            self.assertEqual(self.result(proof=proof, host=host)[section]['limits'], ['invalid_reader'])
        for origin in ('sidecar', 'staged', 'unknown'):
            self.proof['embedded']['origin'] = origin
            self.result()

    def test_inconsistent_receipts_hold_even_if_the_hashes_agree(self):
        proof, host = tagged_still()
        proof['preview']['tools']['encoder']['version'] = 'unknown'
        proof['transfer']['encoder']['version'] = 'unknown'
        approve(proof, host)
        self.assertEqual(self.result(proof=proof, host=host)['provenance']['limits'],
                         ['missing_version'])
        source = self.host['current_source']
        self.proof['transfer']['final'] = self.host['published'] = source.copy()
        for key in ('pixels', 'embedded'):
            self.proof[key]['final_sha256'] = source['sha256']
        self.assertEqual(self.result()['provenance']['limits'], ['source_reused'])

    def test_decoded_samples_structure_and_color(self):
        for key, value in (('width', 2), ('height', 3), ('samples', 23), ('frames', 2),
                           ('orientation', 6), ('layout', 'unsupported'), ('structure_valid', False),
                           ('color', 'profiled'), ('rgba_sha256', digest('changed transparent RGB'))):
            for side in ('source', 'final'):
                with self.subTest(key=key, side=side):
                    proof = deepcopy(self.proof)
                    proof['pixels'][side][key] = value
                    VALIDATOR.validate(proof)
                    self.result(proof=proof)
        for key, value in (('coverage', 'partial'), ('lossless', False)):
            proof = deepcopy(self.proof)
            proof['pixels'][key] = value
            self.result(proof=proof)
        self.proof['pixels']['source']['samples'] = self.proof['pixels']['final']['samples'] = 18
        self.result()


if __name__ == '__main__':
    unittest.main()
