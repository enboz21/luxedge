"""Read packaged Python bytecode; never execute the backend or installer."""
import hashlib
import marshal
import types
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]


def same_code(a, b):
    if isinstance(a, types.CodeType) and isinstance(b, types.CodeType):
        return (a.co_code == b.co_code and a.co_names == b.co_names
                and a.co_varnames == b.co_varnames
                and len(a.co_consts) == len(b.co_consts)
                and all(same_code(x, y) for x, y in zip(a.co_consts, b.co_consts)))
    return a == b


def verify():
    built = ROOT / 'dist/embedded-backend'
    resources = ROOT / 'dist/win-unpacked/resources'
    packaged = resources / 'backend'
    assert not (resources / 'lush_backend.exe').exists()
    assert not list(packaged.rglob('*.exe')), 'Unexpected standalone executable'
    assert (packaged / f'python{sys.version_info.major}{sys.version_info.minor}.dll').is_file()
    assert (packaged / 'koffi.node').is_file()
    assert (packaged / 'backend_host.js').read_bytes() == (ROOT / 'backend_host.js').read_bytes()
    for file in built.rglob('*'):
        if file.is_file():
            target = packaged / file.relative_to(built)
            assert hashlib.sha256(file.read_bytes()).digest() == hashlib.sha256(target.read_bytes()).digest(), target
    for file in packaged.glob('*.pyc'):
        name = file.stem
        code = marshal.loads(file.read_bytes()[16:])
        source = (ROOT / f'{name}.py').read_text(encoding='utf-8')
        assert same_code(code, compile(source, f'{name}.py', 'exec')), f'Stale code: {name}'
    print('Embedded Python runtime and backend match current build.')


if __name__ == '__main__':
    verify()
