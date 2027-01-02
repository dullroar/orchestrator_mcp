"""A local stdio server for verified MCP workflow composition."""
import asyncio
import functools
from dataclasses import asdict
from typing import Annotated, Any, Literal

from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.types import CallToolResult
from pydantic import Field

from bindings import compile_steps, describe, expand
from engine import load, plan_job, root_for, run, servers, start, status
from runtime import (ALLOWED, REGISTRY, Key, Name, Workflow, connect, contract, exclusive,
                     fleet_summary, identity, internal, public, read, require, safe_error, state_root, write)
import suite_advertise
from suite_catalog import COORDINATOR
from suite_discovery import export_descriptors, read_peer


async def check_discovery(ctx, call_next):
    # Check the raw keys and types before SDK coercion or validation can echo input.
    params = ctx.params or {}
    if (ctx.method == 'tools/call' and params.get('name') == 'capabilities'
            and not suite_advertise.valid_request(params.get('arguments'))):
        return CallToolResult(is_error=True, content=[],
                              structured_content=suite_advertise.error(COORDINATOR, 'invalid_request'))
    return await call_next(ctx)


mcp = MCPServer('orchestrator', version='1.0.0', log_level='WARNING', middleware=[check_discovery], instructions=(
    'Discover local peers, describe a tool, then validate and plan a workflow. '
    'Use relative paths. Review the plan before run_workflow. Poll workflow_status. '
    'Pass {"$file":"step_id","path":"name"} to use a verified file and '
    '{"$result":"step_id"} to pass a matching token or cursor. '
    'Request private result data only when needed. Keep the server open during jobs.'))


def tool(fn):
    @functools.wraps(fn)
    async def guarded(*args, **kwargs):
        try:
            return await fn(*args, **kwargs)
        except Exception as exc:
            return {'status': 'error', 'error': safe_error(exc)}
    return mcp.tool(structured_output=True)(guarded)


@tool
async def capabilities(contract_version: Literal[1], tool: Name = None,
                       limit: Annotated[int, Field(ge=1, le=100)] = 20,
                       cursor: Annotated[str, Field(min_length=1, max_length=4096)] = None,
                       ctx: Context = None) -> dict[str, Any]:
    """List workflow operations. Use contract_version 1. Repeat the query with next_cursor as cursor."""
    query = dict(contract_version=contract_version, limit=limit)
    if tool is not None:
        query['tool'] = tool
    if cursor is not None:
        query['cursor'] = cursor
    schemas = {t.name: (t.input_schema, t.output_schema) for t in await mcp.list_tools()}
    # Direct Python and MCPServer.call_tool calls have no negotiated session.
    protocol = suite_advertise.REVIEWED_PROTOCOL
    if ctx is not None:
        try:
            protocol = ctx.request_context.protocol_version
        except ValueError:
            pass
    return suite_advertise.page(COORDINATOR, export_descriptors(COORDINATOR), schemas, protocol, query)


@tool
async def discover_servers() -> dict[str, Any]:
    """List live tool names, revisions, missing and unclassified tools by server."""
    root = state_root()

    async def check(name):
        try:
            async with connect({name}, root) as clients:
                report = clients.diagnostics[name]
                return public(name), {key: report[key] for key in (
                    'revision', 'revision_status', 'contract_fingerprint', 'available',
                    'host_enabled', 'server_missing', 'unclassified')}
        except Exception as exc:
            return public(name), {'error': safe_error(exc), 'host_enabled': []}

    peers = dict(await asyncio.gather(*(check(name) for name in ALLOWED)))
    return fleet_summary(peers)


@tool
async def describe_tool(server: Name, tool: Name) -> dict[str, Any]:
    """Get a live input and output schema, description, contract digest and execution policy."""
    name = internal(server)
    require((name, tool) in REGISTRY, 'unapproved_tool')
    async with connect({name}, state_root()) as clients:
        version, schema = contract(clients, name, tool)
        item = clients[name][1][tool]
        return dict(server=public(name), tool=tool, description=item.description,
                    input_schema=item.input_schema, output_schema=item.output_schema,
                    version=version, schema_digest=schema, policy=asdict(REGISTRY[name, tool]),
                    discovery=await read_peer(clients, name, tool))


def select(workflow, workflow_id, parameters):
    require((workflow is None) != (workflow_id is None), 'choose_one_workflow')
    if workflow_id:
        doc = read(state_root() / ('saved-' + workflow_id))
        require(identity(doc) == workflow_id, 'changed_workflow')
        workflow = Workflow.model_validate(doc['workflow'])
    return expand(workflow, parameters or {})


@tool
async def validate_workflow(workflow: Workflow | None = None, workflow_id: Key | None = None,
                            parameters: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check a supplied or saved workflow against the live schemas and dependency order. No step runs."""
    flow = select(workflow, workflow_id, parameters)
    async with connect(servers(flow), state_root()) as clients:
        return dict(status='valid', steps=describe(compile_steps(clients, flow)))


@tool
async def save_workflow(name: Name, workflow: Workflow,
                        parameters: dict[str, Any] | None = None) -> dict[str, Any]:
    """Validate with sample parameters and save the original template locally. Use {"$param":"name"}."""
    flow = expand(workflow, parameters or {})
    async with connect(servers(flow), state_root()) as clients:
        compile_steps(clients, flow)
    doc = dict(name=name, workflow=workflow.model_dump())
    key = identity(doc)
    write(state_root() / ('saved-' + key), doc)
    return dict(workflow_id=key, name=name)


@tool
async def list_workflows(offset: int = 0, workflow_id: Key | None = None) -> dict[str, Any]:
    """List saved templates by name and ID. Request one ID to see its private definition."""
    root = state_root()
    if workflow_id:
        doc = read(root / ('saved-' + workflow_id))
        require(identity(doc) == workflow_id, 'changed_workflow')
        return doc
    paths = sorted(root.glob('saved-*'))
    require(0 <= offset <= len(paths), 'offset')
    rows = []
    for path in paths[offset:offset+100]:
        doc = read(path)
        require('saved-' + identity(doc) == path.name, 'changed_workflow')
        rows.append(dict(name=doc['name'], workflow_id=identity(doc), steps=len(doc['workflow']['steps'])))
    return dict(workflows=rows, next_offset=offset + 100 if offset + 100 < len(paths) else None)


@tool
async def plan_workflow(source_root: str, output_root: str,
                        workflow: Workflow | None = None, workflow_id: Key | None = None,
                        parameters: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check disjoint local roots, files and contracts. Return an approval token and unique job ID."""
    flow = select(workflow, workflow_id, parameters)
    return await plan_job(flow, source_root, output_root)


@tool
async def run_workflow(job_id: Key, token: Key) -> dict[str, Any]:
    """Start the reviewed plan in the background. Keep this server open and poll workflow_status."""
    return start(job_id, token, 'run')


@tool
async def resume_workflow(job_id: Key, token: Key) -> dict[str, Any]:
    """Resume after a stop, interruption or failure. Check receipts and refuse unconfirmed writes."""
    return start(job_id, token, 'resume')


@tool
async def workflow_status(job_id: Key, result_step: Name | None = None,
                          contract_version: Literal[1] | None = None) -> dict[str, Any]:
    """Request v1 for bounded summaries. Set result_step only to read a private result."""
    return await asyncio.to_thread(status, job_id, result_step, contract_version)


@tool
async def cancel_workflow(job_id: Key) -> dict[str, Any]:
    """Request a stop at the next step boundary. Never interrupt a write in progress."""
    job = root_for(job_id)
    load(job)
    require(read(job / 'status')['status'] in ('starting', 'running'), 'not_running')
    write(job / 'cancel', True)
    return dict(job_id=job_id, status='cancel_requested')


@tool
async def verify_workflow(job_id: Key) -> dict[str, Any]:
    """Recheck source identities, current peer contracts, every result and all output files."""
    job = root_for(job_id)
    with exclusive(job):
        return await run(job, load(job), 'verify')


if __name__ == '__main__':
    mcp.run()
