"""Exercise the real Python sender and the portable ESP8266 decoder without hardware."""
import random
import shutil
import subprocess
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

from frame_processing import FrameTimings
from led_stream import LedStream, encode_rgb
from wemos_diagnostics import DevicePoll, WemosDiagnostics


class SenderTests(unittest.TestCase):
    def setUp(self):
        self.stream = LedStream()
        self.timing = FrameTimings(None)
        self.timing.target = ('primary', '192.0.2.1', 7777)
        self.sock = mock.Mock()
        self.sock.sendto.side_effect = lambda packet, address: len(packet)
        self.stats = mock.Mock()
        self.rgb = b'\x11\x22\x33' * 170

    def send(self, rgb):
        return self.stream.send(self.timing, self.sock, rgb, self.stats)

    def test_negotiation_expiry_per_target_and_legacy_fallback(self):
        ip = self.timing.target[1]
        collector = WemosDiagnostics(mock.Mock(), [], lambda: [], on_status=self.stream.observe_status)
        with mock.patch.object(time, 'perf_counter', return_value=100) as clock:
            self.send(self.rgb)
            self.sock.sendto.assert_called_with(self.rgb, (ip, 7777))
            with mock.patch('wemos_diagnostics.read_json', return_value={'ip': ip, 'stream_codec': 'lx1'}):
                collector._poll({'ip': ip, 'id': 'primary', 'name': 'test'}, DevicePoll())
            self.send(self.rgb)
            self.sock.sendto.assert_called_with(b'\xf0\xaa\x11\x22\x33', (ip, 7777))
            self.stats.accepted.assert_called_with(self.timing.target, 5)
            primary = self.timing.target
            for address in [(ip, 7778), ('192.0.2.2', 7777)]:
                self.timing.target = ('other', *address)
                self.send(self.rgb)
                self.sock.sendto.assert_called_with(self.rgb, address)
            self.timing.target = primary
            clock.return_value = 146
            self.send(self.rgb)
            self.sock.sendto.assert_called_with(self.rgb, (ip, 7777))

    def test_refresh_change_and_retry_after_failure(self):
        with mock.patch.object(time, 'perf_counter', return_value=50) as clock:
            self.assertTrue(self.send(self.rgb))
            clock.return_value = 50.01
            self.assertFalse(self.send(self.rgb))
            self.stats.attempt.assert_called_once()
            clock.return_value = 50.21
            self.assertTrue(self.send(self.rgb))
            changed = self.rgb[:-1] + b'\x01'
            self.sock.sendto.side_effect = OSError('full')
            with self.assertRaises(OSError):
                self.send(changed)
            self.sock.sendto.side_effect = None
            self.sock.sendto.return_value = len(changed)
            self.assertTrue(self.send(changed))
            self.stream.configure([])
            self.assertTrue(self.send(changed))


@unittest.skipUnless(shutil.which('g++'), 'C++ compiler required for firmware round trip')
class FirmwareTests(unittest.TestCase):
    def test_all_lengths_lossless_and_malformed_packets(self):
        rng = random.Random(789)
        packets = []
        expected = []
        for count in range(1, 171):
            frames = [
                rng.randbytes(3) * count,
                bytes(range(count)) * 3,
                rng.randbytes(count * 3),
                bytes(v for i in range(count) for v in (i, i, i)),
                b''.join(bytes([i % 8 * 25] * 3) for i in range(count)),
                b''.join(rng.randbytes(3) if i % 11 < 3 else b'RGB' for i in range(count)),
                rng.randbytes(count // 2 * 3) + b'ABC' * (count - count // 2),
            ]
            for frame in frames:
                packet = encode_rgb(frame)
                self.assertLessEqual(len(packet), len(frame))
                if len(packet) % 3 == 0:
                    self.assertEqual(packet, frame)
                else:
                    packets.append(packet.hex())
                    expected.append(frame.hex())
        self.assertGreater(len(packets), 750)
        for invalid in ('f000112233', 'f0ab112233', 'f102112233', 'f10a112233ff00',
                        'f10a1122337f00', 'f10a1122334080', 'f1031122334101'):
            packets.append(invalid)
            expected.append('')
        source = r"""
#include "led_stream.h"
#include <cstdio>
#include <iostream>
#include <string>
int main() {
    std::string line;
    uint8_t packet[510], rgb[510];
    while (std::cin >> line) {
        for (size_t i = 0; i < line.size(); i += 2)
            packet[i/2] = std::stoi(line.substr(i, 2), nullptr, 16);
        const int n = decodeLX1(packet, line.size()/2, rgb, 170);
        for (int i = 0; i < 3*n; ++i) std::printf("%02x", rgb[i]);
        std::puts("");
    }
}
"""
        with tempfile.TemporaryDirectory() as folder:
            decoder = Path(folder) / 'decode.exe'
            include = Path(__file__).resolve().parents[1] / 'wemos_code'
            subprocess.run(['g++', '-std=c++11', '-I', include, '-x', 'c++', '-', '-o', decoder],
                           text=True, input=source, check=True)
            result = subprocess.run([decoder], text=True, input='\n'.join(packets),
                                    capture_output=True, check=True)
            self.assertEqual(result.stdout.splitlines(), expected)
