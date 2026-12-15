"""Stage CPython and LuxEdge modules for the Windows Electron utility process."""
import importlib.metadata
import py_compile
import shutil
import sys
import tempfile
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parents[1]
BASE = Path(sys.base_prefix)
PYTHON = f'python{sys.version_info.major}{sys.version_info.minor}'
MODULES = (
    'ambilight_pc', 'frame_processing', 'led_stream', 'monitor_catalog',
    'connectivity', 'device_overview', 'diagnostic_logs', 'stream_diagnostics',
    'wemos_diagnostics', 'windows_wfp', 'windows_audit_session', 'windows_audit_helper',
)


def copy_runtime(dest):
    # CPython's embeddable distribution already contains a standard library zip.
    archive = BASE / f'{PYTHON}.zip'
    if archive.exists():
        shutil.copy2(archive, dest)
    else:
        lib = BASE / 'Lib'
        with ZipFile(dest / archive.name, 'w', ZIP_DEFLATED) as bundle:
            for source in lib.rglob('*.py'):
                rel = source.relative_to(lib)
                if rel.parts[0] not in {'site-packages', 'test', 'idlelib', 'tkinter', 'ensurepip', 'venv'}:
                    bundle.write(source, rel.as_posix())
    for folder in (BASE, BASE / 'DLLs'):
        for source in folder.glob('*'):
            if source.suffix.lower() in {'.dll', '.pyd'} and not source.name.startswith(('tk', 'tcl', '_tkinter')):
                shutil.copy2(source, dest)
    shutil.copy2(BASE / 'LICENSE.txt', dest / 'PYTHON-LICENSE.txt')
    # Isolate imports from the machine's Python installation and user site.
    (dest / f'{PYTHON}._pth').write_text(f'{PYTHON}.zip\n.\npackages\n', encoding='ascii')
    for package in ('numpy', 'pillow', 'mss'):
        dist = importlib.metadata.distribution(package)
        for rel in dist.files:
            if '..' in rel.parts or rel.is_absolute() or '__pycache__' in rel.parts or 'tests' in rel.parts:
                continue
            target = dest / 'packages' / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(dist.locate_file(rel), target)


def main():
    if sys.platform != 'win32' or sys.maxsize <= 2**32 or not (BASE / f'{PYTHON}.dll').is_file():
        raise SystemExit('Windows x64 CPython gerekli.')
    output = ROOT / 'dist' / 'embedded-backend'
    output.parent.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=output.parent) as staging:
        dest = Path(staging) / 'backend'
        dest.mkdir()
        copy_runtime(dest)
        for name in MODULES:
            py_compile.compile(str(ROOT / f'{name}.py'), str(dest / f'{name}.pyc'),
                               dfile=f'{name}.py', doraise=True)
        shutil.copy2(ROOT / 'backend_host.js', dest)
        koffi = ROOT / 'node_modules' / 'koffi'
        shutil.copy2(koffi / 'build/koffi/win32_x64/koffi.node', dest)
        shutil.copy2(koffi / 'LICENSE.txt', dest / 'KOFFI-LICENSE.txt')
        previous = Path(staging) / 'previous'
        if output.exists():
            output.rename(previous)
        try:
            dest.rename(output)
        except OSError:
            if previous.exists():
                previous.rename(output)
            raise


if __name__ == '__main__':
    main()
