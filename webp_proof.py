"""Decide review eligibility from private WebP receipts. Never open or change media.

The host supplies trusted producer receipts, the digest saved at private
approval and fresh file identities after publication. Never obtain the last
three inputs from the candidate manifest. The schema describes observations.
Only the checks below decide whether they suffice.
"""
import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, validators

from suite_contract import loads


_PATH = Path(__file__).with_name('contracts') / 'webp-proof.schema.json'
SCHEMA = loads(_PATH.read_text(encoding='utf-8'))
# JSON Schema normally treats 1.0 as an integer. The preview digest distinguishes it from 1.
_TYPES = Draft202012Validator.TYPE_CHECKER.redefine('integer', lambda _, v: type(v) is int)
VALIDATOR = validators.extend(Draft202012Validator, type_checker=_TYPES)(SCHEMA)
SCOPES = ('source_record', 'embedded', 'pixels', 'color', 'privacy', 'provenance', 'policy')


def preview_digest(preview):
    """Pin the exact private request, native preview, inventory and backend versions."""
    data = json.dumps(preview, sort_keys=True, separators=(',', ':'), allow_nan=False)
    return hashlib.sha256(data.encode('ascii')).hexdigest()


def _report(checks):
    # Emit fixed codes only. Never copy a tool ID, hash, omission or validation error.
    proofs = []
    for scope in SCOPES:
        reason = checks.get(scope, 'invalid_evidence')
        if not reason:
            status = 'verified'
        elif reason in ('absent', 'unavailable'):
            status = reason
        elif reason in ('invalid_evidence', 'unreadable', 'unknown'):
            status = 'unknown'
        else:
            status = 'failed'
        proofs.append(dict(scope=scope, status=status, evidence=[] if reason else [scope],
                           limits=[reason] if reason else []))
    eligible = all(p['status'] == 'verified' for p in proofs)
    return dict(decision='eligible_for_review' if eligible else 'hold', proofs=proofs)


def _embedded(before, after):
    for inventory in (before, after):
        if inventory['conflicts'] or inventory['exclusions']:
            return 'conflict_or_omission'
        fields, blocks = inventory['fields'], inventory['blocks']
        for entry in (*fields.values(), *blocks.values()):
            if isinstance(entry, str):
                if entry != 'absent':
                    return entry
            elif entry['count'] != 1:
                return 'duplicate'
        present = {name for name, block in blocks.items() if block != 'absent'}
        if not present <= {'exif', 'xmp'}:
            return 'unsupported_block'
        for name, field in fields.items():
            if field == 'absent':
                continue
            if field['namespace'].split('.')[0] not in present:
                return 'missing_block'
            if name != 'keywords' and len(field['values_sha256']) != 1:
                return 'duplicate'
        if fields['capture_time'] == 'absent' and (
                fields['subseconds'] != 'absent' or fields['offset'] != 'absent'):
            return 'incomplete_time'
    # Exact equality covers ordered typed hashes, units, precision and raw payloads.
    if before != after:
        return 'changed'
    return None


def _readback(receipt, reader, tools, approval, source, final):
    if receipt['status'] != 'verified':
        return receipt['status']
    if (receipt['reader'] != tools[reader] or
            receipt['reader']['id'] in (tools['writer']['id'], tools['encoder']['id'])):
        return 'invalid_reader'
    if (receipt['preview_sha256'] != approval or receipt['source_sha256'] != source['sha256']
            or receipt['final_sha256'] != final['sha256']):
        return 'stale_readback'
    return None


def _checks(proof, approval, current_source, published):
    preview, transfer = proof['preview'], proof['transfer']
    source, final = preview['source'], transfer['final']
    tools, record = preview['tools'], proof['source_record']
    pixels, embedded = proof['pixels'], proof['embedded']
    before, after = preview['inventory'], embedded['inventory']
    original, decoded = pixels['source'], pixels['final']

    provenance = None
    if transfer['status'] != 'verified':
        provenance = transfer['status']
    elif any(tool['version'].lower() in ('unknown', 'unavailable', 'none')
             for tool in tools.values()):
        provenance = 'missing_version'
    elif any(transfer[key] != tools[key] for key in ('encoder', 'writer')):
        provenance = 'version_mismatch'
    elif source != current_source or final != published:
        provenance = 'changed'
    elif source['sha256'] in (preview['staged']['sha256'], final['sha256']):
        provenance = 'source_reused'

    privacy = None
    if not preview['private'] or transfer['redacted']:
        privacy = 'private_preservation_required'
    elif approval != preview_digest(preview) or transfer['preview_sha256'] != approval:
        privacy = 'stale_preview'

    sidecar = None
    if record['status'] != 'verified':
        sidecar = record['status']
    elif (record['source_sha256'] != source['sha256']
          or record['record_sha256'] != preview['record_sha256']):
        sidecar = 'changed'

    tags = _readback(embedded, 'metadata_reader', tools, approval, source, final)
    if not tags and embedded['origin'] != 'final_webp':
        tags = 'final_embedded_required'
    image = _readback(pixels, 'pixel_reader', tools, approval, source, final)
    policy = image
    if (original['layout'] not in ('jpeg', 'png') or decoded['layout'] != 'webp'
            or any(not d['structure_valid'] or d['frames'] != 1 or d['orientation'] != 1
                   for d in (original, decoded))):
        policy = 'unsupported_layout'
    color = image or tags
    if (any(d['color'] != 'unprofiled_srgb' for d in (original, decoded))
            or any(i['blocks']['icc'] != 'absent' for i in (before, after))):
        color = 'unverified_color'
    if not image:
        if not pixels['lossless'] or pixels['coverage'] != 'full_rgba8_including_transparent_rgb':
            image = 'lossy_or_incomplete'
        elif (original['samples'] != original['width'] * original['height'] * 4
              or any(original[k] != decoded[k] for k in ('width', 'height', 'samples', 'rgba_sha256'))):
            image = 'changed'
    return dict(source_record=sidecar, embedded=tags or _embedded(before, after), pixels=image,
                color=color, privacy=privacy, provenance=provenance, policy=policy)


def verify_webp(proof, *, approved_preview_sha256=None, current_source=None, published=None):
    """Accept a private object or JSON text. Return only the decision and v1 proof codes."""
    try:
        if isinstance(proof, (str, bytes)):
            proof = loads(proof)
        data = json.dumps([proof, current_source, published], allow_nan=False).encode()
        if len(data) > 16 * 1024**2 or not VALIDATOR.is_valid(proof):
            return _report({})
        if not isinstance(approved_preview_sha256, str):
            return _report({})
        if any(not isinstance(file, dict) or type(file.get('size')) is not int
               for file in (current_source, published)):
            return _report({})
        return _report(_checks(proof, approved_preview_sha256, current_source, published))
    except (TypeError, ValueError, RecursionError, OverflowError):
        return _report({})
