"""Source-backed server specifications. Only bundled releases enter the solver."""

import hashlib
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, PositiveInt, model_validator


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class Server(Record):
    model: Literal["H100", "H200", "B200", "B300"]
    gpus: PositiveInt
    memory_gb: PositiveInt
    system_max_w: PositiveInt
    rack_u: PositiveInt
    height_mm: float = Field(gt=0, allow_inf_nan=False)
    width_mm: float = Field(gt=0, allow_inf_nan=False)
    depth_mm: float = Field(gt=0, allow_inf_nan=False)

    @model_validator(mode="after")
    def check_capacity(self):
        if self.memory_gb % self.gpus:
            raise ValueError("Expected integral GB per GPU")
        if self.height_mm > self.rack_u * 44.45 + 1:
            raise ValueError("Server height exceeds rack units")
        return self

    @property
    def guide(self) -> str:
        return "dgx" + ("h100" if self.model == "H200" else self.model.lower())


class Revision(Record):
    spec: Server
    published: date
    retrieved: date
    html_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    pdf_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    hardware_page: PositiveInt
    mechanical_page: PositiveInt
    power_page: PositiveInt

    @model_validator(mode="after")
    def dates(self):
        if self.published > self.retrieved:
            raise ValueError("Document date after retrieval")
        return self

    @property
    def key(self) -> str:
        return f"dgx-{self.spec.model.lower()}@{self.published}"

    def evidence(self) -> dict:
        guide = self.spec.guide
        base = f"https://docs.nvidia.com/dgx/{guide}-user-guide/"
        return {
            **self.model_dump(mode="json"),
            "id": self.key,
            "manufacturer": "NVIDIA",
            "category": "server",
            "status": "HTML and PDF cross-checked",
            "input": "200–240 V AC",
            "price_usd": None,
            "html": base + f"introduction-to-{guide}.html",
            "pdf": base + guide + "-user-guide.pdf",
            "record_sha256": hashlib.sha256(
                self.model_dump_json().encode()
            ).hexdigest(),
        }


def load_records(folder: Path) -> dict[str, Revision]:
    result: dict[str, Revision] = {}
    for path in sorted(folder.glob("*.json")):
        entry = Revision.model_validate_json(path.read_bytes())
        if entry.key in result or path.stem != entry.key:
            raise ValueError(f"Invalid or duplicate revision: {path}")
        result[entry.key] = entry
    return result


SERVERS = load_records(Path(__file__).with_name("records"))


def changes(before: Server, after: Server) -> dict:
    if before.model != after.model:
        raise ValueError("Cannot compare revisions across models")
    left = before.model_dump()
    return {
        key: [left[key], v] for key, v in after.model_dump().items() if left[key] != v
    }
