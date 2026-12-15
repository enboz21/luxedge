"""Regression checks for the pre-multi-device single-Wemos behavior.

These tests deliberately exercise a temporary config location.  They must never
read or overwrite the user's active LuxEdge config while the multi-device work
is being introduced in later steps.
"""

import inspect
import json
import io
from backend_fixture import backend, TEST_ROOT
import tempfile
import unittest
from pathlib import Path
from unittest import mock


class SingleWemosRegressionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory(dir=TEST_ROOT)
        self.config_path = Path(self.temp_dir.name) / "ambilight_config.json"
        self.backend = backend
        self.config_path_patch = mock.patch.object(
            self.backend, "get_config_path", return_value=str(self.config_path)
        )
        self.config_path_patch.start()
        for target in ('socket.socket', 'urllib.request.urlopen', 'subprocess.run', 'mss'):
            patcher = mock.patch('ambilight_pc.' + target, side_effect=AssertionError('External access forbidden: ' + target))
            patcher.start()
            self.addCleanup(patcher.stop)

    def tearDown(self):
        self.config_path_patch.stop()
        self.temp_dir.cleanup()

    def test_current_single_wemos_config_round_trips_unchanged(self):
        source_config = {
            "wemos_ip": "192.0.2.10", "wemos_port": 7777, "led_monitor_index": 1,
            "top_leds": 34, "bottom_leds": 0, "left_leds": 20, "right_leds": 20,
            "idle_brightness": 15, "fps": 60,
        }

        self.assertIn("wemos_ip", source_config)
        self.assertNotIn("wemos_devices", source_config)
        self.assertTrue(self.backend.save_config(source_config))
        self.assertEqual(self.backend.load_config(), source_config)

    def test_primary_selection_keeps_the_chosen_devices_monitor_and_edges(self):
        first = {"id": "first", "ip": "192.0.2.10", "port": 7778, "role": "ambilight",
                 "enabled": True, "monitor_index": 2, "leds": {"top": 30, "bottom": 20, "left": 24}}
        other = {**first, "id": "other", "ip": "192.0.2.11"}
        config = {"wemos_devices": [first]}
        self.assertTrue(backend.select_primary_wemos(config))
        self.assertEqual([config[key] for key in ("wemos_ip", "wemos_port", "led_monitor_index")],
                         ["192.0.2.10", 7778, 2])
        self.assertEqual([config[f"{edge}_leds"] for edge in backend.EDGES], [30, 20, 24, 0])
        config = {"wemos_devices": [first, other]}
        self.assertFalse(backend.select_primary_wemos(config))
        self.assertTrue(backend.select_primary_wemos(config, "other"))
        self.assertEqual(config["wemos_ip"], "192.0.2.11")
        self.assertFalse(config["multi_device_enabled"])

    def test_save_config_keeps_a_backup_of_the_previous_single_device_config(self):
        previous = {"wemos_ip": "192.168.1.50", "wemos_port": 7777}
        replacement = {"wemos_ip": "192.168.1.51", "wemos_port": 7777}
        self.config_path.write_text(json.dumps(previous), encoding="utf-8")

        self.assertTrue(self.backend.save_config(replacement))

        backup_path = Path(f"{self.config_path}.bak")
        self.assertEqual(json.loads(backup_path.read_text(encoding="utf-8")), previous)
        self.assertEqual(self.backend.load_config(), replacement)

    def test_legacy_config_has_a_non_persistent_primary_device_view(self):
        legacy_config = {
            "wemos_ip": "192.168.1.50",
            "wemos_port": 7778,
            "led_monitor_index": 2,
            "top_leds": 12,
            "bottom_leds": 11,
            "left_leds": 7,
            "right_leds": 8,
        }

        normalized = self.backend.normalize_config_for_multi_device(legacy_config)

        self.assertNotIn("wemos_devices", legacy_config)
        self.assertEqual(normalized["schema_version"], 2)
        self.assertFalse(normalized["multi_device_enabled"])
        self.assertEqual(normalized["wemos_devices"], [{
            "id": "legacy-primary",
            "name": "Ana Wemos",
            "ip": "192.168.1.50",
            "port": 7778,
            "role": "ambilight",
            "monitor_index": 2,
            "leds": {"top": 12, "bottom": 11, "left": 7, "right": 8},
            "enabled": True,
        }])

    def test_existing_device_list_is_preserved(self):
        configured_device = {"id": "screen-two", "ip": "192.168.1.60"}
        config = {"schema_version": 3, "wemos_devices": [configured_device]}

        normalized = self.backend.normalize_config_for_multi_device(config)

        self.assertEqual(normalized["schema_version"], 3)
        self.assertEqual(normalized["wemos_devices"], [configured_device])
        self.assertFalse(normalized["multi_device_enabled"])

    def test_blank_legacy_ip_does_not_create_a_device(self):
        normalized = self.backend.normalize_config_for_multi_device({"wemos_ip": "  "})

        self.assertEqual(normalized["wemos_devices"], [])

    def test_device_crud_api_stays_passive_while_multi_mode_is_disabled(self):
        legacy_config = {"wemos_ip": "192.168.1.50", "wemos_port": 7777}
        self.config_path.write_text(json.dumps(legacy_config), encoding="utf-8")
        def request(path, method="GET", body=None):
            handler = object.__new__(self.backend.WebUIHandler)
            data = json.dumps(body).encode('utf-8') if body is not None else b''
            handler.path = path
            handler.headers = {'Content-Length': str(len(data))}
            handler.rfile = io.BytesIO(data)
            handler._safe_send_json = mock.Mock()
            handler.send_error = mock.Mock(side_effect=AssertionError('Unexpected HTTP error'))
            getattr(handler, 'do_' + method)()
            return handler._safe_send_json.call_args.args[0]

        listed = request("/api/devices")
        self.assertFalse(listed["multi_device_enabled"])
        self.assertEqual(listed["devices"][0]["id"], "legacy-primary")

        created = request("/api/devices", "POST", {
            "name": "İkinci Ekran",
            "ip": "192.168.1.60",
            "port": 7777,
            "monitor_index": 2,
            "leds": {"top": 10, "bottom": 10, "left": 5, "right": 5},
        })["device"]
        self.assertFalse(created["enabled"])

        updated = request(f"/api/devices/{created['id']}", "PUT", {
            "name": "İkinci Ekran Güncel",
            "leds": {"top": 12, "bottom": 10, "left": 5, "right": 5},
        })
        self.assertTrue(updated["success"])
        self.assertEqual(updated["device"]["name"], "İkinci Ekran Güncel")

        deleted = request(f"/api/devices/{created['id']}", "DELETE")
        self.assertTrue(deleted["success"])
        saved_config = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.assertFalse(saved_config["multi_device_enabled"])
        self.assertEqual(saved_config["wemos_ip"], "192.168.1.50")

    def test_renderer_uses_backend_device_api_without_local_storage(self):
        renderer_source = Path("web_ui/app.js").read_text(encoding="utf-8")

        self.assertIn("api.getDevices()", renderer_source)
        self.assertIn("api.createDevice(getDevicePayload())", renderer_source)
        self.assertIn("api.updateDevice(id, getDevicePayload())", renderer_source)
        self.assertIn("api.deleteDevice(id)", renderer_source)
        self.assertNotIn("localStorage", renderer_source)

    def test_device_validation_compares_firmware_total_without_sending_udp(self):
        device = {
            "id": "screen-two",
            "ip": "192.168.1.60",
            "leds": {"top": 12, "bottom": 10, "left": 5, "right": 5},
        }
        with mock.patch.object(self.backend, "get_wemos_status", return_value={"ip": device["ip"], "led_count": 32}):
            matching = self.backend.get_device_validation(device)
        with mock.patch.object(self.backend, "get_wemos_status", return_value={"ip": device["ip"], "led_count": 31}):
            mismatching = self.backend.get_device_validation(device)

        self.assertTrue(matching["reachable"])
        self.assertTrue(matching["compatible"])
        self.assertFalse(mismatching["compatible"])
        self.assertEqual(mismatching["expected_led_count"], 32)
        self.assertEqual(mismatching["firmware_led_count"], 31)

    def test_shadow_device_frame_is_built_without_a_udp_send(self):
        device = {
            "id": "screen-two",
            "monitor_index": 2,
            "leds": {"top": 1, "bottom": 0, "left": 1, "right": 0},
        }
        with mock.patch.object(self.backend, "grab_edge_frame", return_value=bytes([1, 2, 3, 4, 5, 6])) as grab:
            frame = self.backend.build_device_frame(device, 20, 0, capture=object())

        self.assertEqual(frame, bytes([1, 2, 3, 4, 5, 6]))
        self.assertEqual(grab.call_args.kwargs["monitor_index"], 2)
        worker_source = inspect.getsource(self.backend.ambilight_worker)
        self.assertNotIn("sendto(shadow_frame", worker_source)

    def test_multi_mode_requires_compatible_active_devices(self):
        config = {
            "wemos_devices": [{
                "id": "screen-two", "name": "Ekran 2", "ip": "192.168.1.60", "port": 7777,
                "role": "ambilight", "monitor_index": 2,
                "leds": {"top": 12, "bottom": 10, "left": 5, "right": 5}, "enabled": True,
            }],
        }
        with mock.patch.object(self.backend, "get_device_validation", return_value={"compatible": True}):
            enabled = self.backend.set_multi_device_mode(config, True)
        with mock.patch.object(self.backend, "get_device_validation", return_value={"compatible": False}):
            with self.assertRaises(ValueError):
                self.backend.set_multi_device_mode(config, True)

        self.assertTrue(enabled["multi_device_enabled"])
        self.assertFalse(self.backend.set_multi_device_mode(enabled, False)["multi_device_enabled"])


class DeviceListMigrationTests(unittest.TestCase):
    def test_legacy_device_can_be_deleted_without_reappearing(self):
        config = backend.migrate_devices({"wemos_ip": "192.0.2.3", "top_leds": 74,
                                          "idle_brightness": 0, "edge_width": 15})
        device, = config["wemos_devices"]
        self.assertNotEqual(device["id"], "legacy-primary")
        self.assertEqual(device["ambilight"]["idle_brightness"], 0)
        self.assertEqual(device["ambilight"]["edge_width"], 15)
        self.assertEqual(backend.migrate_devices(config), config)
        remaining = backend.delete_wemos_device(config, device["id"])
        self.assertEqual(backend.migrate_devices(remaining)["wemos_devices"], [])

    def test_empty_start_and_independent_brightness(self):
        config = backend.migrate_devices(None)
        self.assertEqual(config["wemos_devices"], [])
        for i, count in enumerate([50, 170], 1):
            config, device = backend.create_wemos_device(config, {
                "name": str(i), "ip": f"192.0.2.{i}", "leds": {"top": count}, "enabled": True,
            })
            defaults = backend.ambilight_settings(device)
            self.assertEqual(defaults["idle_brightness"], 5)
            self.assertAlmostEqual(defaults["brightness"] * count * .06 / 255, 1)
        config, _ = backend.update_wemos_device(config, device["id"], {"ambilight": {"brightness": 165}})
        self.assertEqual([backend.ambilight_settings(d)["brightness"] for d in config["wemos_devices"]], [85, 165])


if __name__ == "__main__":
    unittest.main()
