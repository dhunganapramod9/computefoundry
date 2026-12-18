# Engineering assumptions · model 0.5.0

[Phased commissioning](commissioning.md) fixes inventory and screens service separately from final feasibility.

See [delivery](delivery.md) for optional feeder, eight-rail and schedule constraints. The eight-rail model is bounded by 256 servers and adds one network hall.

The version "1.0" YAML schema uses canonical units in field names. Power accepts numeric kW or strings such as "1 MW", "500 kW" and "100 W". Budget accepts numeric USD or "100000 USD". Dimensions use whole metres. Rates are fractions. Unknown fields, aliases, duplicate keys and invalid dimensions fail. Runtime validation also checks converted bounds and PUE overhead. SHA-256 covers normalized JSON in declared field order, including defaults. Match both hash and model version when comparing studies. Inputs are treated as supplied assumptions.

## Catalog mode

See [server records](equipment.md) for data sources, density, compatibility and quote assumptions. The configuration pins model IDs and the report carries the selected record and source hashes.

## Synthetic inventory

See [catalog.py](../foundry/catalog.py) for fixture prices and ratings. Each modular rack holds eight 8-GPU servers at 96 kW total. An integrated rack is one indivisible 72-GPU assembly at 102 kW requiring direct-to-chip cooling. Rack ratings include all server and storage overhead. No standalone GPU TDP is added. No prices are quotes. Manufacturer reference records are informational.

## US reference mode

See [validation](validation.md) for the opt-in power ratings, fixed additional IT, public cost range, strict upper budget test, tariff assumptions and physical limitations. In that mode use 1.716 kW per switch plus fixed other IT for peak, average and outage cases. The construction range replaces the default plant and installation charges.

## Model equations for default fixtures

- Racks start at ceil(target / GPUs per rack). One 400 Gbps downlink per rack, up to 32 downlinks per leaf, four equal-speed uplinks to four distinct spines. Each spine supports 64 leaves. Worst leaf oversubscription is occupied downlinks / 4. Cable is the sum of horizontal Manhattan distances between linked switch and rack centers including switch-to-switch runs. No slack or vertical runs.
- IT kW = racks × rack kW + (leaves + 4) × 1.5 kW. Peak grid kW = IT × PUE. Divide grid kW by PUE to get the IT upper bound. Distribution loss = IT × loss fraction. Cooling and other auxiliaries share the rest of PUE overhead. Neither is added again.
- Annual kWh = 8760 × PUE × (switch kW + rack total kW × [idle fraction + (1 − idle fraction) × utilization]). No leap year or demand charges.
- All IT load becomes heat. Liquid capture of rack heat is 0%, 50% or 85% for air, hybrid or direct-to-chip fixtures. Remaining heat including switches goes to air. Water flow in kg/s = liquid kW / (4.186 kJ/kg/K × delta_c). Cooler rating covers total IT heat duty, excluding plant self-heat. cooling_limit_kw caps usable IT heat duty.
- UPS and cooling banks serve IT load. Transformer and standby generator banks serve peak facility load. Active count N = ceiling(load / unit rating). Installed count is N, N+1 or 2N. Usable design capacity excludes reserved units. Failure dispatch pools all remaining units, retains switch overhead, sheds highest rack indices first. Generator loss assumes standby duty. Grid-half excludes generator dispatch. One spine loss retains connectivity, one leaf loss disconnects its downstream racks.
- Each hall occupies 14 × 28 m with up to eight rows of eight 0.8 × 1.2 m racks at 1.5 × 3 m pitch, alternating orientation and 1.8 m aisles. Switches occupy a separate front strip. Fill up to four halls across. Place plant in 6 × 12 m cells with 1 m margins, up to 18 columns behind the halls. Reserve the far fraction of site depth. Dimensions include clearance cells. Object coordinates use minimum x,z corners and vertical y. Reducing reserve increases usable depth.
- CAPEX sums equipment, hall construction and site land plus installation on non-land subtotal then contingency on all costs. Annual OPEX = electricity + maintenance fraction × CAPEX. TCO = CAPEX + years × OPEX. NPC discounts each year-end OPEX. Unit economics divide CAPEX by GPUs or peak MW and TCO by utilized GPU-hours. Sensitivity varies tariff ±20% at constant design.

## Search and reproducibility

Exact discrete search over compatible profiles and integer rack counts through 2048. Within a profile costs, load and required dimensions are nondecreasing. Width fixes hall and yard packing. Once a constraint fails above the target, larger designs cannot restore feasibility. Selected optima include the smallest footprint, minimum CAPEX, OPEX and energy, and highest GPU count. Equal solutions share labels. Minimum peak also maximizes grid headroom within the feasible set. Profile ceilings show expansion potential. Limits report the first excluded point. More power alone cannot fix a budget or footprint shortfall.

The frontier maximizes GPUs and minimizes CAPEX and annual energy. Descending GPU count makes dominance checks possible against just the smallest previously visited design per profile. The browser plots projections. A zero tariff can flatten the cost axis. Exact completion reports gap zero with no seed. A Python timeout discards incomplete results. API timing is excluded from CLI results. Rendered numbers round for readability.
