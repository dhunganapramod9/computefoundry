import hashlib
import json
import re
from decimal import Decimal
from typing import Annotated, Literal

import yaml
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, WithJsonSchema

from .commissioning import Commissioning
from .equipment import SERVERS
from .powerflow import Feeder
from .schedule import Plan
from .support import Support


def quantity(units: dict[str, float]):
    def convert(x: object) -> float:
        if type(x) in (float, int):
            return float(str(x))
        match = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([^\s]+)\s*", str(x))
        if not match or match[2] not in units:
            raise ValueError(f"Expected number in {list(units)}")
        return float(Decimal(match[1]) * Decimal(str(units[match[2]])))

    return BeforeValidator(convert, json_schema_input_type=float | str)


def quantity_schema(units: str, maximum: float) -> WithJsonSchema:
    return WithJsonSchema(
        {
            "anyOf": [
                {"type": "number", "exclusiveMinimum": 0, "maximum": maximum},
                {
                    "type": "string",
                    "pattern": rf"^\s*[0-9]+(?:\.[0-9]+)?\s*(?:{units})\s*$",
                },
            ]
        },
        mode="validation",
    )


Power = Annotated[
    float,
    quantity({"kW": 1, "MW": 1000, "W": 0.001}),
    Field(gt=0, le=1e9),
    quantity_schema("MW|kW|W", 1e9),
]
Money = Annotated[
    float, quantity({"USD": 1}), Field(gt=0, le=1e15), quantity_schema("USD", 1e15)
]
Rate = Annotated[float, Field(ge=0, le=1)]


class Config(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
        strict=True,
        frozen=True,
        validate_default=True,
    )
    version: Literal["1.0"]
    name: str = Field(min_length=1, max_length=80)
    grid_kw: Power
    budget_usd: Money
    target_gpus: int = Field(gt=0, le=10**7)
    hardware: Literal["auto", "modular", "integrated", "catalog"] = "auto"
    cooling: Literal["air", "hybrid", "direct_to_chip"] = "direct_to_chip"
    redundancy: Literal["N", "N+1", "2N"] = "N+1"
    width_m: int = Field(default=350, gt=0, le=10000)
    depth_m: int = Field(default=300, gt=0, le=10000)
    reserve: Rate = 0.15
    rack_limit_kw: Power = 140
    cooling_limit_kw: Power = 100000
    pue: float = Field(default=1.25, ge=1, le=3)
    distribution_loss: Rate = 0.03
    utilization: float = Field(default=0.85, ge=1e-6, le=1)
    idle_fraction: Rate = 0.25
    usd_kwh: float = Field(default=0.075, ge=0, le=10)
    maintenance: Rate = 0.02
    contingency: Rate = 0.1
    installation: Rate = 0.08
    discount: Rate = 0.06
    years: int = Field(default=10, ge=1, le=100)
    land_usd_m2: float = Field(default=20, ge=0, le=1e6)
    build_usd_m2: float = Field(default=3000, ge=0, le=1e6)
    delta_c: float = Field(default=10, ge=1, le=50)

    rack_prices_usd: dict[str, Money] = Field(default_factory=dict, max_length=12)
    servers_per_rack: int = Field(default=4, ge=1, le=42)
    min_gpu_memory_gb: int = Field(default=0, ge=0, le=100000)

    commissioning: Commissioning | None = None
    feeder: Feeder | None = None
    plan: Plan | None = None
    fabric: Literal["single", "eight_rail"] = "single"
    support: Support | None = None

    def model_post_init(self, context: object) -> None:
        if self.commissioning:
            self.commissioning.check(self)
        if self.fabric == "eight_rail" and (
            not self.support
            or self.rack_prices_usd.keys()
            - {"dgx-h100@2026-10-17", "dgx-h200@2026-10-17"}
        ):
            raise ValueError(
                "Eight rails require US support and H100 or H200 catalog racks"
            )
        if self.support:
            if self.hardware != "catalog" or self.cooling != "air":
                raise ValueError(
                    "US reference requires catalog hardware and air cooling"
                )
            if self.build_usd_m2 or self.installation or self.contingency:
                raise ValueError(
                    "Set build_usd_m2, installation and contingency to 0. Construction benchmark includes these costs."
                )
        unknown = self.rack_prices_usd.keys() - SERVERS.keys()
        if unknown:
            raise ValueError(f"Unknown catalog revision: {sorted(unknown)}")
        if self.hardware == "catalog" and not self.rack_prices_usd:
            raise ValueError(
                "Supply a loaded rack price in rack_prices_usd for at least one catalog revision"
            )
        if self.hardware != "catalog" and self.servers_per_rack != 4:
            raise ValueError("Custom servers_per_rack requires hardware: catalog")
        if self.hardware != "catalog" and self.rack_prices_usd:
            raise ValueError("rack_prices_usd requires hardware: catalog")
        if self.distribution_loss > self.pue - 1 + 1e-12:
            raise ValueError("Distribution loss exceeds PUE overhead")

    def digest(self) -> str:
        data = self.model_dump()
        if not self.commissioning:
            data.pop("commissioning")
        if not self.feeder:
            data.pop("feeder")
        if not self.plan:
            data.pop("plan")
        else:
            data["plan"]["tasks"] = dict(sorted(data["plan"]["tasks"].items()))
        if self.fabric == "single":
            data.pop("fabric")
        if not self.support:
            data.pop("support")
        if self.hardware == "catalog":
            data["rack_prices_usd"] = dict(sorted(self.rack_prices_usd.items()))
        else:
            # Preserve hashes of existing version 1.0 studies.
            data.pop("rack_prices_usd")
            data.pop("servers_per_rack")
        if not self.min_gpu_memory_gb:
            data.pop("min_gpu_memory_gb")
        return hashlib.sha256(
            json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()
        ).hexdigest()


class Loader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError("Aliases are unsupported")
        return super().compose_node(parent, index)

    def construct_mapping(self, node, deep=False):
        data = super().construct_mapping(node, deep)
        if len(data) != len(node.value):
            raise ValueError("Duplicate YAML key")
        return data


def parse(raw: str) -> Config:
    if len(raw) > 32000:
        raise ValueError("Configuration exceeds 32k characters")
    try:
        return Config.model_validate(yaml.load(raw, Loader=Loader))
    except (yaml.YAMLError, RecursionError, OverflowError) as e:
        raise ValueError(f"Invalid YAML: {e}") from e


def dump(c: Config) -> str:
    return yaml.safe_dump(json.loads(c.model_dump_json()), sort_keys=False)
