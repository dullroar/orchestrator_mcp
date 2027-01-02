"""Plan, execute and verify one immutable workflow under private state."""
import asyncio
import json
import os
import secrets
import stat
from contextlib import ExitStack
from pathlib import Path

from bindings import (METADATA_SCANS, attach_roots, compile_workflow, describe, directory_files,
                      directory_scan, manifest, prepare)
from runtime import (REGISTRY, Host, Workflow, artifact, connect,
                     exclusive, folder, fs, identity, internal, plain, public, read, require,
                     safe_error, separate, state_root, write)
from host import Artifact, ToolFailure
from suite_contract import operation
from suite_results import project_result, public_summary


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


def prior(job, receipts, deps, tasks):
    records = {}
    for key in deps:
        receipt = receipts[key]
        files = {Path(item['path']).relative_to(job.name).as_posix()
                 for item in receipt['outputs'] if item['root'] == 'output'}
        value = read(job / ('result-' + key))
        producer = tasks[key]
        view = project_result(public(producer.server), producer.tool, value)
        records[key] = dict(files=files, result=value, status=view['status'])
    return records


def cursor_history(task, tasks, job, op):
    """Follow only the checked continuation chain for this selection."""
    page = op['continuation']
    seen = set()
    if page:
        while True:
            value = task.arguments.get(page['field'])
            if not isinstance(value, dict):
                if value is not None:
                    seen.add(value)
                break
            task = tasks[value['$result']]
            seen.add(read(job / ('result-' + task.id))[page['next']])
    return seen


def check_evidence(area, op, args, view, value, refs, outputs, approved):
    """Compare the peer's claims with the selected inputs and actual new files."""
    files = {Path(obj.path).relative_to(area.name).as_posix(): obj for obj in outputs}
    preview = view['status'] == 'preview'
    if op['approval'] == 'preview_token':
        require(preview == args.get('preview', True), 'preview_mismatch')
    if op['approval'] == 'token':
        require(not preview or args.get('token') is None, 'preview_mismatch')
    if preview:
        require(not files, 'unexpected_output')
    else:
        for rule in op['outputs']:
            dest = args.get(rule['field'])
            if not dest:
                continue
            batch = any(isinstance(args.get(i['field']), str) and i['glob']
                        and args.get(i.get('selector'), True)
                        and any(c in args[i['field']] for c in '*?') for i in op['inputs'])
            kind = rule.get('on_glob', rule['kind']) if batch else rule['kind']
            if kind == 'file':
                require(dest in files, 'missing_output')
                require(len(files) == 1, 'unexpected_output')
                reported = value.get(rule['field'])
                if isinstance(reported, str):
                    require(Path(reported) in (Path(dest), area / dest), 'wrong_destination')
                if view['server'] == 'ffmpeg' and 'artifact' in value:
                    require(value['artifact']['size_bytes'] == files[dest].size, 'changed')
            elif 'directory' in kind:
                require(all(Path(path).is_relative_to(dest) for path in files), 'unexpected_output')
    if view['server'] == 'archive' and op['tool'] == 'create_zip' and not preview:
        require(value['sha256'] == files[args['destination']].sha256
                and value['token'] == args.get('token'), 'changed')
    if view['server'] == 'file_metadata' and op['tool'] in ('preserve_metadata', 'verify_metadata_record'):
        root = 'output' if args.get('input_root') == str(area) else 'source'
        inputs = {obj.path if root == 'source' else Path(obj.path).relative_to(area.name).as_posix():
                  obj.sha256 for obj in refs if obj.root == root}
        require(value['source_sha256'] == inputs[args['source']], 'changed')
        if op['tool'] == 'verify_metadata_record':
            if 'record_sha256' in value:
                require(value['record_sha256'] == inputs[args['record']], 'changed')
        elif not preview:
            require(approved['record_sha256'] == value['record_sha256'] ==
                    files[args['destination']].sha256, 'changed')


def check_directory(host, step, request, refs, result=None):
    """A prior step or the peer itself can change membership after preflight."""
    root = host.roots['source']
    expected = [ref for ref in refs if ref.root == 'source']
    selected = directory_files(root, step, request)
    names = sorted(ref.path for ref in expected)
    require([path.relative_to(root).as_posix() for path in selected] == names, 'inputs_changed')
    if result is None:
        # Host.run has already verified the input digests before dispatch.
        return
    if step.server == 'vips':
        require([item.get('input_path') for item in result['results']] == names, 'selection_mismatch')
    elif step.tool == 'export_metadata_csv':
        require(result['file_count'] == len(names), 'selection_mismatch')
    else:
        require([item['path'] for item in result['files']] == names, 'selection_mismatch')
    for ref in expected:
        ref.verify(host.roots)


async def check_handoffs(host, tasks, consumer, area, handoffs, refs):
    """Recheck both live grants at dispatch, after the producer has finished."""
    if not handoffs:
        return
    reads = await host.call(consumer, 'list_roots')
    for key, name in sorted(handoffs):
        writes = await host.call(internal(tasks[key].server), 'list_roots')
        path = area / name
        for grant, field in ((reads, 'input_roots'), (writes, 'output_roots')):
            require(any(Path(p).is_absolute() and path.is_relative_to(p) for p in grant[field]),
                    'handoff_not_granted')
        ref, = (r for r in refs if r.root == 'output' and r.producer == key
                and r.path == path.relative_to(host.roots['output']).as_posix())
        require(plain(ref.verify(host.roots)).st_nlink == 1, 'link')


def binding(task, job, area, tasks=None, request=None):
    async def invoke(host, step, refs):
        if (job / 'cancel').exists():
            host.cancel()
            raise StopRequested('cancelled')
        previous = prior(job, host.receipts, step.depends, tasks)
        handoffs = set()
        args, _, _, chained = prepare(task, previous, handoffs=handoffs)
        await check_handoffs(host, tasks, step.server, area, handoffs, refs)
        schema = host.clients[step.server][1][step.tool].input_schema
        args = attach_roots(schema, args, area if chained else host.roots['source'], area)
        typed = 'mapping' in host.local_policy
        owner = public(step.server)
        failure = job / ('failure-' + step.id)
        if typed:
            op = operation(owner, step.tool)
            seen = cursor_history(task, tasks, job, op)
            failure.unlink(missing_ok=True)
        scan = typed and request is not None and directory_scan(step.server, step.tool, op['inputs'])
        if scan:
            await asyncio.to_thread(check_directory, host, step, request, refs)
        write(job / 'status', dict(status='running', step=step.id))
        if not REGISTRY[step.server, step.tool].retryable:
            check_intent(job, host.receipts)
            write(job / 'intent', dict(step=step.id))
        try:
            value = await host.call(step.server, step.tool, **args)
        except Exception as exc:
            if step.role != 'read':
                host.cancel()
            if typed:
                error = isinstance(exc, (ToolFailure, ValueError))
                code = exc.code if isinstance(exc, ToolFailure) else 'tool_failed'
                view = project_result(owner, step.tool, dict(code=code),
                                      is_error=error, transport_error=not error)
                if (owner == 'pandoc' and step.tool == 'pandoc_convert'
                        and isinstance(exc, ValueError) and str(exc) == 'conversion_failed'
                        and hasattr(exc, 'private_result')):
                    batch = project_result(owner, step.tool, exc.private_result)
                    if batch['status'] in ('partial', 'error'):
                        view = batch
                write(failure, view)
            raise
        write(job / ('result-' + step.id), value)
        if typed:
            view = project_result(owner, step.tool, value, seen_cursors=seen)
            if view['status'] not in ('ok', 'preview'):
                write(failure, view)
                if step.role != 'read':
                    host.cancel()
                require(False, 'incomplete_result')
        outputs = [artifact(host.roots, 'state', 'result-' + step.id, 'application/json',
                            step.id, step.id)]
        if step.role != 'read':
            outputs.extend(await asyncio.to_thread(collect, host, area, step.id))
        if typed:
            try:
                if scan:
                    await asyncio.to_thread(check_directory, host, step, request, refs, value)
                preview = task.arguments.get('expected_preview')
                approved = previous[preview['$result']]['result'] if preview else None
                check_evidence(area, op, args, view, value, refs, outputs[1:], approved)
            except (OSError, ValueError):
                if step.role != 'read':
                    host.cancel()
                write(failure, dict(view, status='error', errors=['verification_failed']))
                raise
        if (job / 'cancel').exists():
            host.cancel()
        return outputs
    return invoke


def receipt_check(host, plan, area, completed):
    require(host.receipts.keys() <= {s.id for s in plan.steps}, 'unknown_receipt')
    if completed:
        require(len(host.receipts) == len(plan.steps), 'incomplete')
    for step in plan.steps:
        receipt = host.receipts.get(step.id, {})
        if receipt.get('status') != 'verified':
            require(not completed, 'incomplete')
            continue
        # Host.run executes again on a cache miss. A changed verified key
        # must stop resume before the host can repeat a write.
        deps = [host.receipts.get(key, {}) for key in step.depends]
        require(all(dep.get('status') == 'verified' for dep in deps), 'incomplete')
        refs = [plan.artifacts[k].model_dump() for k in step.inputs]
        refs.extend(obj for dep in deps for obj in dep['outputs'])
        require(receipt['policy'] == host.policy and receipt['fleet'] == host.snapshot
                and receipt['contract'] == step.schema_digest and receipt['version'] == step.version
                and receipt['key'] == identity([host.policy, host.snapshot, step.model_dump(), refs, deps]),
                'stale')
        outputs = receipt['outputs']
        require(outputs and outputs[0]['path'] == 'result-' + step.id
                and outputs[0]['root'] == 'state', 'wrong_result')
        for index, obj in enumerate(outputs):
            require(obj['producer'] == step.id and (not index or obj['root'] == 'output'
                    and Path(obj['path']).is_relative_to(area.name)), 'wrong_producer')
            if not completed:
                Artifact.model_validate(obj).verify(host.roots)
    if completed:
        host.verify()
    require(not collect(host, area, 'unclaimed'), 'untracked_output')


async def prepare_host(job, clients, flow, src, dst):
    tasks, compiled, policy = compile_workflow(clients, flow)
    host = Host(clients, roots(src, dst, job), policy, job / 'receipts')
    grants = await host.preflight('source', 'output', files=[], servers=sorted(servers(flow)))
    require(not grants['stage_for'], 'source_not_granted')
    for step, _, prior_input in compiled:
        if prior_input:
            grant = await host.call(step.server, 'list_roots')
            require(any(host.roots['output'].is_relative_to(Path(p)) for p in grant['input_roots']),
                    'handoff_not_granted')
    if any(t.request is not None and internal(t.server) == 'metadata' and t.tool in METADATA_SCANS
           for t in flow.steps):
        # Named read-only trees are excluded from default scans. The peer
        # reports their aliases but does not disclose which paths they cover.
        caps = await host.call('metadata', 'capabilities')
        require(caps.get('input_roots') == ['default'], 'unbound_metadata_aliases')
    checked = await asyncio.to_thread(manifest, host, compiled, flow,
                                      vips_limit=grants['limits'].get('vips', 32))
    await asyncio.to_thread(host.plan, checked)
    return host, checked, compiled, tasks


async def plan_job(flow, source, output):
    base = state_root()
    job_id = secrets.token_hex(32)
    job = base / ('job-' + job_id)
    roots(source, output, job)
    names = servers(flow)
    job.mkdir(mode=0o700)
    async with connect(names, job) as clients:
        host, checked, compiled, _ = await prepare_host(job, clients, flow, source, output)
        document = dict(job=job.name, workflow=flow.model_dump(), source=source, output=output,
                        snapshot=host.snapshot, manifest=identity(checked.model_dump()))
        if 'mapping' in host.local_policy:
            document['mapping'] = host.local_policy['mapping']
        token = identity(document)
        write(job / 'plan', dict(plan=document, token=token))
        write(job / 'status', dict(status='planned'))
        return dict(job_id=job_id, token=token, status='planned', steps=describe(compiled),
                    inputs=len(checked.artifacts), output_directory=str(Path(output) / job.name))


async def run(job, plan, mode):
    flow = Workflow.model_validate(plan['workflow'])
    async with connect(servers(flow), job) as clients:
        host, checked, _, tasks = await prepare_host(job, clients, flow, plan['source'], plan['output'])
        require(plan.get('mapping') == host.local_policy.get('mapping'), 'mapping_changed')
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
        handlers = {t.id: binding(tasks[t.id], job, area, tasks, t.request) for t in flow.steps}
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


def result_view(job, plan, task, receipt):
    if receipt['status'] == 'failed':
        failure = job / ('failure-' + task.id)
        if not failure.exists():
            return None
        view = read(failure)
        require((view['server'], view['tool']) == (public(task.server), task.tool)
                and view['status'] in ('partial', 'error', 'cancelled')
                and not view['artifacts'], 'wrong_result')
        return view
    if receipt['status'] != 'verified':
        return None
    require(receipt['fleet'] == plan['snapshot'], 'stale')
    result, *files = [Artifact.model_validate(obj) for obj in receipt['outputs']]
    require(result.root == 'state' and result.path == 'result-' + task.id
            and result.producer == task.id, 'wrong_result')
    native = read(result.verify({'state': job}))
    owner = public(task.server)
    view = project_result(owner, task.tool, native)
    # A batch receipt does not identify which item wrote each file.
    # Do not infer that association from sorted paths or peer text.
    if files and view['status'] == 'ok' and len(view['items']) == 1:
        artifacts = []
        for index, obj in enumerate(files):
            require(obj.producer == task.id and obj.root == 'output'
                    and Path(obj.path).is_relative_to(job.name), 'wrong_producer')
            obj.verify({'output': Path(plan['output'])})
            artifacts.append(dict(id=f'file.{index}', item_id=view['items'][0]['id'],
                                  verified=True, sha256=obj.sha256))
        view = project_result(owner, task.tool, native, artifacts=artifacts)
    return view


def status(job_id, result_step=None, contract_version=None):
    job = root_for(job_id)
    plan = load(job)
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
    if contract_version is not None:
        require(contract_version == 1, 'unsupported_version')
        for task in Workflow.model_validate(plan['workflow']).steps:
            if task.id not in receipts:
                continue
            row = current['steps'][task.id]
            row.pop('error', None)
            view = result_view(job, plan, task, receipts[task.id])
            if view is not None:
                row['summary'] = public_summary(view)
                if task.id == result_step:
                    if len(json.dumps(view)) <= 256 * 1024:
                        current['result'] = view
                    else:
                        prefix = 'failure-' if row['status'] == 'failed' else 'result-'
                        current['private_result_path'] = str(job / (prefix + task.id))
        require(result_step is None or 'result' in current or 'private_result_path' in current,
                'result_unavailable')
        return current
    if result_step is not None:
        require(receipts.get(result_step, {}).get('status') == 'verified', 'result_unavailable')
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
