import importlib.util
import logging
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from backend_fixture import backend
from frame_processing import CaptureUnavailable, FrameCapture
from monitor_catalog import MonitorCatalog


@unittest.skipUnless(sys.platform == 'linux' and importlib.util.find_spec('gi'), 'GNOME Wayland runtime required')
class WaylandTests(unittest.TestCase):
    def setUp(self):
        from wayland_capture import Gst, WaylandCapture
        self.Gst = Gst
        Gst.init(None)
        if Gst.ElementFactory.find('appsink') is None:
            self.skipTest('GStreamer appsink required')
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.catalog = MonitorCatalog()
        self.capture = WaylandCapture(Path(folder.name) / 'wayland-monitors.json', self.catalog.replace,
                                      logging.getLogger(__name__))

    def test_non_primary_only_does_not_fall_back_to_a_shared_monitor(self):
        from wayland_capture import Screenshot
        monitor = {'index': 2, 'left': -2, 'top': 0, 'width': 2, 'height': 2}
        screenshot = Screenshot(2, 2, bytes((20, 40, 180, 255)) * 4)
        self.capture.descriptors = {2: monitor}
        self.capture.sources = {2: mock.Mock(grab=mock.Mock(return_value=screenshot))}
        capture = FrameCapture(self.capture)
        with self.assertRaises(CaptureUnavailable):
            backend.grab_edge_frame(1, 0, 0, 0, 1, 0, capture, 1)
        self.assertEqual(backend.grab_edge_frame(1, 0, 0, 0, 1, 0, capture, 2), bytes((180, 40, 20)))
        self.capture.descriptors = {}
        capture.begin_frame()
        with self.assertRaises(CaptureUnavailable):
            backend.grab_edge_frame(1, 0, 0, 0, 1, 0, capture, 2)

    def test_repeated_sample_reuses_colors_until_brightness_or_frame_changes(self):
        from wayland_capture import Screenshot
        self.capture.descriptors = {1: {'index': 1, 'width': 2, 'height': 2}}
        source = mock.Mock()
        self.capture.sources = {1: source}
        source.grab.return_value = Screenshot(2, 2, bytes((0, 0, 255, 255)) * 4)
        capture = FrameCapture(self.capture)

        def render(brightness):
            capture.begin_frame()
            return backend.grab_edge_frame(1, 0, 0, 0, 1, 0, capture, 1, brightness)

        with mock.patch.object(backend, 'edge_rgb', wraps=backend.edge_rgb) as compute:
            self.assertEqual(render(255), bytes((255, 0, 0)))
            self.assertEqual(render(255), bytes((255, 0, 0)))
            self.assertEqual(render(80), bytes((80, 0, 0)))
            source.grab.return_value = Screenshot(2, 2, bytes((255, 0, 0, 255)) * 4)
            self.assertEqual(render(80), bytes((0, 0, 80)))
            self.assertEqual(compute.call_count, 3)

    def test_standby_defers_the_initial_capture_and_releases_an_active_session(self):
        self.capture.fullscreen = set()
        with mock.patch.object(self.capture, '_start_locked') as launch:
            self.capture.set_standby(True)
            self.assertTrue(self.capture.start())
            launch.assert_not_called()
            self.capture.set_standby(False)
            launch.assert_called_once_with()

        self.capture.thread = mock.Mock()
        self.capture.cancel = mock.Mock()
        self.capture.state = 'requesting'
        self.capture.set_standby(True)
        self.capture.cancel.cancel.assert_not_called()
        self.capture.state = 'active'
        self.capture.set_standby(True)
        self.capture.cancel.cancel.assert_called_once_with()
        self.assertEqual(self.capture.snapshot()['state'], 'standby')

    def test_gstreamer_bgra_sample_produces_expected_rgb_payload(self):
        from wayland_capture import screenshot_from_sample
        Gst = self.Gst
        pipeline = Gst.parse_launch(
            'videotestsrc pattern=red num-buffers=1 ! video/x-raw,format=BGRA,width=8,height=4 ! '
            'appsink name=frames sync=false'
        )
        self.addCleanup(pipeline.set_state, Gst.State.NULL)
        pipeline.set_state(Gst.State.PLAYING)
        sample = pipeline.get_by_name('frames').emit('try-pull-sample', Gst.SECOND)
        self.assertIsNotNone(sample)
        screenshot = screenshot_from_sample(sample)
        self.capture.descriptors = {1: {'index': 1, 'left': 0, 'top': 0, 'width': 8, 'height': 4}}
        self.capture.sources = {1: mock.Mock(grab=mock.Mock(return_value=screenshot))}
        payload = backend.grab_edge_frame(2, 2, 2, 2, 1, 0, FrameCapture(self.capture), 1)
        self.assertEqual(payload, bytes((255, 0, 0)) * 8)

    def test_reads_gnome_accent_without_changing_theme_settings(self):
        import gi
        try:
            gi.require_version('Adw', '1')
        except ValueError:
            self.skipTest('libadwaita required')
        from gi.repository import Adw
        self.capture.appearance = mock.Mock()
        self.capture.appearance.get_string.return_value = 'teal'
        rgba = Adw.AccentColor.TEAL.to_rgba()
        expected = '#{:02x}{:02x}{:02x}'.format(
            round(rgba.red * 255), round(rgba.green * 255), round(rgba.blue * 255))
        self.assertEqual(self.capture.system_accent_color(), expected)
        self.assertEqual(self.capture.system_accent_color(), expected)
        self.capture.appearance.get_string.assert_called_once_with('accent-color')
