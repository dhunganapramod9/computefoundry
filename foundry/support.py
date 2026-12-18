"""US capacity screening. Ratings and construction rates have different scopes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

EVIDENCE = json.loads(Path(__file__).with_name("support_sources.json").read_text())
LOW_USD_W = 14
HIGH_USD_W = 16
SWITCH_KW = 1.716


class Support(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, allow_inf_nan=False
    )
    basis: Literal["us-ai-2026"]
    power_factor: float = Field(ge=0.1, le=1)
    chiller_fraction: float = Field(ge=0.1, le=1)
    switch_usd: float = Field(gt=0, le=1e9)
    other_it_kw: float = Field(ge=0, le=1e8)
    other_usd: float = Field(ge=0, le=1e15)
    price_note: str = Field(min_length=1, max_length=240)

    def ratings(self) -> dict[str, float]:
        return {
            "transformer": 2500 * self.power_factor,
            "ups": 1200 * self.power_factor,
            # Standby rating limited by both the engine and alternator.
            "generator": min(3000, 3750 * self.power_factor),
            "cooler": 2000 * self.chiller_fraction,
        }


def cost_range(it_kw: float, subtotal: float) -> dict:
    return {
        "basis": "US advanced AI construction, USD per peak IT watt",
        "usd_per_it_w_low": LOW_USD_W,
        "usd_per_it_w_high": HIGH_USD_W,
        "capex_low": subtotal + it_kw * 1000 * LOW_USD_W,
        "capex_high": subtotal + it_kw * 1000 * HIGH_USD_W,
        "budget_test": "upper scenario",
        "scope": "Shell, fit-out and MEP included. Client works, utility connections, professional fees and other exclusions require separate allowances.",
    }
