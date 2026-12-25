# Project report — IPv4 Route Path Audit

## Objective
Practice CCNA-style path analysis and configuration troubleshooting with a repeatable, offline Python CLI.

## Design
The snapshot parser validates named IPv4 interfaces and routes, rejects duplicates and malformed networks, and generates implicit connected routes. The audit uses longest-prefix selection followed by metric comparison, records routing evidence and resolves only directly connected next hops modeled in the snapshot. Equal-cost alternatives are surfaced instead of inventing a forwarding decision.

## Demonstration
Run the two commands in the README. The synthetic three-router fixture routes a destination in 192.168.20.0/24 via edge, core and branch. The default-route example to 203.0.113.5 fails at core with NO_ROUTE. Both outputs are JSON with an explicit offline model disclaimer.

## Verification
At the initial round on 22 Dec 2026, all 16 standard-library unittest cases passed locally. Cases include longest prefix, metric preference, connected and local routing, missing route, loop, off-link and unknown next-hop, link mask mismatch, equal-cost ambiguity, invalid input, hop limit, invalid broadcast destination, and CLI statuses/exit codes. Both Python 3.10 and 3.12 GitHub Actions jobs passed for that initial commit (run 51060907832).

## Limits and remaining work
This is a learning model using synthetic fixtures; no network devices were read or modified, no live connectivity was tested. The second round added six tests, enforcing bounded UTF-8 JSON, duplicate-key rejection, network/broadcast next-hop detection and /31 handling. All 22 local tests passed. On 23 Dec 2026, both Python 3.10 and 3.12 jobs in [CI run 51268595044](https://github.com/imranktk844-sys/ipv4-route-path-audit/actions/runs/51268595044) checked out main commit `2bdd93c51f4454d465a4ce319e6d52e7a99b00de`, ran 22 tests and reported `OK`. The [captured local demo](docs/DEMO.md) records successful and failed routes with exit codes. The standalone lab repository is public as of 25 Dec 2026; the documented tests use synthetic snapshots only. AI assisted the project's implementation and testing.
