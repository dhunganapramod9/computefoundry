# Engineering checks and cost evidence · 0.3.0

**Use for screening only.** The checks below use manufacturer tables, an independent calculation path and two external scientific libraries. No independent human reviewer, site measurements, stamped design, binding quote or procurement authorization was involved.

## What agrees and what diverges

| Check | Observed result | Interpretation |
|---|---|---|
| [NVIDIA H100 planning, table 2](https://docs.nvidia.com/dgx-superpod/design-guides/dgx-superpod-data-center-design-h100/latest/planning.html) | 32 servers at 1, 2 or 4 per rack yield 32, 16 or 8 racks at 10.2, 20.4 or 40.8 kW each. All three reproduce 326.4 kW. | Compute-only maximum power agrees. Both inputs and reference originate with NVIDIA. |
| Same guide, 127-node component table | Published peak totals 1,442.120 kW. Model with a single Ethernet fabric and no extra IT yields 1,309.128 kW. | The 132.992 kW shortfall is 9.222% of published peak. |
| Heat balance for the published 127-node example | Published rows sum to 4,920,716 BTU/h. Converting 1,442,120 W using 1,055.05585262 J per international-table BTU yields 4,920,717.69 BTU/h. | Agreement within row rounding. This checks units and steady-state energy balance. |
| [IAPWS-IF97](https://iapws.org/relguide/IF97-Rev.html) water enthalpy | Across the three cases below, the constant heat-capacity estimate was low by 0.031–0.181%. | Only the mass-flow equation for pure water was checked. |
| [HiGHS through SciPy MILP](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.milp.html) | The Texas upper bound is 1,536 racks. The engine found a matching layout with 49,152 GPUs. | Maximum count for this fixed problem. Rack 1,537 adds a leaf and exceeds the 80 MW grid limit by 685 W. |

The 127-node test uses one H100 server per rack to avoid padding. Compute alone agrees at 1,295.4 kW. NVIDIA's other systems draw 146.72 kW at peak, including storage servers, management and multiple network fabrics. Eight modeled switches draw 13.728 kW. For a real project, add only incremental load through `other_it_kw` and account for its purchase in the owner allowance. A single percentage derived from this example would distort unrelated designs. The allowance has no failure nodes, cable paths or physical footprint. Allocate space separately before relying on capacity.

Water comparison for the campus example at 25,540.8 kW of liquid duty and a 10 K rise at 0.2 MPa absolute. The reference divides duty by the IAPWS enthalpy difference at constant pressure.

| Inlet °C | Reference kg/s | Model kg/s | Relative error |
|---:|---:|---:|---:|
| 15 | 610.335 | 610.148 | −0.031% |
| 25 | 611.041 | 610.148 | −0.146% |
| 35 | 611.256 | 610.148 | −0.181% |

The 0.5% regression threshold applies to this sweep only. No hydraulic pressure drop, pumps, additives, CFD, heat exchanger sizing or ambient performance was validated.

## Texas example and evidence

Open **Projects → texas**. Use **US benchmark inputs** to edit assumptions, **Financial** to inspect scope and **Validate** to reconcile the selected baseline. Older configurations retain the synthetic plant and prices. The opt-in US scenario uses catalog servers and air cooling. The [source register](../foundry/support_sources.json) includes URLs, retrieval dates and SHA-256 fingerprints of the original pages. Unit ratings below are screening inputs. Electrical and mechanical interfaces, actual footprints and independent fault domains remain unverified.

| Category | Published rating | Texas modeling choice |
|---|---|---|
| [Daelim pad-mounted transformer](https://www.daelimtransformer.com/2500-kva-transformer.html) | 2,500 kVA, 60 Hz, 480/277 V secondary option | 2,375 kW at 0.95 power factor |
| [Eaton 9395P](https://www.eaton.com/us/en-us/catalog/backup-power-ups-surge-it-power-distribution/power-xpert-9395p-high-performance-ups.html) | 1,200 kW and 1,200 kVA, 480 V option | 1,140 kW at 0.95 power factor. No battery runtime assurance. |
| [Cummins C3000D6E](https://www.cummins.com/en-na/generators/products/c3000d6e) | Standby 3,000 kW / 3,750 kVA | Lower of kW and kVA × power factor. Standby only. Data center continuous is 2,750 kW. |
| [Trane Ascend](https://www.trane.com/commercial/north-america/us/en/products-systems/chillers/data-center-chillers.html) | Up to 2 MW thermal | 80% capacity factor gives 1,600 kW. This scenario requires a site-specific performance selection. |
| [Arista 7060DX5-64S](https://www.arista.com/assets/data/pdf/Datasheets/7060X5-Datasheet.pdf#page=6) | 64 × 400 GbE, maximum draw 1,716 W | Hold at maximum continuously. Check optics and cable BOM separately. |

One common power factor is assumed at all relevant interfaces. Actual power factors can differ. The system does not verify the downstream conversion from 480 V to server AC inputs. Voltage drop, harmonics, protective coordination, short circuit current, fuel, site derating and tier certification are outside this model.

### Cost reconciliation

[Turner & Townsend's 2026–27 index](https://www.turnerandtownsend.com/insights/data-centre-construction-cost-index-2026-27/) reports $14–16/W for advanced US AI facilities. Its [methodology](https://reports.turnerandtownsend.com/data-centre-construction-cost-index-2026/methodology) uses a typical 60 MW IT baseline. Applying this range to peak IT watts is a screening assumption. These are US scenarios, without a Texas-specific construction bid or a statistical confidence interval.

For the minimum Texas design, 1,440 racks at 40.8 kW, 49 switches at 1.716 kW and a 1,200 kW other-IT allowance yield 60,036.084 kW IT. PUE 1.25 gives 75,045.105 kW facility peak. N+1 capacity requires 33 transformers, 54 UPS units, 27 standby generators and 39 chillers under the screening assumptions.

| Component | Low USD | High USD | Basis |
|---|---:|---:|---|
| Construction including MEP | 840,505,176 | 960,577,344 | Published range × 60,036,084 IT W |
| Loaded racks | 1,440,000,000 | 1,440,000,000 | Example input, $1M per populated rack |
| Switches | 1,470,000 | 1,470,000 | Example input, $30k each |
| Land | 3,240,000 | 3,240,000 | Example input, $20/m² |
| Owner allowance | 50,000,000 | 50,000,000 | Illustrative exclusions allowance |
| **Total** | **2,335,215,176** | **2,455,287,344** | **Upper scenario controls feasibility** |

Construction includes shell, fit-out, mechanical and electrical equipment, contractor margin and contingency. Separate plant prices are unknown and stay null. No equipment bid was found that justified assigning them individually. Set `build_usd_m2`, `installation` and `contingency` to zero in this mode to avoid overlap. Explicitly budget excluded client work, utility connections, site conditions, professional fees and additional IT. Because the benchmark is per IT watt, changing redundancy can alter fit and counts without changing cost. Obtain alternate bids before comparing redundancy strategies.

[EIA table 2.10](https://www.eia.gov/electricity/annual/html/epa_02_10.html) gives a 2025 Texas industrial average of 6.35 cents/kWh. At 585,019,999.8 kWh/year this yields $37.15M in annual electricity. The example uses a flat historical average. Actual tariffs, demand charges, interconnection costs and energy contracts can differ materially.

## Reproduce from the checkout

Use the README setup and activate the environment. The standalone audit needs only the Python standard library. It counts scene objects and independently recomputes capacity, power, annual equivalent hours, energy, rates and costs from the JSON. It does not check file authenticity, unmodeled systems, or global optimality.

```sh
foundry export examples/texas.yaml -o texas.json
python foundry/audit.py texas.json
python benchmarks/superpod.py
foundry export examples/campus.yaml -o campus.json
uv run --no-project --python 3.12 benchmarks/scientific.py campus.json texas.json
```

`foundry audit texas.json` is equivalent to the standalone check. Success returns 0. A discrepancy returns 2. The scientific script uses optional pinned packages, independent of production dependencies. Its six-variable MILP relaxes spatial packing, which can only increase the maximum. The matching feasible design establishes the bound for the fixed example. It does not generalize to other studies.

## Before an engineering decision

Obtain a site utility letter and tariff, dated vendor quotes with scope and freight, a complete storage and fabric BOM, room and yard drawings, OEM performance curves at site conditions, and an electrical single-line diagram. Have qualified electrical and mechanical engineers independently verify these inputs, functional redundancy, thermal delivery, dynamic response and commissioning tests. No construction or investment decision should rely on the example alone.
