"""Trusted startup settings, shared Archive client and a private local store."""
import json
import os
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_serializer, model_validator
from typing import Annotated, Any

REPOS = Path(os.environ.get('ORCHESTRATOR_REPOS', Path(__file__).resolve().parent.parent))
if not REPOS.is_absolute() or not (REPOS / 'archive_mcp' / 'tool_policy.py').is_file():
    raise RuntimeError('Install archive_mcp beside orchestrator_mcp or set ORCHESTRATOR_REPOS.')
# Resolve the shared host modules here. Both projects also have a server.py.
sys.path.insert(0, str(REPOS / 'archive_mcp'))
try:
    import mcp_fs_policy as fs
    from host import Host, Manifest, Step, artifact, contract, fleet
    from intake import Rejected, component, digest, identity, plain, require
    from tool_policy import ALLOWED, REGISTRY
    from verify_registry import commands
finally:
    sys.path.remove(str(REPOS / 'archive_mcp'))


def internal(name):
    return 'metadata' if name == 'file_metadata' else name


def public(name):
    return 'file_metadata' if name == 'metadata' else name


def fleet_summary(peers):
    """Compare qualified names. Equal totals can hide a missing tool and an extra one."""
    available = {(internal(name), tool) for name, info in peers.items()
                 for tool in info.get('available', ())}
    enabled = {(internal(name), tool) for name, info in peers.items() for tool in info['host_enabled']}
    current = (available == enabled == REGISTRY.keys()
               and all('error' not in info for info in peers.values()))
    return dict(servers=peers, registered=len(REGISTRY), available=len(available),
                enabled=len(enabled), in_sync=current)


Name = Annotated[str, Field(pattern=r'^[a-z][a-z0-9_-]{0,63}$')]
Key = Annotated[str, Field(pattern=r'^[a-f0-9]{64}$')]


class Task(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, json_schema_extra={
        'not': {'required': ['request', 'arguments']},
        'if': {'required': ['request']}, 'then': {'properties': {'request': {'type': 'object'}}},
    })
    id: Name
    server: Name
    tool: Name
    arguments: dict[str, Any] = Field(default_factory=dict)
    request: dict[str, Any] | None = None
    depends: list[Name] = Field(default_factory=list, max_length=500)
    retries: int = Field(default=0, ge=0, le=2)

    @model_validator(mode='after')
    def one_syntax(self):
        # Older no-argument steps omit both fields.
        if 'request' in self.model_fields_set and (self.request is None or 'arguments' in self.model_fields_set):
            raise ValueError('choose_one_syntax')
        return self

    @model_serializer(mode='wrap')
    def serialize(self, handler):
        # Preserve the exact legacy template, approval and receipt identities.
        data = handler(self)
        data.pop('request' if self.request is None else 'arguments', None)
        return data


class Workflow(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    steps: list[Task] = Field(min_length=1, max_length=500)


def folder(path, *, output=False):
    path = Path(path)
    require(path.is_absolute() and '..' not in path.parts, 'absolute_root_required')
    fs.locate(path, output=output, discover=True)
    require(path.is_dir() and path.resolve(strict=True) == path, 'invalid_root')
    return path


def separate(*paths):
    for i, path in enumerate(paths):
        for other in paths[:i]:
            require(not path.is_relative_to(other) and not other.is_relative_to(path), 'overlap')


def read(path):
    plain(path)
    require(path.is_file() and path.stat().st_size <= 16 * 1024**2, 'state_limit')
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, obj):
    data = json.dumps(obj, allow_nan=False, sort_keys=True).encode()
    require(len(data) <= 16 * 1024**2, 'state_limit')
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    # Use the same bounded rename as the receipt writer. Historical
    # release checkouts predate the helper and retain their original rename.
    replace = getattr(Host, 'replace_state', os.replace)
    replace(stream.name, path)


@contextmanager
def exclusive(job):
    """A kernel lock survives competing clients and releases on process exit."""
    path = job / 'lock'
    if path.exists():
        plain(path)
    with path.open('a+b') as lock:
        lock.seek(0)
        try:
            if os.name == 'nt':
                import msvcrt
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise Rejected('job_busy') from exc
        yield


def state_root():
    root = Path(os.environ.get('ORCHESTRATOR_STATE', Path.home() / 'MCP-Workflows'))
    require(root.is_absolute() and '..' not in root.parts, 'invalid_root')
    separate(root, REPOS)
    fs.locate(root, output=True)
    root.mkdir(mode=0o700, exist_ok=True)
    return folder(root, output=True)


def connect(names, cwd):
    return fleet(commands(REPOS, names), {}, cwd, timeout=120)


def safe_error(exc):
    # Each nested SDK session wraps failures in a task group on shutdown.
    while isinstance(exc, BaseExceptionGroup) and len(exc.exceptions) == 1:
        exc = exc.exceptions[0]
    if isinstance(exc, Rejected):
        return str(exc)
    if isinstance(exc, TimeoutError):
        return 'timeout'
    if isinstance(exc, fs.Denied):
        return exc.code
    if isinstance(exc, FileNotFoundError):
        return 'missing_file'
    return type(exc).__name__
