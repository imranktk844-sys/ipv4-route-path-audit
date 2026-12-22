# Project report — IPv4 Route Path Audit

## Objective
Practice CCNA-style path analysis and configuration troubleshooting with a repeatable, offline Python CLI.

## Design
The snapshot parser validates named IPv4 interfaces and routes, rejects duplicates and malformed networks, and generates implicit connected routes. The audit uses longest-prefix selection followed by metric comparison, records routing evidence and resolves only directly connected next hops modeled in the snapshot. Equal-cost alternatives are surfaced instead of inventing a forwarding decision.

## Demonstration
Run the two commands in the README. The synthetic three-router fixture routes a destination in 192.168.20.0/24 via edge, core and branch. The default-route example to 203.0.113.5 fails at core with NO_ROUTE. Both outputs are JSON with an explicit offline model disclaimer.

## Verification
At the initial round on 22 Dec 2026, all 16 standard-library unittest cases passed locally. Cases include longest prefix, metric preference, connected and local routing, missing route, loop, off-link and unknown next-hop, link mask mismatch, equal-cost ambiguity, invalid input, hop limit, invalid broadcast destination, and CLI statuses/exit codes. CI has not yet been verified.

## Limits and remaining work
This is a learning model using synthetic fixtures; no network devices were read or modified, no live connectivity was tested. Before public release, check input edge cases, verify the CI workflow, review public-exposure safety and produce a verified demo. AI assisted the project's implementation and testing.
