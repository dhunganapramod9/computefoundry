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
