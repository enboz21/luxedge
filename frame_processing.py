"""Pure frame processing helpers; no desktop, network or config access."""
from contextlib import contextmanager
from functools import lru_cache
from time import perf_counter_ns

import numpy as np


class CaptureUnavailable(Exception):
    """The requested monitor currently has no authorized frame."""


class FrameCapture:
    """Reuse a monitor capture within one frame, never across frames."""
    def __init__(self, capture):
        self.capture = capture
        self.monitors = capture.monitors
        self.frames = {}
        self.edge_packets = {}
        self.capture_ns = 0
        self.failed_grab = None

    def begin_frame(self):
        self.frames.clear()
        self.edge_packets.clear()
        self.capture_ns = 0
        self.failed_grab = None

    def grab(self, monitor):
        key = tuple(monitor.get(k) for k in ('index', 'left', 'top', 'width', 'height'))
        if key not in self.frames:
            started = perf_counter_ns()
            try:
                self.frames[key] = self.capture.grab(monitor)
            except Exception:
                self.failed_grab = monitor, perf_counter_ns() - started
                raise
            finally:
                self.capture_ns += perf_counter_ns() - started
        return self.frames[key]


class FrameTimings:
    """Measure non-overlapping stage durations and retain the failing operation."""
    def __init__(self, capture):
        self.capture = capture
        self.color_ns = 0
        self.udp_send_ns = 0
        self.failed_stage = 'frame'
        self.failed_stage_ns = None
        self.failed_monitor = None
        self.target = None

    @contextmanager
    def color(self):
        capture_before = self.capture.capture_ns
        started = perf_counter_ns()
        try:
            yield
        except Exception:
            if self.capture.failed_grab is not None:
                self.failed_stage = 'capture'
                self.failed_monitor, self.failed_stage_ns = self.capture.failed_grab
            else:
                self.failed_stage = 'color'
                self.failed_stage_ns = perf_counter_ns() - started - (self.capture.capture_ns - capture_before)
            raise
        finally:
            self.color_ns += perf_counter_ns() - started - (self.capture.capture_ns - capture_before)

    def send(self, udp_socket, payload, address):
        started = perf_counter_ns()
        try:
            return udp_socket.sendto(payload, address)
        except Exception:
            self.failed_stage = 'udp_send'
            self.failed_stage_ns = perf_counter_ns() - started
            raise
        finally:
            self.udp_send_ns += perf_counter_ns() - started

    def durations_ns(self):
        return {'capture': self.capture.capture_ns, 'color': self.color_ns, 'udp_send': self.udp_send_ns}


@lru_cache(maxsize=64)
def edge_plan(h, w, top, bottom, left, right, width, offset):
    plans = []
    # Preserve RIGHT bottom-to-top, TOP right-to-left, LEFT, BOTTOM order.
    for count, axis, start, stop, reverse in (
        (right, 1, max(0, w-width-offset), max(0, w-offset) or w, True),
        (top, 0, offset, width+offset, True),
        (left, 1, offset, width+offset, False),
        (bottom, 0, max(0, h-width-offset), max(0, h-offset) or h, False),
    ):
        if count <= 0:
            continue
        length = h if axis == 1 else w
        boundaries = np.arange(count + 1, dtype=np.int64) * length // count
        thickness = len(range(*slice(start, stop).indices(w if axis == 1 else h)))
        # Empty regions sum to zero (more LEDs than pixels, or outside the screen).
        sizes = np.maximum(1, np.diff(boundaries) * thickness).astype(np.uint64)
        plans.append((axis, start, stop, boundaries, reverse, sizes))
    return plans


def edge_rgb(screenshot, top, bottom, left, right, width, offset):
    h, w = screenshot.height, screenshot.width
    bgra = np.frombuffer(screenshot.raw, dtype=np.uint8).reshape(h, w, 4)
    result = []
    for axis, start, stop, bounds, reverse, sizes in edge_plan(h, w, top, bottom, left, right, width, offset):
        # Sum contiguous BGRA rows before reversing channels. For narrow
        # vertical strips, reducing each channel separately avoids strided RGB sums.
        if axis == 0:
            sums = bgra[start:stop].sum(axis=0, dtype=np.uint32)[:, 2::-1]
        else:
            strip = bgra[:, start:stop]
            sums = np.stack([strip[:, :, i].sum(axis=1, dtype=np.uint32) for i in (2, 1, 0)], axis=1)
        prefix = np.empty((len(sums) + 1, 3), dtype=np.uint64)
        prefix[0] = 0
        np.cumsum(sums, axis=0, dtype=np.uint64, out=prefix[1:])
        totals = prefix[bounds[1:]] - prefix[bounds[:-1]]
        colors = (totals // sizes[:, None]).astype(np.uint8)
        if reverse:
            colors = colors[::-1]
        result.append(colors)
    return np.concatenate(result) if result else np.empty((0, 3), dtype=np.uint8)


def edge_colors(screenshot, top, bottom, left, right, width, offset):
    """Compatibility view for callers that require RGB tuples."""
    return list(map(tuple, edge_rgb(screenshot, top, bottom, left, right, width, offset).tolist()))


def pack_rgb(colors, brightness=255):
    """Preserve legacy int(channel * (brightness / 255.0)) truncation."""
    if brightness < 255:
        colors = (colors * (brightness / 255.0)).astype(np.uint8)
    return colors.tobytes(order='C')


@lru_cache(maxsize=64)
def solid_frame(r, g, b, count):
    return bytes((r, g, b)) * count


def frame_delay(start, now, interval):
    """Do not accumulate debt or spin when a frame overruns its budget."""
    return max(0.001, interval - (now - start))
