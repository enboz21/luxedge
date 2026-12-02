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
install -m 644 main.js preload.js log_archive.js live_log.js package.json "$product/app"
cp -R web_ui "$product/app"
install -m 644 ambilight_pc.py connectivity.py device_overview.py diagnostic_logs.py \
    frame_processing.py linux_wemos_discovery.py monitor_catalog.py stream_diagnostics.py wayland_capture.py \
    wemos_diagnostics.py windows_audit_helper.py windows_audit_session.py windows_wfp.py "$product/app"
install -m 644 LICENSE "$product"

cat > "$product/luxedge" <<'LAUNCHER'
#!/usr/bin/env bash
set -euo pipefail
root="$(dirname -- "$(readlink -f -- "${BASH_SOURCE[0]}")")"
if [[ -z "${WAYLAND_DISPLAY:-}" ]]; then
    echo 'LuxEdge bu Linux paketinde GNOME Wayland oturumu gerektiriyor.' >&2
    exit 1
fi
if [[ "${1:-}" == '--install-fullscreen-extension' ]]; then
    extension='luxedge-fullscreen@enboz21.github.com'
    bundle="$root/$extension.shell-extension.zip"
    user_extension="${XDG_DATA_HOME:-$HOME/.local/share}/gnome-shell/extensions/$extension"
    if [[ ! -f "$bundle" ]]; then
        echo 'CachyOS kurulum paketi uzantıyı içerir. LuxEdge içinden tam ekran algılamasını etkinleştirin.'
        exit 0
    fi
    if ! gnome-extensions info "$extension" >/dev/null 2>&1; then
        if [[ ! -f "$user_extension/metadata.json" ]]; then
            gnome-extensions install "$bundle"
        fi
        echo 'Uzantı kuruldu. GNOME oturumunu kapatıp yeniden açın.'
    fi
    echo 'LuxEdge içinde Ambilight → Bekleme modu → Tam ekran algılamasını etkinleştir düğmesini kullanın.'
    exit 0
fi
if ! command -v electron43 >/dev/null; then
    echo 'Electron 43 bulunamadı. CachyOS üzerinde electron43 paketini kurun.' >&2
    exit 1
fi
if ! /usr/bin/python3 - "$root/app/ambilight_pc.pyc" <<'PY'
import importlib.util
import sys

from pathlib import Path

compiled = Path(sys.argv[1])
if compiled.exists() and compiled.read_bytes()[:4] != importlib.util.MAGIC_NUMBER:
    sys.exit('Python sürümü paketle uyuşmuyor. scripts/build-linux.sh ile yeniden derleyin.')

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

if [[ "${1:-}" == '--package' ]]; then
    install -m 644 scripts/linux/{com.luxedge.app.desktop,luxedge.png} "$product"
    cp -R scripts/linux/gnome-extension "$product/"
    install -m 644 scripts/linux/PKGBUILD "$staging"
    export LUXEDGE_PACKAGE_ROOT="$PWD/$product"
    export LUXEDGE_PACKAGE_VERSION="$version"
    export PKGDEST="$PWD/dist"
    (cd "$staging" && makepkg --force --nodeps)
    archive="$(cd "$staging" && makepkg --packagelist)"
    sha256sum "$archive"
    exit
fi

# The portable archive includes bytecode compiled for the current Python.
/usr/bin/python3 -m compileall -q -b -s "$staging" --invalidation-mode unchecked-hash "$product/app"
find "$product/app" -maxdepth 1 -name '*.py' -delete
/usr/bin/python3 -m zipfile -c "$product/luxedge-fullscreen@enboz21.github.com.shell-extension.zip" \
    scripts/linux/gnome-extension/{metadata.json,extension.js}

test -s "$product/app/ambilight_pc.pyc"
test -s "$product/app/wayland_capture.pyc"
if [[ -n "$(find "$product" -iname '*.exe' -print -quit)" ]]; then
    echo 'Linux paketinde beklenmedik Windows çalıştırılabilir dosyası var.' >&2
    exit 1
fi
tar -C "$staging" -czf "$staging/$name.tar.gz" "$name"
mv -- "$staging/$name.tar.gz" "dist/$name.tar.gz"
sha256sum "dist/$name.tar.gz"
