#!/usr/bin/env bash
# Runs inside the Debian build container. Only the archive goes to stdout.
set -euo pipefail
lib=/tmp/python/lib
arch=/usr/lib/x86_64-linux-gnu
mkdir -p "$lib/python3/dist-packages"
cp -R /usr/lib/python3.11 "$lib/"
cp -R /usr/lib/python3/dist-packages/{numpy,PIL,gi} "$lib/python3/dist-packages/"
cp -L "$arch/libpython3.11.so.1.0" "$lib/"
cp -R "$arch/girepository-1.0" "$lib/"
find "$lib" -type f -name '*.so' -exec ldd {} + | awk '$2=="=>" && $3 ~ /^\// {print $3}' | sort -u |
while read -r file; do
    case "${file##*/}" in
        libblas.*|liblapack.*|libgfortran.*|libquadmath.*|libgirepository-1.0.*|libimagequant.*|libjbig.*|libjpeg.*|libtiff.*|libLerc.*|libdeflate.*|libwebp*|libraqm.*|libopenjp2.*|liblcms2.*|libgomp.*|libcrypt.*)
            cp -L "$file" "$lib/" ;;
    esac
done
cp -L --parents /usr/share/doc/*/copyright /tmp/python/
tar --exclude=__pycache__ --exclude=tests --exclude="config-3.11-*"  --exclude='*.a' --exclude='*.pyc' -C /tmp/python -cf - .
