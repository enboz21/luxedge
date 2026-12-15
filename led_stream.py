"""Lossless, independently decodable LED datagrams for LuxEdge."""
import time
from functools import lru_cache

REFRESH_SECONDS = 0.2
CAPABILITY_SECONDS = 45  # Three normal /status sampling intervals.


@lru_cache(maxsize=16)
def encode_rgb(rgb):
    """LX1: marker, LED count, first RGB, then spatial runs/deltas/literals."""
    size = len(rgb)
    if not 6 <= size <= 510 or size % 3:
        return rgb
    count = size // 3
    first = rgb[:3]
    if first * count == rgb:
        return bytes((0xF0, count)) + first

    packet = bytearray((0xF1, count))
    packet.extend(first)

    previous_r, previous_g, previous_b = first
    literal = 0
    offset = 3
    while offset < size:
        pixel = rgb[offset:offset + 3]
        r, g, b = pixel
        dr, dg, db = r - previous_r, g - previous_g, b - previous_b
        offset += 3
        if dr == dg == db == 0:
            repeats = 1
            while repeats < 64 and offset < size and rgb.startswith(pixel, offset):
                repeats += 1
                offset += 3
            packet.append(0x40 | (repeats - 1))
        elif -2 <= dr <= 1 and -2 <= dg <= 1 and -2 <= db <= 1:
            packet.append(((dr + 2) << 4) | ((dg + 2) << 2) | (db + 2))
        elif -32 <= dg <= 31 and -8 <= dr - dg <= 7 and -8 <= db - dg <= 7:
            packet.append(0x80 | (dg + 32))
            packet.append(((dr - dg + 8) << 4) | (db - dg + 8))
        else:
            if literal and packet[literal] < 0xFF:
                packet[literal] += 1
            else:
                literal = len(packet)
                packet.append(0xC0)
            packet.extend(pixel)
            previous_r, previous_g, previous_b = r, g, b
            continue
        literal = 0
        previous_r, previous_g, previous_b = r, g, b

    # Legacy RGB always has length 3*N. A stale capability must never turn
    # an encoded packet into arbitrary colors on an older receiver.
    if len(packet) % 3 == 0:
        packet.append(0)
    return bytes(packet) if len(packet) < size else rgb


class LedStream:
    def __init__(self):
        self.supported_until = {}
        self.last_sent = {}

    def observe_status(self, ip, status):
        # Called by the existing diagnostics poller, never block the capture loop.
        if status.get('ip') == ip and status.get('stream_codec') == 'lx1':
            self.supported_until[ip] = time.perf_counter() + CAPABILITY_SECONDS
        else:
            self.supported_until.pop(ip, None)

    def configure(self, targets):
        self.last_sent = {t: self.last_sent[t] for t in targets if t in self.last_sent}

    def send(self, timing, sock, rgb, diagnostics):
        now = time.perf_counter()
        target = timing.target
        _, ip, port = target
        compact = port == 7777 and now < self.supported_until.get(ip, 0)
        previous = self.last_sent.get(target)
        if previous:
            color, was_compact, deadline = previous
            if rgb == color and compact == was_compact and now < deadline:
                return False
        packet = encode_rgb(rgb) if compact else rgb
        diagnostics.attempt(target)
        byte_count = timing.send(sock, packet, (ip, port))
        diagnostics.accepted(target, byte_count)
        self.last_sent[target] = (rgb, compact, now + REFRESH_SECONDS)
        return True
