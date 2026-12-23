import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from route_audit import InputError, MAX_SNAPSHOT_BYTES, audit, load_topology, read_snapshot

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "fixtures" / "branch_network.json"


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.raw = json.loads(FIXTURE.read_text())

    def audit_path(self, destination="192.168.20.42", source="edge", max_hops=16):
        return audit(load_topology(self.raw), source, destination, max_hops)

    def test_longest_prefix_and_three_hops(self):
        r = self.audit_path()
        self.assertEqual(r["status"], "REACHED")
        self.assertEqual([h["router"] for h in r["hops"]], ["edge", "core", "branch"])
        self.assertEqual(r["hops"][0]["prefix"], "192.168.20.0/24")
        self.assertEqual(r["hops"][-1]["decision"], "CONNECTED")

    def test_default_route_and_no_route(self):
        r = self.audit_path("203.0.113.5")
        self.assertEqual(r["status"], "NO_ROUTE")
        self.assertEqual(r["hops"][0]["prefix"], "0.0.0.0/0")

    def test_local_interface(self):
        self.assertEqual(self.audit_path("192.168.10.1")["hops"][0]["decision"], "LOCAL")

    def test_loop(self):
        self.raw["routers"][1]["routes"][-1]["next_hop"] = "10.0.0.1"
        self.assertEqual(self.audit_path()["status"], "LOOP")

    def test_unknown_next_hop(self):
        self.raw["routers"][1]["interfaces"][1]["cidr"] = "10.0.1.1/29"
        self.raw["routers"][1]["routes"][-1]["next_hop"] = "10.0.1.3"
        self.assertEqual(self.audit_path()["status"], "UNKNOWN_NEXT_HOP")

    def test_off_link_next_hop(self):
        self.raw["routers"][1]["routes"][-1]["next_hop"] = "10.0.99.2"
        self.assertEqual(self.audit_path()["status"], "OFF_LINK_NEXT_HOP")

    def test_link_mask_mismatch(self):
        self.raw["routers"][2]["interfaces"][0]["cidr"] = "10.0.1.2/29"
        self.assertEqual(self.audit_path()["status"], "LINK_MISMATCH")

    def test_ambiguous_equal_cost(self):
        route = copy.deepcopy(self.raw["routers"][0]["routes"][-1])
        route["next_hop"] = "192.168.10.5"
        self.raw["routers"][0]["routes"].append(route)
        self.assertEqual(self.audit_path()["status"], "AMBIGUOUS")

    def test_lower_metric_wins_for_same_prefix(self):
        self.raw["routers"][0]["routes"].append(
            {"prefix": "192.168.20.0/24", "next_hop": "192.168.10.5", "metric": 99}
        )
        self.assertEqual(self.audit_path()["status"], "REACHED")

    def test_broadcast_not_valid_destination(self):
        self.assertEqual(self.audit_path("192.168.20.255")["status"], "INVALID_DESTINATION")

    def test_hop_limit(self):
        self.assertEqual(self.audit_path(max_hops=1)["status"], "HOP_LIMIT")

    def test_reject_duplicate_ip(self):
        self.raw["routers"][1]["interfaces"][0]["cidr"] = "10.0.0.1/30"
        with self.assertRaisesRegex(InputError, "Duplicate interface"):
            load_topology(self.raw)

    def test_reject_noncanonical_network(self):
        self.raw["routers"][0]["routes"][0]["prefix"] = "192.168.1.2/24"
        with self.assertRaisesRegex(InputError, "Invalid IPv4 network"):
            load_topology(self.raw)

    def test_invalid_source(self):
        with self.assertRaisesRegex(InputError, "Unknown source"):
            self.audit_path(source="missing")

    def test_reject_missing_prefix(self):
        self.raw["routers"][1]["interfaces"][0]["cidr"] = "10.0.0.2"
        with self.assertRaisesRegex(InputError, "requires IPv4 address/prefix"):
            load_topology(self.raw)

    def test_invalid_network_and_broadcast_next_hop(self):
        for hop in ("10.0.1.0", "10.0.1.3"):
            with self.subTest(hop=hop):
                self.raw["routers"][1]["routes"][-1]["next_hop"] = hop
                self.assertEqual(self.audit_path()["status"], "INVALID_NEXT_HOP")

    def test_point_to_point_31_retains_both_hosts(self):
        self.raw["routers"][1]["interfaces"][1]["cidr"] = "10.0.1.0/31"
        self.raw["routers"][2]["interfaces"][0]["cidr"] = "10.0.1.1/31"
        self.raw["routers"][1]["routes"][-1]["next_hop"] = "10.0.1.1"
        self.assertEqual(self.audit_path()["status"], "REACHED")

    def test_duplicate_json_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.json"
            path.write_text('{"routers": [], "routers": []}')
            with self.assertRaisesRegex(InputError, "Duplicate JSON key"):
                read_snapshot(path)

    def test_oversized_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "oversized.json"
            path.write_bytes(b" " * (MAX_SNAPSHOT_BYTES + 1))
            with self.assertRaisesRegex(InputError, "1 MiB"):
                read_snapshot(path)

    def test_invalid_utf8_returns_cli_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "invalid.json"
            path.write_bytes(b"\xff")
            command = [sys.executable, str(ROOT / "route_audit.py"), str(path),
                       "--source", "edge", "--destination", "192.168.20.42"]
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(json.loads(result.stdout)["status"], "INPUT_ERROR")

    def test_invalid_metric_and_source_type(self):
        self.raw["routers"][0]["routes"][0]["metric"] = True
        with self.assertRaisesRegex(InputError, "positive integer"):
            self.audit_path()
        self.raw["routers"][0]["routes"][0]["metric"] = 1
        with self.assertRaisesRegex(InputError, "Unknown source"):
            self.audit_path(source=[])

    def test_cli_exit_codes(self):
        base = [sys.executable, str(ROOT / "route_audit.py"), str(FIXTURE), "--source", "edge", "--destination"]
        for dest, code, status in [
            ("192.168.20.42", 0, "REACHED"),
            ("203.0.113.5", 1, "NO_ROUTE"),
            ("invalid", 2, "INPUT_ERROR"),
        ]:
            with self.subTest(destination=dest):
                result = subprocess.run(base + [dest], capture_output=True, text=True, check=False)
                self.assertEqual(result.returncode, code)
                self.assertEqual(json.loads(result.stdout)["status"], status)


if __name__ == "__main__":
    unittest.main()
