# IPv4 Route Path Audit

> AI-assisted, offline networking lab for practicing static routing and troubleshooting.

IPv4 Route Path Audit models forwarding across a set of routers from a JSON snapshot. It reports the selected route at each hop and identifies common configuration faults without sending packets or logging into real devices.

## Run locally

Requires Python 3.10+; no third-party dependencies.

```sh
python route_audit.py fixtures/branch_network.json --source edge --destination 192.168.20.42
python route_audit.py fixtures/branch_network.json --source edge --destination 203.0.113.5
python -m unittest discover -s tests -v
```

The first example chooses the more-specific /24 over the default route and walks edge → core → branch. It reports the destination subnet as directly connected, not a verified live host. The second stops at core because it has no matching route. CLI exit codes: 0 modeled destination reached; 1 audit failure; 2 invalid input.

## Synthetic topology

```mermaid
flowchart LR
  A["LAN 192.168.10.0/24"] --- E["edge"]
  E ---|"10.0.0.0/30"| C["core"]
  C ---|"10.0.1.0/30"| B["branch"]
  B --- Z["LAN 192.168.20.0/24"]
```

The snapshot uses router names, named IPv4 interfaces, and static routes with a prefix, directly connected next-hop IPv4 address, and an optional positive metric (default 1).

### Decision model

1. Add connected routes to each model router.
2. Select the longest matching network prefix, then the lowest metric for same-length alternatives.
3. Stop on local or directly connected destination; otherwise resolve the configured next hop on a local subnet.
4. Repeat per modeled router, reporting ambiguity, unresolved next-hop, inconsistent link masks, loops or a hop limit.

This lab intentionally does not simulate OSPF, RIP, BGP, routing protocol administrative distance, recursive next-hop resolution, ECMP load balancing, ARP, VLANs, ACLs, forwarding state, packet loss, or physical connectivity. Use only synthetic or sanitized lab snapshots. `REACHED` means a modeled path to the destination network or router interface, not a successful ping.

## Input and fault handling

Snapshots must be UTF-8 JSON, at most 1 MiB; duplicate JSON keys and invalid metrics are rejected. Network/broadcast next-hop addresses on links with prefixes shorter than /31 are reported as `INVALID_NEXT_HOP`. /31 point-to-point links retain both host addresses.

## Verification

The 22-test revision passed locally and in GitHub Actions on Python 3.10 and 3.12 on 23 Dec 2026. Both jobs ran all 22 tests against main commit `2bdd93c` and reported `OK` ([CI run 51268595044](https://github.com/imranktk844-sys/ipv4-route-path-audit/actions/runs/51268595044)). See the [captured demo](docs/DEMO.md) and [project report](PROJECT_REPORT.md).
