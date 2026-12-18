import argparse
import unittest
from types import SimpleNamespace
from server.dashboard import LanServer, lan_interface


class LanTests(unittest.TestCase):
    def test_subnet(self):
        server = SimpleNamespace(subnet=lan_interface("172.20.10.2/28").network)
        for ip, allowed in [("172.20.10.1", True), ("172.20.10.14", True),
                            ("172.20.10.17", False), ("192.168.1.1", False)]:
            self.assertEqual(LanServer.verify_request(server, None, (ip, 1234)), allowed)

    def test_reject_unsafe_bind(self):
        for value in ("0.0.0.0/0", "127.0.0.1/8", "8.8.8.8/24", "192.168.1.1",
                      "192.168.1.0/24", "192.168.1.255/24", "10.1.2.3/7"):
            with self.assertRaises(argparse.ArgumentTypeError):
                lan_interface(value)
