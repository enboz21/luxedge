"""Discover the Wemos firmware on directly connected Linux IPv4 networks."""
import ipaddress
import json
import selectors
import socket
import subprocess
import time
from contextlib import ExitStack

DISCOVERY_PORT = 7777
DISCOVERY_QUERY = b'AMBLIGHT_DISCOVERY'
DISCOVERY_REPLY = b'AMBLIGHT_RESPONSE'


def ip_rows(*args):
    try:
        output = subprocess.check_output(['ip', '-j', '-4', *args], timeout=0.6,
                                         stderr=subprocess.DEVNULL)
        return json.loads(output)
    except (OSError, subprocess.SubprocessError, ValueError):
        return []


def discover(timeout=3.0, preferred_ip=None):
    neighbors = {}
    for entry in ip_rows('neigh', 'show'):
        if entry.get('lladdr'):
            neighbors.setdefault(entry['dev'], []).append(entry['dst'])

    discovered = set()
    with ExitStack() as resources:
        selector = resources.enter_context(selectors.DefaultSelector())
        for link in ip_rows('addr', 'show', 'up', 'scope', 'global'):
            if 'BROADCAST' not in link['flags']:
                continue
            for entry in link['addr_info']:
                interface = ipaddress.IPv4Interface(f"{entry['local']}/{entry['prefixlen']}")
                try:
                    sock = resources.enter_context(socket.socket(socket.AF_INET, socket.SOCK_DGRAM))
                    sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
                    sock.bind((str(interface.ip), 0))
                    sock.setblocking(False)
                    selector.register(sock, selectors.EVENT_READ, (interface, link['ifname']))
                except OSError:
                    continue

        if not selector.get_map():
            return []
        started = time.monotonic()
        broadcast_deadline = started + min(0.8, timeout / 2)
        deadline = started + timeout
        for key in selector.get_map().values():
            interface, name = key.data
            destinations = {interface.network.broadcast_address}
            for candidate in [*neighbors.get(name, []), preferred_ip]:
                try:
                    peer = ipaddress.IPv4Address(candidate)
                except ValueError:
                    continue
                if peer in interface.network and peer != interface.ip:
                    destinations.add(peer)
            send_discovery(key.fileobj, destinations)

        collect_replies(selector, broadcast_deadline, discovered)

        for key in selector.get_map().values():
            interface, _ = key.data
            network = interface.network
            if network.num_addresses <= 256:
                # Bound the unicast fallback to a small, directly connected subnet.
                send_discovery(key.fileobj, (peer for peer in network.hosts() if peer != interface.ip))
            elif not any(peer in network for peer in discovered):
                send_discovery(key.fileobj, [network.broadcast_address])

        collect_replies(selector, deadline, discovered)

    return [str(peer) for peer in sorted(discovered)]


def send_discovery(sock, destinations):
    for destination in destinations:
        try:
            sock.sendto(DISCOVERY_QUERY, (str(destination), DISCOVERY_PORT))
        except OSError:
            continue


def collect_replies(selector, deadline, discovered):
    while (remaining := deadline - time.monotonic()) > 0:
        for key, _ in selector.select(remaining):
            interface, _ = key.data
            try:
                packet, (source, port) = key.fileobj.recvfrom(256)
            except OSError:
                continue
            peer = ipaddress.IPv4Address(source)
            expected_reply = DISCOVERY_REPLY + b':' + source.encode('ascii')
            if (port == DISCOVERY_PORT and peer in interface.network and peer != interface.ip
                    and packet in (DISCOVERY_REPLY, expected_reply)):
                discovered.add(peer)
