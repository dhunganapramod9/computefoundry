# ComputeFoundry · local preview 0.5.0

[Phased commissioning](docs/commissioning.md) tracks batch handover, utility limits and acceptance interruptions. Open Projects → phased → Engineering. The staged fabric advances four-block service by 52 days at zero reserve. A 19 kW reserve erases this advantage.

- 109 Python tests, five Chromium workflows, Ruff checks and formatting, mypy, UI lint, production build and the three-fixture performance harness passed locally.
- A separate daily calculation matched operational counts across 3,612 synthetic case-days. The isolated wheel generated PDF, CSV and JSON, and the example passed 215 baseline reconciliation checks.
- No external validation of switching safety, acceptance dates or costs. Vite reported bundle size and directive warnings. Docker and hosted CI were not run for this branch.

----

# ComputeFoundry · local preview 0.4.0

Open Projects → delivery → Engineering. [Reproduction and boundaries](docs/delivery.md) describe peak feeder screening, eight-rail Ethernet and calendar-day scheduling. Existing project inputs keep their prior hashes.

- The example permits 59 racks. At 60 the main feeder exceeds 130 A. The minimum design has 43 calendar days to spare. A leaf failure removes one link each from 32 servers.
- The 33-bus sweep and nodal Newton check agree to within 8e-12 pu. Both calculations were developed in this project. External professional review, measured duty data and supplier quotes remain outstanding. The example extrapolates construction costs from a much larger reference.
- 84 Python tests, four browser workflows, Ruff, mypy, UI lint and production build passed. The performance harness ran on three fixtures. An isolated wheel produced PDF and JSON and passed 102 export checks on the example. Vite emitted bundle size and module directive warnings. Docker and hosted CI were not rerun.
- Apache-2.0 covers the project. Independent engineering review remains outstanding.

----

# ComputeFoundry · local preview 0.3.0

The opt-in Texas study combines public equipment ratings, an aggregate US construction benchmark and explicit assumptions. Prior studies retain their original fixture pricing. [Evidence, reproduction and limitations](docs/validation.md) cover the method and decision boundaries.

- Corrected a false infeasible result at 75045.105 kW, with regression tests at equality and one watt below.
- The arithmetic audit passed 36 checks for the minimum Texas design. Tests also detect changed costs, power, inventory and capacity. The external HiGHS upper bound agrees with the maximum count of 1536 racks. IAPWS water flow errors stayed below 0.182% in the three tested cases.
- The 127-node published reference exceeded modeled IT by 132.992 kW without an additional IT allowance. Do not extrapolate the 9.222% discrepancy. Obtain actual storage, management and network inventories.
- 66 Python tests and 3 Chromium workflows passed. Ruff, mypy, strict TypeScript, Oxlint, Prettier, production bundle and isolated wheel checks passed. Vite still warns about bundle size and client directives. No Docker rebuild or hosted CI run for this revision.
- No independent professional sign-off or supplier quotes. The benchmark cannot price redundancy changes or validate site-specific performance. Next obtain measured BOM and duty data, validate interfaces and replace site assumptions. Licensing remains pending.

----

# ComputeFoundry · local preview 0.2.0

The equipment milestone now supports DGX H100, H200, B200 and B300 with version-pinned HTML/PDF evidence, a local parser and comparison CLI, quote-based search, GPU memory requirements and browser comparison. The existing synthetic mode remains available. [Source register, reproduction and manual review](docs/equipment.md).

Run `foundry optimize examples/dgx.yaml`. The 100 GB minimum excludes H100 and the least-cost design at example prices is 32 four-server H200 racks, 1024 GPUs and 1641.375 kW peak. Pricing and support equipment are illustrative. No independent engineering certification.

## Verification for 0.2.0

- All 52 Python tests and both Chromium Playwright workflows passed. Inspected the catalog at 1440 × 940 and 390 × 844. The mobile comparison scrolls horizontally.
- All four source pairs matched their stored profiles and hashes using local copies. The installed wheel independently reproduced the B300 check and generated PDF and JSON. Live API responses agreed with the SDK for nine examples and with the installed wheel's DGX scene.
- Ruff, mypy, Oxlint, Prettier, strict TypeScript, production build and lockfile check passed. Build warnings about JS bundle size and client directives remain. Docker and hosted CI were not run for this revision.
- Ten warm trials on this machine measured median search / layout milliseconds of 0.19 / 0.19 for cluster, 3.32 / 1.68 for enterprise and 37.94 / 14.50 for campus. Browser orbit timing varies with software rendering.

Next expand the supported source formats, validate real support equipment, and model mixed hardware with workload-specific constraints. Each server has one published revision so far. See [limitations](docs/model-limitations.md). Licensing remains pending.

----

# ComputeFoundry · local preview 0.1.0

## Working today

The Python SDK, CLI, browser and HTTP API share one validated configuration and deterministic model. The 1, 10 and 100 MW examples run end to end. Five additional examples demonstrate hard constraints. The workspace supports editing, local saves, optimal designs, a Pareto plot, orthographic and perspective equipment inspection, dependency traversal, single failures, cost sensitivity and five export formats.

The model searches two synthetic uniform rack profiles with fixed support equipment, switch topology and hall packing. Exact enumeration permits independent checks on small cases. See [architecture](docs/architecture.md) and [equations](docs/engineering-assumptions.md). The analytical model cannot certify site feasibility or engineering safety. Manufacturer records do not supply solver pricing.

## Verification

Follow [setup](README.md) and [test instructions](CONTRIBUTING.md). Run `foundry optimize examples/campus.yaml` and `foundry simulate examples/campus.yaml --design integrated-783 --failure leaf-01` in the activated environment.

- 30 Python tests passed including properties, small-case exhaustive comparison, CLI parity, geometry, API, failures and exports. Ruff checks, mypy, strict TypeScript, Oxlint, Prettier and production build passed. Vite flagged bundle size and ignored library client directives.
- Chromium Playwright exercised selection, camera controls, comparison, failure simulation, PDF download, infeasibility, changes to grid, hardware and budget, and mobile sizing. Inspected screenshots at 1440 × 920 and 390 × 844. No console errors on the passing run.
- Installed the core wheel in an isolated environment and ran init and validate. CI is provided but has not run on GitHub.

### Measurements on the development machine

Median milliseconds over ten warm runs via `python benchmarks/run.py`. Layout includes graph construction on the largest design. Timings exclude file I/O and frontend rendering.

| Case | Candidates checked | Equipment boxes | Search ms | Layout ms |
|---|---:|---:|---:|---:|
| 1 MW | 7 | 21 | 0.17 | 0.15 |
| 10 MW | 76 | 103 | 1.15 | 0.74 |
| 100 MW | 1028 | 942 | 19.25 | 8.48 |

Headless Chromium with software WebGL took 4.19 s for a 30-step scripted orbit of 783 racks in one run. This includes browser automation latency. Hardware GPU performance is unverified.

## Remaining work

Review licensing before public release. Apache-2.0 would permit commercial reuse with attribution and provide an explicit contributor patent grant. No license was applied. Next validate data and formulas with qualified specialists, expand mixed equipment and placement optimization, and benchmark rendering on hardware. See [limitations](docs/model-limitations.md) and [roadmap](docs/roadmap.md). The local preview uses workspace panels in place of separate routed pages. No deadline scheduling, ambient failure model, live telemetry, validated IFC, or verified vendor pricing.
