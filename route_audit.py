"""Offline IPv4 routing-table path audit for synthetic or sanitized lab snapshots."""
from __future__ import annotations

import argparse
import ipaddress
import json
from dataclasses import dataclass
from pathlib import Path


MAX_SNAPSHOT_BYTES = 1024 * 1024


class InputError(ValueError):
    """The snapshot or requested destination is not valid."""


def unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise InputError(f"Duplicate JSON key: {key!r}")
        result[key] = value
    return result


def read_snapshot(path: Path) -> object:
    """Bound input size and reject malformed UTF-8 or duplicate keys."""
    with path.open("rb") as handle:
        data = handle.read(MAX_SNAPSHOT_BYTES + 1)
    if len(data) > MAX_SNAPSHOT_BYTES:
        raise InputError("Snapshot exceeds 1 MiB limit")
    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=unique_object)
    except UnicodeDecodeError as exc:
        raise InputError("Snapshot must be UTF-8 JSON") from exc
    except RecursionError as exc:
        raise InputError("Snapshot nesting depth is excessive") from exc


def address(value: object) -> ipaddress.IPv4Address:
    if not isinstance(value, str):
        raise InputError("IPv4 address must be a string")
    try:
        return ipaddress.IPv4Address(value)
    except (ValueError, TypeError) as exc:
        raise InputError(f"Invalid IPv4 address: {value!r}") from exc


def network(value: object) -> ipaddress.IPv4Network:
    if not isinstance(value, str):
        raise InputError("IPv4 network must be a string")
    try:
        return ipaddress.IPv4Network(value, strict=True)
    except (ValueError, TypeError) as exc:
        raise InputError(f"Invalid IPv4 network: {value!r}") from exc


@dataclass(frozen=True)
class Interface:
    name: str
    cidr: ipaddress.IPv4Interface


@dataclass(frozen=True)
class Route:
    prefix: ipaddress.IPv4Network
    next_hop: ipaddress.IPv4Address | None
    interface: str | None
    metric: int


@dataclass(frozen=True)
class Router:
    name: str
    interfaces: tuple[Interface, ...]
    routes: tuple[Route, ...]


def records(value: object, label: str) -> list:
    if not isinstance(value, list):
        raise InputError(f"{label} must be an array")
    return value


def field(record: object, name: str, label: str) -> object:
    if not isinstance(record, dict) or name not in record:
        raise InputError(f"{label}: missing {name}")
    return record[name]


def load_topology(raw: object) -> dict[str, Router]:
    routers: dict[str, Router] = {}
    owned: set[ipaddress.IPv4Address] = set()
    for item in records(field(raw, "routers", "topology"), "routers"):
        name = field(item, "name", "router")
        if not isinstance(name, str) or not name.strip() or name in routers:
            raise InputError(f"Invalid or duplicate router name: {name!r}")
        interfaces: list[Interface] = []
        names: set[str] = set()
        for iface in records(field(item, "interfaces", name), f"{name}.interfaces"):
            label = field(iface, "name", name)
            if not isinstance(label, str) or not label.strip() or label in names:
                raise InputError(f"{name}: invalid or duplicate interface name")
            value = field(iface, "cidr", name)
            if not isinstance(value, str) or "/" not in value:
                raise InputError(f"{name}/{label}: interface requires IPv4 address/prefix")
            try:
                cidr = ipaddress.IPv4Interface(value)
            except (ValueError, TypeError) as exc:
                raise InputError(f"{name}/{label}: invalid IPv4 interface {value!r}") from exc
            if cidr.ip in owned:
                raise InputError(f"Duplicate interface address: {cidr.ip}")
            if cidr.network.prefixlen < 31 and cidr.ip in (
                cidr.network.network_address, cidr.network.broadcast_address
            ):
                raise InputError(f"{name}/{label}: network/broadcast address is not a host")
            owned.add(cidr.ip)
            names.add(label)
            interfaces.append(Interface(label, cidr))
        if not interfaces:
            raise InputError(f"{name}: at least one interface required")

        routes = [Route(i.cidr.network, None, i.name, 0) for i in interfaces]
        for entry in records(field(item, "routes", name), f"{name}.routes"):
            prefix = network(field(entry, "prefix", name))
            hop = address(field(entry, "next_hop", name))
            metric = entry.get("metric", 1)
            if type(metric) is not int or metric < 1:
                raise InputError(f"{name}: static metric must be a positive integer")
            routes.append(Route(prefix, hop, None, metric))
        routers[name] = Router(name, tuple(interfaces), tuple(routes))
    if not routers:
        raise InputError("Topology requires at least one router")
    return routers


def select_route(router: Router, dest: ipaddress.IPv4Address) -> tuple[Route, ...]:
    """Return all equally preferred distinct routes; no implicit tie-breaking."""
    candidates = [r for r in router.routes if dest in r.prefix]
    if not candidates:
        return ()
    best = min((-r.prefix.prefixlen, r.metric) for r in candidates)
    unique = {r for r in candidates if (-r.prefix.prefixlen, r.metric) == best}
    return tuple(sorted(unique, key=lambda r: (str(r.next_hop), r.interface or "")))


def audit(routers: dict[str, Router], source: str, destination: str, max_hops: int = 16) -> dict:
    dest = address(destination)
    if not isinstance(source, str) or source not in routers:
        raise InputError(f"Unknown source router: {source!r}")
    if type(max_hops) is not int or not 1 <= max_hops <= 128:
        raise InputError("max_hops must be between 1 and 128")

    owner = {i.cidr.ip: (r, i) for r in routers.values() for i in r.interfaces}
    path: list[dict] = []
    seen: set[str] = set()
    current = routers[source]

    def result(status: str, reason: str) -> dict:
        return {
            "source": source, "destination": str(dest), "status": status,
            "reason": reason, "hops": path,
            "model": "offline snapshot; no host connectivity probe",
        }

    for _ in range(max_hops):
        if current.name in seen:
            return result("LOOP", f"Routing loop revisits {current.name}")
        seen.add(current.name)

        if dest in {i.cidr.ip for i in current.interfaces}:
            path.append({"router": current.name, "decision": "LOCAL", "destination": str(dest)})
            return result("REACHED", "Destination is a modeled router interface")

        matches = select_route(current, dest)
        if not matches:
            path.append({"router": current.name, "decision": "NO_ROUTE"})
            return result("NO_ROUTE", f"No matching route on {current.name}")
        if len(matches) > 1:
            path.append({"router": current.name, "decision": "AMBIGUOUS",
                         "prefix": str(matches[0].prefix), "metric": matches[0].metric,
                         "alternatives": [str(r.next_hop or r.interface) for r in matches]})
            return result("AMBIGUOUS", "Equal-cost paths are not modeled; review alternatives")

        route = matches[0]
        step = {"router": current.name, "prefix": str(route.prefix), "metric": route.metric}
        path.append(step)
        if route.next_hop is None:
            step.update(decision="CONNECTED", interface=route.interface)
            if route.prefix.prefixlen < 31 and dest in (
                route.prefix.network_address, route.prefix.broadcast_address
            ):
                return result("INVALID_DESTINATION", "Destination is network/broadcast address")
            return result("REACHED", "Destination network is directly connected; host reachability untested")

        hop = route.next_hop
        step.update(decision="STATIC", next_hop=str(hop))
        outgoing = [i for i in current.interfaces if hop in i.cidr.network and hop != i.cidr.ip]
        if not outgoing:
            return result("OFF_LINK_NEXT_HOP", f"{hop} is not on a local subnet of {current.name}")
        if len(outgoing) > 1:
            return result("AMBIGUOUS", "Next hop matches multiple interfaces")
        link = outgoing[0]
        step["interface"] = link.name
        if link.cidr.network.prefixlen < 31 and hop in (
            link.cidr.network.network_address, link.cidr.network.broadcast_address
        ):
            return result("INVALID_NEXT_HOP", f"{hop} is a link network/broadcast address")
        if hop not in owner:
            return result("UNKNOWN_NEXT_HOP", f"No modeled router owns {hop}")
        neighbor, incoming = owner[hop]
        if neighbor.name == current.name:
            return result("LOOP", "Static next hop points to the same router")
        if incoming.cidr.network != link.cidr.network:
            return result("LINK_MISMATCH", f"Inconsistent masks on link to {neighbor.name}")
        current = neighbor
        if current.name in seen:
            return result("LOOP", f"Routing loop revisits {current.name}")
    return result("HOP_LIMIT", "Audit stopped at configured hop limit")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("topology", type=Path)
    parser.add_argument("--source", required=True)
    parser.add_argument("--destination", required=True)
    parser.add_argument("--max-hops", type=int, default=16)
    args = parser.parse_args(argv)
    try:
        raw = read_snapshot(args.topology)
        report = audit(load_topology(raw), args.source, args.destination, args.max_hops)
    except (OSError, json.JSONDecodeError, InputError) as exc:
        print(json.dumps({"status": "INPUT_ERROR", "reason": str(exc)}, indent=2))
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "REACHED" else 1


if __name__ == "__main__":
    raise SystemExit(main())
