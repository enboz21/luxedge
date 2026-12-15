// Runs only in an Electron utility process. The Node event loop stays available
// for shutdown while the existing backend runs on a CPython thread.
const fs = require('node:fs');
const path = require('node:path');
const koffi = fs.existsSync(path.join(__dirname, 'koffi.node')) ? require('./koffi.node') : require('koffi');

const root = __dirname;
const windows = process.platform === 'win32';
let library = '/usr/lib/libpython3.so';
if (windows) {
    let home = root;
    const venv = path.join(root, '.venv');
    if (fs.existsSync(path.join(venv, 'pyvenv.cfg'))) {
        const config = fs.readFileSync(path.join(venv, 'pyvenv.cfg'), 'utf8');
        home = config.match(/^home\s*=\s*(.+)$/m)[1].trim();
        process.env.PYTHONHOME = home;
        process.env.PYTHONPATH = path.join(venv, 'Lib', 'site-packages');
    }
    const dll = fs.readdirSync(home).find(name => /^python3\d+\.dll$/i.test(name));
    if (!dll) throw new Error('CPython DLL bulunamadı. Geliştirme sürümünde .venv oluşturun.');
    library = path.join(home, dll);
} else {
    const home = path.resolve(root, '../python');
    const bundled = path.join(home, 'lib/libpython3.11.so.1.0');
    if (fs.existsSync(bundled)) {
        library = bundled;
        process.env.PYTHONHOME = home;
        process.env.PYTHONPATH = path.join(home, 'lib/python3/dist-packages');
        process.env.PYTHONNOUSERSITE = '1';
    } else {
        process.env.PYTHONHOME = '/usr';
    }
}
const python = koffi.load(library, { global: true });
const initialize = python.func('void Py_InitializeEx(int)');
const run = python.func('int PyRun_SimpleString(const char *)');
const release = python.func('void *PyEval_SaveThread(void)');
const acquire = python.func('void PyEval_RestoreThread(void *)');
const finalize = python.func('int Py_FinalizeEx(void)');

process.env.LUXEDGE_BACKEND_DIR = root;
initialize(0);
const result = run(`
import os, sys, threading
sys.path.insert(0, os.environ.pop('LUXEDGE_BACKEND_DIR'))
for stream in (sys.stdout, sys.stderr):
    if stream:
        stream.reconfigure(encoding='utf-8', line_buffering=True)
sys.argv = ['ambilight_pc', '--no-tray']
import ambilight_pc as backend
stop = threading.Event()
def serve():
    try:
        backend.main(stop)
    except BaseException:
        import traceback
        traceback.print_exc()
        os._exit(1)
worker = threading.Thread(target=serve, name='luxedge-backend')
worker.start()
`);
if (result !== 0) {
    finalize();
    process.exit(1);
}
const state = release();
let stopping = false;
function shutdown() {
    if (stopping) return;
    stopping = true;
    acquire(state);
    const failed = run('stop.set(); worker.join()');
    const status = finalize();
    process.exit(failed || status ? 1 : 0);
}
process.parentPort.on('message', ({ data }) => {
    if (data === 'shutdown') shutdown();
});
process.parentPort.on('close', shutdown);
