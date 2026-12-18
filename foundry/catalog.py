from dataclasses import asdict, dataclass

from .config import Config
from .equipment import SERVERS
from .support import EVIDENCE

VERSION = "0.4.0"


@dataclass(frozen=True)
class Rack:
    servers: int
    gpu_per_server: int
    kw: float
    memory_gb_per_gpu: int
    usd: float
    compatible: tuple[str, ...]

    @property
    def gpus(self) -> int:
        return self.servers * self.gpu_per_server


RACKS = {
    "modular": Rack(8, 8, 96, 80, 1450000, ("air", "hybrid", "direct_to_chip")),
    "integrated": Rack(1, 72, 102, 128, 1950000, ("direct_to_chip",)),
}


@dataclass(frozen=True)
class Unit:
    kw: int
    usd: int


UNITS = {
    "transformer": Unit(5000, 350000),
    "ups": Unit(2500, 400000),
    "generator": Unit(3000, 650000),
    "cooler": Unit(2000, 320000),
}
SWITCH = {"ports": 64, "kw": 1.5, "usd": 30000, "gbps": 400}


def rack_for(c: Config, profile: str) -> Rack:
    if c.hardware != "catalog":
        if profile not in RACKS or c.hardware not in ("auto", profile):
            raise ValueError("Profile excluded by configuration")
        return RACKS[profile]
    if profile not in c.rack_prices_usd:
        raise ValueError("Missing rack price")
    server = SERVERS[profile].spec
    return Rack(
        c.servers_per_rack,
        server.gpus,
        c.servers_per_rack * server.system_max_w / 1000,
        server.memory_gb // server.gpus,
        c.rack_prices_usd[profile],
        ("air",),
    )


def catalog() -> dict:
    return dict(
        version=VERSION,
        support_sources=EVIDENCE,
        status="Server records from manufacturer guides. Default plant and switch fixtures are synthetic. US study sources are listed separately.",
        servers={key: r.evidence() for key, r in SERVERS.items()},
        racks={k: asdict(v) for k, v in RACKS.items()},
        plant={k: asdict(v) for k, v in UNITS.items()},
        switch=SWITCH,
        references=[
            dict(
                id="GB200 NVL72",
                gpus=72,
                cooling="liquid",
                source="https://www.nvidia.com/en-us/data-center/gb200-nvl72/",
            ),
            dict(
                id="H100 SXM",
                max_tdp_w=700,
                source="https://www.nvidia.com/en-us/data-center/h100/",
            ),
        ],
        retrieved="2026-12-17",
    )
