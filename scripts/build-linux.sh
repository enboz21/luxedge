#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.."
if [[ "$(uname -s)" != Linux || "$(uname -m)" != x86_64 ]]; then
    echo 'Bu betik Linux x86_64 üzerinde çalışır.' >&2
    exit 1
fi

version="$(/usr/bin/python3 -c 'import json; print(json.load(open("package.json"))["luxedgeVersion"])')"
name="LuxEdge-$version-linux-x86_64"
mkdir -p build dist
staging="$(mktemp -d build/linux-package.XXXXXXXX)"
trap 'rm -rf -- "$staging"' EXIT

product="$staging/$name"
mkdir -p "$product/app"
install -m 644 main.js backend_host.js preload.js log_archive.js live_log.js package.json "$product/app"
cp -R web_ui "$product/app"
if [[ ! -f node_modules/koffi/build/koffi/linux_x64/koffi.node ]]; then
    echo 'Koffi eksik. Önce npm ci --ignore-scripts çalıştırın.' >&2
    exit 1
fi
install -m 644 node_modules/koffi/build/koffi/linux_x64/koffi.node "$product/app"
install -m 644 node_modules/koffi/LICENSE.txt "$product/app/KOFFI-LICENSE.txt"
install -m 644 ambilight_pc.py connectivity.py device_overview.py diagnostic_logs.py \
    frame_processing.py led_stream.py linux_wemos_discovery.py monitor_catalog.py stream_diagnostics.py wayland_capture.py \
    wemos_diagnostics.py windows_audit_helper.py windows_audit_session.py windows_wfp.py "$product/app"
install -m 644 LICENSE "$product"

if [[ "${1:-}" == --appimage ]]; then
    bash scripts/linux/build-appimage.sh "$product" "$version"
    exit 0
fi

cat > "$product/luxedge" <<'LAUNCHER'
#!/usr/bin/env bash
set -euo pipefail
root="$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"
if [[ -z "${WAYLAND_DISPLAY:-}" ]]; then
    echo 'LuxEdge bu Linux paketinde GNOME Wayland oturumu gerektiriyor.' >&2
    exit 1
fi
if ! command -v electron43 >/dev/null; then
    echo 'Electron 43 bulunamadı. CachyOS üzerinde electron43 paketini kurun.' >&2
    exit 1
fi
if ! /usr/bin/python3 - <<'PY'
import sys
import numpy
from PIL import Image
import gi

gi.require_version('Gst', '1.0')
gi.require_version('GstVideo', '1.0')
from gi.repository import Gst

Gst.init(None)
for element in ('pipewiresrc', 'videoconvert', 'appsink'):
    if not Gst.ElementFactory.find(element):
        sys.exit(f'GStreamer eklentisi eksik: {element}')
PY
then
    echo 'Python veya GStreamer bağımlılıklarını README’deki CachyOS bölümünden kontrol edin.' >&2
    exit 1
fi
unset ELECTRON_RUN_AS_NODE
exec electron43 --ozone-platform=wayland --class=com.luxedge.app "$root/app" "$@"
LAUNCHER
chmod 755 "$product/luxedge"

install -m 644 scripts/linux/{com.luxedge.app.desktop,luxedge.png} "$product"
cp -R scripts/linux/gnome-extension "$product/"
install -m 644 scripts/linux/PKGBUILD "$staging"
export LUXEDGE_PACKAGE_ROOT="$PWD/$product"
export LUXEDGE_PACKAGE_VERSION="$version"
export PKGDEST="$PWD/dist"
(cd "$staging" && makepkg --force --nodeps)
archive="$(cd "$staging" && makepkg --packagelist)"
sha256sum "$archive"
