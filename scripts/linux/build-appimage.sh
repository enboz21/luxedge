#!/usr/bin/env bash
set -euo pipefail
product=$1
name="LuxEdge-$2-x86_64.AppImage"
appdir="$product/AppDir"
electron="$appdir/usr/lib/luxedge"
mkdir -p "$electron/resources/python"
docker build --target runtime -t luxedge-appimage:runtime - < scripts/linux/AppImage.Dockerfile
docker run --rm -i --network none luxedge-appimage:runtime bash -s < scripts/linux/export-python.sh |
    tar -xf - -C "$electron/resources/python"
zip=$(node -e 'require("@electron/get").downloadArtifact({version:"43.0.0",artifactName:"electron",platform:"linux",arch:"x64"}).then(console.log)')
unzip -q "$zip" -d "$electron"
mv "$electron/electron" "$electron/luxedge"
mv "$electron/resources/default_app.asar" "$product/"
mv "$product/app" "$electron/resources/app"
install -m 644 LICENSE "$electron/resources/LUXEDGE-LICENSE"
install -m 755 scripts/linux/AppRun "$appdir/"
install -m 644 scripts/linux/com.luxedge.app.desktop "$appdir/"
install -m 644 scripts/linux/luxedge.png "$appdir/com.luxedge.app.png"
ln -s com.luxedge.app.png "$appdir/.DirIcon"
ARCH=x86_64 build/appimagetool --appimage-extract-and-run --runtime-file "$PWD/build/runtime-x86_64" \
    -n --mksquashfs-opt -processors --mksquashfs-opt 4 "$appdir" "$product/$name"
install -m 755 "$product/$name" "dist/$name"
sha256sum "dist/$name"
