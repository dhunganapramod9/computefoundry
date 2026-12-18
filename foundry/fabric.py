"""Physical link counts for the single-link and eight-rail Ethernet topologies."""

from math import ceil


def network(rails: bool, racks: int, servers_per_rack: int) -> dict:
    endpoints = racks * servers_per_rack if rails else racks
    groups = ceil(endpoints / 32)
    lanes = 8 if rails else 1
    leaves = groups * lanes
    spines = 32 if rails else 4
    return dict(
        leaves=leaves,
        spines=spines,
        downlinks=endpoints * lanes,
        uplinks=leaves * spines,
        aggregate_uplink_gbps=leaves * spines * 400,
        oversubscription=min(endpoints, 32) / spines,
        rails=lanes,
        groups=groups,
        spine_ports_used=leaves,
        max_leaf_ports_used=min(endpoints, 32) + spines,
    )


def rack_links(i: int, servers_per_rack: int, rails: bool) -> dict[str, int]:
    if not rails:
        return {f"leaf-{i // 32 + 1:02}": 1}
    links: dict[str, int] = {}
    for server in range(i * servers_per_rack, (i + 1) * servers_per_rack):
        for rail in range(8):
            name = f"leaf-{server // 32 * 8 + rail + 1:02}"
            links[name] = links.get(name, 0) + 1
    return links
