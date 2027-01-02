"""Export reviewed seed descriptors and read advisory discovery on host sessions."""
import asyncio

from jsonschema import Draft202012Validator

from runtime import REGISTRY, contract, public, require
from suite_advertise import REVIEWED_PROTOCOL, error, schema_digest
from suite_catalog import COORDINATOR
from suite_contract import SCHEMA, _rows, loads, operation, validate


# Proposed discovery signatures only. Step 12 checks the candidate schemas.
# Keep the baseline intact. These additions do not register host routes.
LEGACY = {'archive', 'file_metadata', 'mbox', 'vips'}
ADDITIONS = {'ffmpeg': 'media', 'gpx': 'gpx', 'pandoc': 'document', COORDINATOR: 'workflow'}
CAP = 'capabilities'

# Reviewed coordinator changes from the original catalog. Three tools
# accept Task.request. Only workflow_status adds a top-level option.
WORKFLOW_DIGESTS = {
    'validate_workflow': '4dc7faa1d3d6120010505a99125e4a09a2fe4ff7da0a71c6eb4ea528bc0f7950',
    'save_workflow': '6f2c58e8d8b3a4939382a8afff8816454fadb76e065166c41ac143182c85449b',
    'plan_workflow': 'ec8fd39b9c25e2209229d0de3ae131783fa53eca986ac91e37d3ccb9dd57d517',
    'workflow_status': '9bcc94afa51c053d8a4a93d3e1b9c13afab38ea35543e164f7d3bc95adbf3c29',
}


def discovery_signature(server):
    """Return the proposed tools/list schemas for a seed or the coordinator."""
    require(server in LEGACY or server in ADDITIONS, 'unknown_server')
    defs = SCHEMA['$defs']
    fields = {name: dict(defs[rule['$ref'].split('/')[-1]] if '$ref' in rule else rule)
              for name, rule in defs['discovery_request']['properties'].items()}
    fields['tool']['default'] = fields['cursor']['default'] = None
    inputs = dict(type='object', properties=fields)
    if server in {'file_metadata', 'ffmpeg', 'vips'}:
        inputs['additionalProperties'] = False
    if server in LEGACY:
        fields['contract_version']['default'] = None
        # Archive also accepts the original optional scope arguments.
        for key, default in _rows()[server, CAP]['inputs']['defaults'].items():
            fields[key] = (dict(default=None, anyOf=[dict(type='string'), dict(type='null')])
                           if default is None else dict(default=default, type='boolean'))
    else:
        inputs['required'] = ['contract_version']
    output = None if server in {'vips', 'ffmpeg'} else dict(type='object', additionalProperties=True)
    return inputs, output


def _capability(server):
    inputs, output = discovery_signature(server)
    if server in LEGACY:
        op = operation(server, CAP)
    else:
        op = dict(tool=CAP, action='discover', subject=ADDITIONS[server] + '.capabilities',
                  meaning='support', inputs=[], outputs=[], units={}, approval='none',
                  effect='read', private=False, proofs=['native_status'], probe=None,
                  limits=dict(request_bytes=524288, timeout_seconds=None if server == COORDINATOR else 600),
                  native_only='Use discovery outside workflow steps.', details={},
                  availability='unknown', reason='not_probed')
    op.update(schema_digest=schema_digest(inputs, output, REVIEWED_PROTOCOL),
              options=[dict(field=k, type=inputs['properties'][k]['type'],
                            required=k in inputs.get('required', ()))
                       for k in SCHEMA['$defs']['discovery_request']['properties']],
              continuation=dict(field='cursor', type='string', next='next_cursor',
                                terminal=None, query='same_selection'))
    validate('operation', op)
    return op


def export_descriptors(server, *, legacy=False):
    """Return a fresh JSON object for one public server. Ship it with suite_advertise.py."""
    result = {tool: operation(owner, tool) for owner, tool in _rows() if owner == server}
    require(result, 'unknown_server')
    if not legacy:
        result[CAP] = _capability(server)
        if server == COORDINATOR:
            for tool, digest in WORKFLOW_DIGESTS.items():
                result[tool]['schema_digest'] = digest
            result['workflow_status']['options'].append(
                dict(field='contract_version', type='integer|null', required=False))
    return result


def _check_route(clients, name, op):
    tool = op['tool']
    rule = REGISTRY.get((name, tool))
    require(rule and name in clients and tool in clients.diagnostics[name]['host_enabled'], 'disabled')
    require((rule.effect, rule.private, rule.timeout_seconds) ==
            (op['effect'], op['private'], op['limits']['timeout_seconds']), 'policy_changed')
    require(contract(clients, name, tool)[1] == op['schema_digest'], 'contract_changed')


async def _request(clients, name, query):
    # Host.call(server, tool, **args) cannot pass a native argument named
    # "tool". Only send this read after checking its policy and exact digest.
    _check_route(clients, name, _capability(public(name)))
    session, tools, _ = clients[name]
    spec = tools[CAP]
    validate('discovery_request', query)
    require(Draft202012Validator(spec.input_schema).is_valid(query), 'schema_mismatch')
    timeout = REGISTRY[name, CAP].timeout_seconds
    reply = await asyncio.wait_for(session.call_tool(CAP, query), timeout)
    require(not reply.is_error, 'probe_failed')
    page = reply.structured_content
    if page is None:
        require(len(reply.content) == 1, 'bad_response')
        page = loads(reply.content[0].text)
    if spec.output_schema is not None:
        require(Draft202012Validator(spec.output_schema).is_valid(page), 'bad_response')
    validate('discovery', page)
    return page


def _project(op, item):
    """Retain reviewed fields. A positive claim alone cannot prove native support."""
    require(dict(item, availability=op['availability'], reason=op['reason']) == op,
            'descriptor_changed')
    if item['availability'] == 'unavailable':
        return dict(op, availability='unavailable', reason='peer_unavailable')
    return op


async def _read_pages(clients, name, expected, query):
    # Validate every page against the reviewed selection. Never publish peer
    # warnings, reason strings, cursors or free text, even with a valid schema.
    names = sorted(expected)
    rows, seen = [], set()
    warned = False
    while True:
        page = await _request(clients, name, query)
        require(page['server'] == public(name) and page['status'] == 'ok', 'bad_response')
        require(len(page['operations']) <= query['limit'], 'invalid_page')
        warned |= bool(page['warnings'])
        for item in page['operations']:
            require(len(rows) < len(names) and item['tool'] == names[len(rows)], 'invalid_page')
            rows.append(_project(expected[item['tool']], item))
        cursor = page['next_cursor']
        if cursor is None:
            require(len(rows) == len(names), 'incomplete_page')
            return rows, ['peer_warning'] if warned else []
        require(page['operations'] and len(rows) < len(names) and cursor not in seen, 'invalid_page')
        seen.add(cursor)
        query = dict(query, cursor=cursor)


async def read_peer(clients, name, tool=None):
    """Read one qualified tool or all pages. Never retry a failed v1 call as legacy."""
    server = public(name)
    try:
        tools = clients[name][1]
        if CAP in tools:
            digest = contract(clients, name, CAP)[1]
            old = server in LEGACY and digest == operation(server, CAP)['schema_digest']
        else:
            require(server not in LEGACY, 'missing_capabilities')
            old = True
        descriptors = export_descriptors(server, legacy=old)
        query = dict(contract_version=1, limit=20)
        if tool is not None:
            query['tool'] = tool
            descriptors = {tool: descriptors[tool]}
        else:
            require(tools.keys() == descriptors.keys(), 'listing_changed')
        for op in descriptors.values():
            _check_route(clients, name, op)
        if old:
            rows = [descriptors[key] for key in sorted(descriptors)]
            warnings = ['legacy_schema']
        else:
            rows, warnings = await _read_pages(clients, name, descriptors, query)
        result = dict(contract_version=1, server=server, status='ok', operations=rows,
                      next_cursor=None, warnings=warnings)
        validate('discovery', result)
        return result
    except Exception:
        return error(server, 'discovery_failed')
