# Reproducible local demo

Captured from the offline synthetic fixture using Python, 23 Dec 2026.
No live network traffic or host reachability was tested.

### Destination: 192.168.20.42

```text
$ python route_audit.py fixtures/branch_network.json --source edge --destination 192.168.20.42
{
  "source": "edge",
  "destination": "192.168.20.42",
  "status": "REACHED",
  "reason": "Destination network is directly connected; host reachability untested",
  "hops": [
    {
      "router": "edge",
      "prefix": "192.168.20.0/24",
      "metric": 10,
      "decision": "STATIC",
      "next_hop": "10.0.0.2",
      "interface": "uplink"
    },
    {
      "router": "core",
      "prefix": "192.168.20.0/24",
      "metric": 1,
      "decision": "STATIC",
      "next_hop": "10.0.1.2",
      "interface": "branch-link"
    },
    {
      "router": "branch",
      "prefix": "192.168.20.0/24",
      "metric": 0,
      "decision": "CONNECTED",
      "interface": "lan"
    }
  ],
  "model": "offline snapshot; no host connectivity probe"
}
Exit code: 0
```

### Destination: 203.0.113.5

```text
$ python route_audit.py fixtures/branch_network.json --source edge --destination 203.0.113.5
{
  "source": "edge",
  "destination": "203.0.113.5",
  "status": "NO_ROUTE",
  "reason": "No matching route on core",
  "hops": [
    {
      "router": "edge",
      "prefix": "0.0.0.0/0",
      "metric": 20,
      "decision": "STATIC",
      "next_hop": "10.0.0.2",
      "interface": "uplink"
    },
    {
      "router": "core",
      "decision": "NO_ROUTE"
    }
  ],
  "model": "offline snapshot; no host connectivity probe"
}
Exit code: 1
```

### Destination: 192.168.20.255

```text
$ python route_audit.py fixtures/branch_network.json --source edge --destination 192.168.20.255
{
  "source": "edge",
  "destination": "192.168.20.255",
  "status": "INVALID_DESTINATION",
  "reason": "Destination is network/broadcast address",
  "hops": [
    {
      "router": "edge",
      "prefix": "192.168.20.0/24",
      "metric": 10,
      "decision": "STATIC",
      "next_hop": "10.0.0.2",
      "interface": "uplink"
    },
    {
      "router": "core",
      "prefix": "192.168.20.0/24",
      "metric": 1,
      "decision": "STATIC",
      "next_hop": "10.0.1.2",
      "interface": "branch-link"
    },
    {
      "router": "branch",
      "prefix": "192.168.20.0/24",
      "metric": 0,
      "decision": "CONNECTED",
      "interface": "lan"
    }
  ],
  "model": "offline snapshot; no host connectivity probe"
}
Exit code: 1
```

