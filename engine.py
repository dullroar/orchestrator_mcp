"""Plan, execute and verify one immutable workflow under private state."""
import asyncio
import os
import secrets
import stat
from contextlib import ExitStack
from pathlib import Path

from bindings import attach_roots, compile_steps, describe, manifest, prepare
from runtime import (REGISTRY, Host, Workflow, artifact, connect,
                     exclusive, folder, fs, identity, internal, plain, read, require,
                     safe_error, separate, state_root, write)


class StopRequested(ValueError):
    """A cancellation arrived after the host checked the previous boundary."""


def root_for(job_id):
    require(len(job_id) == 64 and all(c in '0123456789abcdef' for c in job_id), 'bad_id')
    return folder(state_root() / ('job-' + job_id), output=True)


def load(job, token=None):
    bundle = read(job / 'plan')
    require(identity(bundle['plan']) == bundle['token'], 'changed_plan')
    require(bundle['plan']['job'] == job.name, 'wrong_job')
    if token is not None:
        require(secrets.compare_digest(bundle['token'], token), 'approval_required')
    return bundle['plan']


def roots(source, output, job):
    src, dst = folder(source), folder(output, output=True)
    separate(src, dst, job.parent)
    return {'source': src, 'output': dst, 'state': job}


def servers(flow):
    names = {internal(item.server) for item in flow.steps}
    require(all((internal(t.server), t.tool) in REGISTRY for t in flow.steps), 'unapproved_tool')
    return names


def results(job):
    path = job / 'receipts'
    return read(path) if path.exists() else {}


def collect(host, area, task_id):
    """Record every new file, including batch and tile outputs."""
    previous = {v['path'] for r in host.receipts.values() if r['status'] == 'verified'
                for v in r['outputs'] if v['root'] == 'output'}
    files = []
    for parent, dirs, names in os.walk(area, onerror=raise_error):
        for name in dirs + names:
            path = Path(parent) / name
            info = plain(path)
            fs.check(path, discover=True)
            rel = path.relative_to(host.roots['output']).as_posix()
            if stat.S_ISREG(info.st_mode) and rel not in previous:
                require(len(files) < 50000, 'output_limit')
                files.append(artifact(host.roots, 'output', rel, 'application/octet-stream',
                                      task_id, task_id, 'retained'))
    return sorted(files, key=lambda f: f.path)


def raise_error(exc):
    raise exc


def prior(job, receipts, deps):
    records = {}
    for key in deps:
        receipt = receipts[key]
        files = {Path(item['path']).relative_to(job.name).as_posix()
                 for item in receipt['outputs'] if item['root'] == 'output'}
        records[key] = dict(files=files, result=read(job / ('result-' + key)))
    return records


def binding(task, job, area):
    async def invoke(host, step, refs):
        if (job / 'cancel').exists():
            host.cancel()
            raise StopRequested('cancelled')
        args, _, _, chained = prepare(task, prior(job, host.receipts, step.depends))
        schema = host.clients[step.server][1][step.tool].input_schema
        args = attach_roots(schema, args, area if chained else host.roots['source'], area)
        write(job / 'status', dict(status='running', step=step.id))
        if not REGISTRY[step.server, step.tool].retryable:
            check_intent(job, host.receipts)
            write(job / 'intent', dict(step=step.id))
        try:
            value = await host.call(step.server, step.tool, **args)
        except Exception:
            if step.role != 'read':
                host.cancel()
            raise
        write(job / ('result-' + step.id), value)
        outputs = [artifact(host.roots, 'state', 'result-' + step.id, 'application/json',
                            step.id, step.id)]
        if step.role != 'read':
            outputs.extend(await asyncio.to_thread(collect, host, area, step.id))
        if (job / 'cancel').exists():
            host.cancel()
        return outputs
    return invoke


def receipt_check(host, plan, area, completed):
    if completed:
        require(set(host.receipts) == {s.id for s in plan.steps}, 'incomplete')
        host.verify()
    else:
        for key, receipt in host.receipts.items():
            if receipt['status'] == 'verified':
                require(receipt['policy'] == host.policy and receipt['fleet'] == host.snapshot, 'stale')
                for obj in receipt['outputs']:
                    from host import Artifact
                    Artifact.model_validate(obj).verify(host.roots)
    require(not collect(host, area, 'unclaimed'), 'untracked_output')


async def prepare_host(job, clients, flow, src, dst):
    host = Host(clients, roots(src, dst, job), {'workflow': identity(flow.model_dump()), 'version': 1},
                job / 'receipts')
    compiled = compile_steps(clients, flow)
    grants = await host.preflight('source', 'output', files=[], servers=sorted(servers(flow)))
    require(not grants['stage_for'], 'source_not_granted')
    for step, _, prior_input in compiled:
        if prior_input:
            grant = await host.call(step.server, 'list_roots')
            require(any(host.roots['output'].is_relative_to(Path(p)) for p in grant['input_roots']),
                    'handoff_not_granted')
    checked = await asyncio.to_thread(manifest, host, compiled)
    await asyncio.to_thread(host.plan, checked)
    return host, checked, compiled


async def plan_job(flow, source, output):
    base = state_root()
    job_id = secrets.token_hex(32)
    job = base / ('job-' + job_id)
    roots(source, output, job)
    names = servers(flow)
    job.mkdir(mode=0o700)
    async with connect(names, job) as clients:
        host, checked, compiled = await prepare_host(job, clients, flow, source, output)
        document = dict(job=job.name, workflow=flow.model_dump(), source=source, output=output,
                        snapshot=host.snapshot, manifest=identity(checked.model_dump()))
        token = identity(document)
        write(job / 'plan', dict(plan=document, token=token))
        write(job / 'status', dict(status='planned'))
        return dict(job_id=job_id, token=token, status='planned', steps=describe(compiled),
                    inputs=len(checked.artifacts), output_directory=str(Path(output) / job.name))


async def run(job, plan, mode):
    flow = Workflow.model_validate(plan['workflow'])
    async with connect(servers(flow), job) as clients:
        host, checked, _ = await prepare_host(job, clients, flow, plan['source'], plan['output'])
        require(plan['snapshot'] == host.snapshot, 'fleet_changed')
        require(plan['manifest'] == identity(checked.model_dump()), 'inputs_changed')
        area = host.roots['output'] / job.name
        if mode == 'run' or (mode == 'resume' and not area.exists() and not host.receipts):
            area.mkdir(mode=0o700)
        folder(area, output=True)
        await asyncio.to_thread(receipt_check, host, checked, area, mode == 'verify')
        if mode == 'verify':
            return dict(status='verified', steps=host.status())
        if (job / 'cancel').exists():
            return dict(status='cancelled')
        handlers = {t.id: binding(t, job, area) for t in flow.steps}
        report = await host.run(checked, handlers)
        if 'failed' in report.values() or 'blocked' in report.values():
            if any(row.get('error') == 'StopRequested' for row in host.receipts.values()):
                return dict(status='cancelled')
            return dict(status='failed')
        if host.cancelled and len(report) < len(flow.steps):
            return dict(status='cancelled')
        await asyncio.to_thread(receipt_check, host, checked, area, True)
        return dict(status='verified')


def check_intent(job, receipts):
    marker = job / 'intent'
    if marker.exists():
        key = read(marker)['step']
        require(receipts.get(key, {}).get('status') == 'verified', 'uncertain_write')


async def worker(job, plan, mode, claim):
    try:
        try:
            status = await run(job, plan, mode)
        except Exception as exc:
            status = dict(status='failed', error=safe_error(exc))
        write(job / 'status', status)
    finally:
        claim.close()


_active = set()


def start(job_id, token, mode):
    job = root_for(job_id)
    plan = load(job, token)
    with ExitStack() as lock:
        lock.enter_context(exclusive(job))
        status = read(job / 'status')['status']
        require(status == 'planned' if mode == 'run' else status in
                ('running', 'failed', 'cancelled', 'starting'), 'invalid_transition')
        check_intent(job, results(job))
        if (job / 'cancel').exists():
            (job / 'cancel').unlink()
        write(job / 'status', dict(status='starting'))
        task = asyncio.create_task(worker(job, plan, mode, lock.pop_all()))
        _active.add(task)
        task.add_done_callback(_active.discard)
    return dict(job_id=job_id, status='starting')


def status(job_id, result_step=None):
    job = root_for(job_id)
    load(job)
    current = read(job / 'status')
    receipts = results(job)
    if current['status'] in ('running', 'starting'):
        try:
            with exclusive(job):
                current = read(job / 'status')
                if current['status'] in ('running', 'starting'):
                    current['status'] = 'interrupted'
        except ValueError as exc:
            require(str(exc) == 'job_busy', 'lock_error')
    current['steps'] = {key: {k: v for k, v in row.items() if k in ('status', 'error')}
                        for key, row in receipts.items()}
    current['job_id'] = job_id
    current['cancel_requested'] = (job / 'cancel').exists()
    if result_step is not None:
        require(receipts.get(result_step, {}).get('status') == 'verified', 'result_unavailable')
        from host import Artifact
        result = Artifact.model_validate(receipts[result_step]['outputs'][0])
        require(result.path == 'result-' + result_step and result.root == 'state', 'wrong_result')
        path = result.verify({'state': job})
        if path.stat().st_size <= 256 * 1024:
            current['result'] = read(path)
        else:
            current['private_result_path'] = str(path)
        current['outputs'] = [item['path'] for item in receipts[result_step]['outputs'][1:101]]
        current['file_count'] = len(receipts[result_step]['outputs']) - 1
    return current
