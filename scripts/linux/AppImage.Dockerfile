FROM debian:bookworm-slim AS desktop
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgtk-3-0 libnss3 libasound2 libgbm1 libxss1 libdrm2 libxkbcommon0 \
    gstreamer1.0-plugins-base gstreamer1.0-pipewire iproute2 dbus-x11 fonts-dejavu-core

FROM desktop AS runtime
RUN apt-get install -y --no-install-recommends libpython3.11 python3-numpy python3-pil python3-gi \
    gir1.2-gst-plugins-base-1.0 gir1.2-gstreamer-1.0
