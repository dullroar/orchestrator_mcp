"""Read-only peer checks. Use candidates() before importing the host in step 12.

Set REPOS_ROOT, RALPH_WORK and RALPH_REPO for the runner. Set each
ORCHESTRATOR_<INTERNAL_ID>_PYTHON to an absolute interpreter for staging.
Pass the returned environment to a fresh process inside the context.
"""
import argparse
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile


PLAN = Path(__file__).resolve().parents[1]
CHILD = 'suite-contracts-v1'
# fanout.digest includes every path and byte, including the original gates.
SEEDS = {
    'archive_mcp': '7309925cee589496ce4a70631c8989a36faea22046d1e233508d2adfce07bf3e',
    'ffmpeg_mcp': '26e25d9669bfe53ce44914338c17c72a6d86214c9d47f79a2b0b3366ed8b78ee',
    'gpx_mcp': '2ae224bdd7589fab846d47c77c5ce98913288cd64956fd83174db1323797ac21',
    'mbox_mcp': '76f4944b95bca70fc18bc2a2be942ec6701f868806770490f32c62e3e5ceb401',
    'metadata_mcp': '85ba5bfc35a8fdc13dadbaedcf9e6eccf7567dac76144b345826c94943761eca',
    'pandoc_mcp': '9d82648f7cb9651dda5498748cdc3ad21e611cadca3fc88c85fc96ed9f1509bf',
    'vips_mcp': '6f1fe84f5ce3a6ffd838f76db233afa68897f3625549e3c28181715204864ce4',
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


@contextmanager
def runner():
    lib = Path(os.environ['RALPH_REPO']) / 'lib'
    require(lib.is_absolute() and (lib / 'fanout.py').is_file(), 'missing runner')
    old = sys.path[:]
    try:
        sys.path.insert(0, str(lib))
        import fanout
        import levels
        require(fanout.HERE == lib.resolve(), 'wrong runner')
        yield fanout, levels
    finally:
        sys.path[:] = old


def reviewed(fanout, plan):
    wave = fanout.Wave(plan, 'peers')
    require(wave.state.resolve() == wave.state, 'substituted wave state')
    require({row['repo'] for row in wave.rows} == SEEDS.keys(), 'wrong target set')
    for row in wave.rows:
        name = row['repo']
        require(row == dict(repo=name, base='main', child_plan=CHILD, mode='seed',
                            source='seeds/' + name, run='yes'), 'wrong target: ' + name)
        source = wave.plan_dir / row['source']
        require(source.resolve() == source and
                fanout.digest(fanout.seed_files(wave, row)) == SEEDS[name], 'changed seed: ' + name)
    return wave


def run_driver(fanout, wave, command):
    result = subprocess.run([sys.executable, '-I', '-B', str(fanout.HERE / 'fanout.py'), command,
                             '--plan-dir', str(wave.plan_dir), '--wave', wave.name],
                            env=fanout.git_env(), text=True, capture_output=True, timeout=180)
    require(result.returncode == 0, result.stderr or 'fanout failed')
    return result.stdout.splitlines()


def ready(plan=PLAN):
    with runner() as (fanout, levels), tempfile.TemporaryDirectory() as tmp:
        wave = reviewed(fanout, plan)
        reports = run_driver(fanout, wave, 'ready')
        for row in wave.rows:
            name = row['repo']
            require(any(line.startswith(f'{name}: ready seed {CHILD} on main ') for line in reports),
                    'missing ready result: ' + name)
            declaration = Path(tmp) / 'test-levels.toml'
            repo = wave.root / name
            base = fanout.ref(repo, 'refs/heads/main')
            raw = fanout.blob(repo, base, declaration.name)
            require(raw, 'missing test-levels.toml: ' + name)
            declaration.write_bytes(raw)
            data = levels.load(declaration)
            seed = wave.plan_dir / row['source']
            checker = Path(tmp) / 'plan_preflight.py'
            raw = fanout.blob(repo, base, 'scripts/plan_preflight.py')
            require(raw, 'missing plan_preflight.py: ' + name)
            checker.write_bytes(raw)
            subprocess.run([sys.executable, '-I', '-B', str(checker), str(seed)],
                           cwd=tmp, check=True, timeout=30, stdout=subprocess.PIPE)
            # Fan-out runs each child with one job. The exclusive-gates
            # restriction applies only to parallel jobs within a child.
            require(not (seed / 'loop.yaml').exists(), 'review child concurrency')
            for path in (seed / 'steps').glob('*.md'):
                meta = fanout.parse_front_matter(path.read_text(encoding='utf-8'))
                require(meta['id'] == path.stem and meta['status'] == 'pending' and
                        meta['test_level'] == 'full' and meta['gate'] and not meta['evidence'],
                        'invalid step: ' + path.stem)
                owed = levels.owed(data, declaration, meta['touches'], meta['test_level'])
                require(owed['level'] == 'full', 'missing full level: ' + name)
        return reports


def clean(fanout, path):
    require(path.resolve(strict=True) == path and
            not fanout.git_text(path, 'status', '--porcelain', '--untracked-files=all'),
            'dirty or substituted checkout: ' + path.name)


def verified_heads(fanout, wave):
    # Check record paths before the runner reads Git objects and evidence.
    records = {}
    for row in wave.rows:
        name = row['repo']
        path = wave.record_path(row)
        require(path.resolve() == path, 'substituted record: ' + name)
        rec = wave.record(row)
        require(rec and rec['status'] == 'done' and rec['exit_code'] == 0, 'unfinished: ' + name)
        for path, key in [(wave.runtime(row), 'runtime'), (wave.worktree(row), 'worktree'),
                          (wave.root / name, 'path')]:
            require(path.resolve() == path and rec[key] == str(path), 'wrong ' + key)
        for key in ('base_sha', 'seed_commit', 'final_sha'):
            require(fanout.SHA.fullmatch(rec[key] or ''), 'invalid ' + key)
        for item in rec.get('amendments', []) + rec.get('followups', []):
            require(fanout.SHA.fullmatch(item['commit']), 'invalid recorded commit')
        records[name] = rec
    reports = run_driver(fanout, wave, 'verify')
    heads, seen = {}, set()
    for row in wave.rows:
        name = row['repo']
        rec = records[name]
        require(wave.record(row) == rec, 'record changed: ' + name)
        repo, base, files = fanout.check_target(wave, row, rec, seen)
        if wave.worktree(row).exists():
            clean(fanout, wave.worktree(row))
        seed, final = rec['seed_commit'], rec['final_sha']
        head = fanout.ref(repo, 'refs/heads/plan/' + CHILD)
        plan_tree = wave.runtime(row) / 'worktrees' / '_plan'
        if plan_tree.exists():
            clean(fanout, plan_tree)
            require(fanout.ref(plan_tree, 'HEAD') == head and
                    str(plan_tree) in fanout.worktree_paths(repo), 'stale plan checkout: ' + name)
        require(fanout.SHA.fullmatch(head or '') and base == rec['base_sha'] and seed != final and seed != head
                and fanout.seed_commit_matches(repo, seed, base, files), 'stale base or seed: ' + name)
        declaration = fanout.blob(repo, base, 'test-levels.toml')
        require(declaration and declaration == fanout.blob(repo, head, 'test-levels.toml'),
                'missing or changed levels: ' + name)
        require(head == fanout.expected_head(repo, rec) and
                f'{name}: verified done {head}{fanout.amendment_note(rec)}' in reports,
                'unverified head: ' + name)
        # The runner verifies the final commit. Recheck evidence and original
        # gates on the actual tip, including any recorded follow-up.
        fanout.check_result(wave, row, rec, head)
        for path, raw in files.items():
            if not path.startswith(f'plans/{CHILD}/steps/'):
                continue
            original = fanout.parse_front_matter(raw.decode())
            current = fanout.parse_front_matter(fanout.blob(repo, head, path).decode())
            log = wave.runtime(row) / 'logs' / ('gate-' + original['id'] + '.out')
            require(log.is_file() and log.resolve() == log, 'missing gate log: ' + path)
            require(current['gate'] == original['gate'] and current['test_level'] == 'full'
                    and fanout.EVIDENCE.fullmatch(current['evidence']), 'changed gate or evidence: ' + path)
        if head != final:
            fanout.check_acceptance(dict(rec, final_sha=head))
        heads[name] = head
    return heads


def interpreters():
    settings = {}
    for name in SEEDS:
        key = 'ORCHESTRATOR_' + name.removesuffix('_mcp').upper() + '_PYTHON'
        path = Path(os.environ.get(key, ''))
        require(path.is_absolute() and '..' not in path.parts and path.is_file()
                and os.access(path, os.X_OK), 'set an executable ' + key)
        # Preserve the venv path. Resolving a Python symlink loses that environment.
        settings[key] = str(path)
    return settings


@contextmanager
def candidates(plan=PLAN):
    """Yield (subprocess environment overrides, exact heads) for fresh, detached clones."""
    with runner() as (fanout, _):
        wave = reviewed(fanout, plan)
        heads = verified_heads(fanout, wave)
        settings = interpreters()
        with tempfile.TemporaryDirectory(prefix='suite-', dir=wave.work) as tmp:
            parent = Path(tmp)
            for name, head in heads.items():
                source, dest = wave.root / name, parent / name
                fanout.git(parent, 'clone', '--quiet', '--no-local', '--no-checkout',
                           '--single-branch', '--branch', 'plan/' + CHILD, str(source), str(dest))
                fanout.git(dest, 'checkout', '--quiet', '--detach', head)
                clean(fanout, dest)
                require(fanout.ref(dest, 'HEAD') == head and (dest / 'server.py').is_file()
                        and (dest / 'server.py').resolve() == dest / 'server.py', 'invalid checkout: ' + name)
            require(verified_heads(fanout, wave) == heads, 'wave changed during staging')
            yield dict(settings, ORCHESTRATOR_REPOS=tmp), heads


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['ready', 'verify'])
    args = parser.parse_args()
    if args.command == 'ready':
        print(*ready(), sep='\n')
    else:
        with runner() as (driver, _):
            for repo, sha in verified_heads(driver, reviewed(driver, PLAN)).items():
                print(repo, sha)
