import socket
import sys
import threading
import unittest
from unittest import mock

import linux_wemos_discovery as discovery


@unittest.skipUnless(sys.platform == 'linux', 'Linux discovery')
class DiscoveryTests(unittest.TestCase):
    def test_finds_uncached_wemos_that_only_answers_unicast(self):
        interfaces = [{
            'ifname': 'test-lan', 'flags': ['BROADCAST'],
            'addr_info': [{'local': '127.0.0.1', 'prefixlen': 29}],
        }]

        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as wemos:
            wemos.bind(('127.0.0.3', 0))
            wemos.settimeout(1)
            port = wemos.getsockname()[1]
            queries = []

            def reply():
                try:
                    packet, sender = wemos.recvfrom(256)
                except TimeoutError:
                    return
                queries.append(packet)
                wemos.sendto(b'AMBLIGHT_RESPONSE:127.0.0.3', sender)

            firmware = threading.Thread(target=reply)
            firmware.start()
            try:
                with mock.patch.object(discovery, 'ip_rows', side_effect=[[], interfaces]), \
                        mock.patch.object(discovery, 'DISCOVERY_PORT', port):
                    self.assertEqual(discovery.discover(timeout=0.6), ['127.0.0.3'])
                self.assertEqual(queries, [b'AMBLIGHT_DISCOVERY'])
            finally:
                firmware.join()
