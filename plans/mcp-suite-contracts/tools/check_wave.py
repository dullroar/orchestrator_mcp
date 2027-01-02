"""Read-only peer checks. Use candidates() before importing the host in step 12.

Set REPOS_ROOT, RALPH_WORK and RALPH_REPO for the runner. Set each
ORCHESTRATOR_<INTERNAL_ID>_PYTHON to an absolute interpreter for staging.
Pass the returned environment to a fresh process inside the context.
"""
import argparse
import hashlib
from contextlib import contextmanager
import os
from pathlib import Path
import subprocess
import sys
import tempfile


PLAN = Path(__file__).resolve().parents[1]
CHILD = 'suite-contracts-v1'
# Step 14 records the squash commits. Tree pins cover code and archived plans.
PUBLISHED = {
    'archive_mcp': ('1d3b7d2e4aae7dc3020be787361209c0c935915b', 'f40d1af6e3d38fbf7407026633887a54e6cb201b'),
    'ffmpeg_mcp': ('a44c334bfb60fd5d821b88ea2d515c4a9741c967', '2506834d4da5126ce03b4c95112b96985dd1e90a'),
    'gpx_mcp': ('cd6f492babe86e2687a6922de483f1adb92cdb2d', '6a63a0f69423c15aaac87b5089a87bd30c98ff38'),
    'mbox_mcp': ('9486eb2b6855cfd983d81b8424b8c31e3d169ab5', '76e765254c6362d30fd3452a236771fe8e6c8aa5'),
    'metadata_mcp': ('92a98ce366ad71f94d5f6cd1f04fbbf1036bb466', '09a401211a88ed2c91ea8b78531ec0797bdd5902'),
    'pandoc_mcp': ('9bf1b7e58a216056fa1c869eb6a0e0dd85bad202', '21e6020cdcc8b4d94448645ef84fd1ed2734581c'),
    'vips_mcp': ('8c7d752a73846ab3da8e7acb8cf70f7ca3805112', 'd054a029fe35b8f550ffea8ee720913b43a5ab71'),
}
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


def published_heads(parent, plan=PLAN):
    """Check independent release copies without needing a runner or wave state."""
    require(parent.is_absolute() and parent.resolve(strict=True) == parent, 'invalid release parent')
    require(PUBLISHED.keys() == SEEDS.keys(), 'wrong release set')
    heads = {}
    for name, (revision, tree) in PUBLISHED.items():
        repo = parent / name
        require(repo.resolve(strict=True) == repo, 'substituted checkout: ' + name)

        def git(*args):
            return subprocess.check_output(['git', '--no-replace-objects', '-C', str(repo), *args],
                                           text=True, timeout=30).strip()

        require(git('rev-parse', '--show-toplevel') == str(repo)
                and git('rev-parse', 'HEAD', 'HEAD^{tree}').splitlines() == [revision, tree],
                'wrong published revision: ' + name)
        require(not git('status', '--porcelain', '--untracked-files=all')
                and (repo / 'server.py').resolve(strict=True) == repo / 'server.py',
                'dirty or substituted checkout: ' + name)
        seed = plan / 'seeds' / name
        require(seed.resolve(strict=True) == seed, 'substituted seed')
        digest = hashlib.sha256()
        for path in sorted(seed.rglob('*'), key=lambda p: p.as_posix()):
            require(not path.is_symlink(), 'substituted seed file')
            if path.is_file():
                rel = path.relative_to(seed)
                key = f'plans/{CHILD}/{rel.as_posix()}'
                digest.update(key.encode() + b'\0' + hashlib.sha256(path.read_bytes()).hexdigest().encode() + b'\n')
                if rel.parts[0] == 'steps':
                    archived = repo / 'plans/archive' / CHILD / rel
                    def gate(step):
                        line, = (s for s in step.read_text(encoding='utf-8').splitlines() if s.startswith('gate: '))
                        return line
                    require(gate(archived) == gate(path), 'changed published gate: ' + name)
        require(digest.hexdigest() == SEEDS[name], 'changed seed: ' + name)
        heads[name] = revision
    return heads


@contextmanager
def candidates(plan=PLAN, *, published=None):
    """Yield (subprocess environment overrides, exact heads) for fresh, detached clones."""
    if published is not None:
        heads = published_heads(published, plan)
        # Never import ignored files or caches from the supplied copies.
        with tempfile.TemporaryDirectory(prefix='suite-release-') as tmp:
            for name, head in heads.items():
                dest = Path(tmp) / name
                for command in (['init', '-q', str(dest)],
                                ['-C', str(dest), 'fetch', '-q', '--no-tags', '--depth=1',
                                 str(published / name), head],
                                ['-C', str(dest), 'checkout', '--quiet', '--detach', head]):
                    subprocess.run(['git', '--no-replace-objects', *command], check=True, timeout=60)
            require(published_heads(Path(tmp), plan) == heads, 'release changed during staging')
            yield dict(interpreters(), ORCHESTRATOR_REPOS=tmp), heads
            require(published_heads(Path(tmp), plan) == heads, 'changed release')
        require(published_heads(published, plan) == heads, 'published checkout changed')
        return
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
            require(verified_heads(fanout, wave) == heads, 'wave changed during replay')
            for name, head in heads.items():
                clean(fanout, parent / name)
                require(fanout.ref(parent / name, 'HEAD') == head, 'changed candidate: ' + name)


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
