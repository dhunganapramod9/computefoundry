import networkx as nx

from .catalog import UNITS, rack_for
from .config import Config
from .fabric import rack_links
from .support import EVIDENCE


def validate(boxes: list[dict], width: float, depth: float) -> None:
    ordered = sorted(boxes, key=lambda b: b["x"])
    if len({b["id"] for b in boxes}) != len(boxes):
        raise ValueError("Duplicate object")
    for i, a in enumerate(ordered):
        if (
            min(a["x"], a["z"]) < 0
            or a["x"] + a["w"] > width
            or a["z"] + a["d"] > depth
        ):
            raise ValueError(f"Outside site: {a['id']}")
        for j in range(i + 1, len(ordered)):
            b = ordered[j]
            if b["x"] >= a["x"] + a["w"]:
                break
            if b["z"] < a["z"] + a["d"] and a["z"] < b["z"] + b["d"]:
                raise ValueError(f"Collision: {a['id']}, {b['id']}")


def layout(c: Config, d: dict) -> dict:
    s = d["space"]
    r = rack_for(c, d["profile"])
    boxes: list[dict] = []
    floors = []
    graph: nx.DiGraph[str] = nx.DiGraph()

    def add(
        kind: str,
        i: int,
        x: float,
        z: float,
        w: float,
        h: float,
        depth: float,
        kw: float,
        usd: float | None,
        rotation: int = 0,
    ) -> str:
        name = f"{kind}-{i + 1:02}"
        boxes.append(
            dict(
                id=name,
                kind=kind,
                x=x,
                z=z,
                w=w,
                h=h,
                d=depth,
                kw=kw,
                usd=usd,
                rotation=rotation,
            )
        )
        graph.add_node(name)
        return name

    rails = c.fabric == "eight_rail"
    for h in range(d["halls"]):
        x, z = h % s["columns"] * 14, h // s["columns"] * 28
        floors.append(
            dict(id=f"hall-{h + 1:02}", x=x, z=z, w=14, d=28, h=0.1, rotation=0)
        )
        for j in range(64):
            i = h * 64 + j
            if i >= d["racks"]:
                break
            name = add(
                "rack",
                i,
                x + 1.25 + j % 8 * 1.5,
                z + 3 + (j // 8) * 3,
                0.8,
                2.2,
                1.2,
                r.kw,
                r.usd,
                180 * ((j // 8) % 2),
            )
            boxes[-1].update(
                profile=d["profile"],
                gpus=r.gpus,
                servers=r.servers,
                heat_kw=r.kw,
                utilization=c.utilization,
            )
            for leaf, links in rack_links(i, r.servers, rails).items():
                graph.add_edge(leaf, name, links=links)
            graph.add_edge("pdu", name)
            graph.add_edge("cooler-bank", name)
    for k, count in [
        ("leaf", d["network"]["leaves"]),
        ("spine", d["network"]["spines"]),
    ]:
        for i in range(count):
            h = i // 2 if k == "leaf" else 0
            slot = i % 2 if k == "leaf" else 2 + i
            if rails:
                h = d["halls"] - 1
                slot = i if k == "leaf" else d["network"]["leaves"] + i
            name = add(
                k,
                i,
                h % s["columns"] * 14 + 1 + (slot % 8 * 1.5 if rails else slot * 2),
                h // s["columns"] * 28 + 1 + (slot // 8 * 2.2 if rails else 0),
                0.8,
                2,
                1,
                d["network"]["switch_kw"],
                d["network"]["switch_usd"],
            )
            boxes[-1]["heat_kw"] = d["network"]["switch_kw"]
            if c.support:
                boxes[-1]["model"] = EVIDENCE["switch"]["name"]
            graph.add_edge("pdu", name)
            if k == "leaf":
                for j in range(d["network"]["spines"]):
                    graph.add_edge(f"spine-{j + 1:02}", name)
    graph.add_edges_from(
        [
            ("transformer-bank", "ups-bank"),
            ("generator-bank", "ups-bank"),
            ("ups-bank", "pdu"),
        ]
    )
    index = 0
    for k, b in d["plant"].items():
        for i in range(b["count"]):
            if rails:
                h = d["halls"] - 1
                slot = i if k == "leaf" else d["network"]["leaves"] + i
            name = add(
                k,
                i,
                index % s["yard_columns"] * 6 + 1,
                s["rows"] * 28 + index // s["yard_columns"] * 12 + 1,
                4,
                3,
                10,
                b["unit_kw"],
                None if c.support else UNITS[k].usd,
            )
            if c.support:
                boxes[-1].update(
                    model=EVIDENCE[k]["name"],
                    pricing="included in construction benchmark",
                )
            graph.add_edge(name, k + "-bank")
            if k == "transformer":
                graph.add_edge("grid", name)
            index += 1
    validate(boxes, c.width_m, c.depth_m * (1 - c.reserve))
    lookup = {a["id"]: a for a in boxes}
    cables = []
    cable = 0.0
    for a in boxes:
        name = a["id"]
        a.update(
            upstream=list(graph.predecessors(name)),
            downstream=list(graph.successors(name)),
        )
        for node in a["upstream"]:
            if node in lookup:
                other = lookup[node]
                length = abs(a["x"] - other["x"]) + abs(
                    a["z"] + a["d"] / 2 - other["z"] - other["d"] / 2
                )
                links = graph[node][name].get("links", 1)
                cables.append(
                    dict(
                        source=node,
                        target=name,
                        links=links,
                        length_m=round(length, 3),
                        gbps_per_link=400,
                    )
                )
                cable += length * links
    if not nx.is_directed_acyclic_graph(graph):
        raise ValueError("Cycle")
    return dict(
        boxes=boxes,
        floors=floors,
        edges=list(graph.edges),
        cables=cables,
        cable_m=round(cable, 2),
        reserve_start=c.depth_m * (1 - c.reserve),
    )


def simulate(c: Config, d: dict, scene: dict, failure: str) -> dict:
    graph: nx.DiGraph[str] = nx.DiGraph()
    graph.add_edges_from(scene["edges"])
    r = rack_for(c, d["profile"])
    ids = [b["id"] for b in scene["boxes"] if b["kind"] == "rack"]
    allowed = len(ids)
    degraded: set[str] = set()
    lost: set[str] = set()
    warning = ""
    if failure == "grid-half":
        available = c.grid_kw * 0.5 / c.pue
        allowed = max(0, int((available - d["network"]["support_kw"] + 1e-8) // r.kw))
        warning = "Grid derated 50%; no generator dispatch"
    elif failure in graph and "-" in failure and failure[-1].isdigit():
        kind = failure.split("-")[0]
        descendants = nx.descendants(graph, failure)
        if kind in d["plant"]:
            b = d["plant"][kind]
            available = (b["count"] - 1) * b["unit_kw"]
            if kind in ("generator", "transformer"):
                available /= c.pue
            allowed = max(
                0, int((available - d["network"]["support_kw"] + 1e-8) // r.kw)
            )
            warning = (
                "One reserve consumed"
                if allowed >= len(ids)
                else "Insufficient remaining bank capacity"
            )
            if kind == "generator":
                warning += " on standby duty during grid outage"
        elif kind == "spine":
            warning = f"Uplink bandwidth reduced by {100 / d['network']['spines']:g}%"
        elif kind == "leaf":
            if c.fabric == "eight_rail":
                degraded.update(descendants.intersection(ids))
                count = sum(
                    x["links"] for x in scene["cables"] if x["source"] == failure
                )
                warning = f"{count} servers lose one of eight fabric links. Job continuity unknown."
            else:
                lost.update(descendants.intersection(ids))
        else:
            lost.add(failure)
    else:
        raise ValueError("Unknown failure")
    lost.update(ids[allowed:])
    return dict(
        failure=failure,
        affected=sorted(lost | degraded | {failure}),
        degraded=sorted(degraded),
        lost_gpus=len(lost) * r.gpus,
        remaining_gpus=d["gpus"] - len(lost) * r.gpus,
        warning=warning,
    )
