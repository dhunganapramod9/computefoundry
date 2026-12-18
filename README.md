# ComputeFoundry

Design the infrastructure behind intelligence.

ComputeFoundry screens AI data center concepts against power, budget, land, cooling and minimum GPU requirements. Explore full-rack alternatives, inspect an interactive 3D layout, simulate outages and reproduce the study from YAML.

**Preliminary engineering only.** Default examples use synthetic hardware. Catalog mode uses manufacturer specifications with user-supplied rack prices and either synthetic support equipment or the optional US benchmark. Obtain qualified engineering review, site surveys, utility commitments and vendor data before making construction or procurement decisions.

![Atlas campus in the engineering workspace](docs/studio.png)

## Start locally

Use Python 3.12, [uv](https://docs.astral.sh/uv/), Node 24 with npm and a WebGL 2 browser. From the repository root run

```sh
uv sync --locked --extra web
npm --prefix web ci
npm --prefix web run build
.venv/bin/uvicorn foundry.api:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. Alternatively use `docker compose up --build`. For live UI development start the API and run `npm --prefix web run dev` in another terminal.

## Test phased service

Open **Projects → phased → Engineering**. Four 256-GPU blocks must be available together for 14 days. Inspect July 14, 2027 and compare **Baseline** with **Stage leaves**. Staging makes the fourth block possible at 1.85 MW in this synthetic study. Enter a 19 kW reserve and replay to see why the result changes.

[Reproduce the experiment and review the benchmark](docs/commissioning.md) or run `.venv/bin/foundry commission examples/phased.yaml`. Final design feasibility and time to sustained service are reported separately.

![Compare the same date under different commissioning policies](docs/phased.png)

## Check a commissioning date

Open **Projects → delivery**, then **Engineering** in the left toolbar. Inspect feeder voltages and loading, change activity durations and re-optimize. Select **Maximum compute** and **Validate** to see why a 130 A feeder limits the example to 59 racks. Simulate **leaf-01** to see the impact of losing one of eight network links per affected server.

[Reproduce the delivery study](docs/delivery.md) with the 33-bus cross-check, network tests and scheduling assumptions.

![Feeder loading and construction critical path](docs/delivery.png)

## Audit the US example

Open **Projects → texas** for a 60 MW IT example with manufacturer ratings, a published US construction range and editable assumptions. See the [engineering checks and cost evidence](docs/validation.md) for measured discrepancies, the cost breakdown and reproduction commands. The simplified network underestimates the published 127-node reference by 9.22% without extra IT allowances.

![Benchmark scope and costs](docs/benchmark.png)

```sh
foundry export examples/texas.yaml -o texas.json
foundry audit texas.json
```

## Compare NVIDIA servers

Open **Catalog** to compare DGX H100, H200, B200 and B300. Enter prices for the populated racks you want to compare, or open **Projects → dgx** for a 10 MW example with illustrative pricing. The same study runs with `foundry optimize examples/dgx.yaml`. See [sources, modeling boundaries and offline document review](docs/equipment.md).

![DGX comparison with example price inputs](docs/catalog.png)

## Try the campus

1. The workspace opens the 100 MW Atlas example. Select **Compare**. The minimum-cost modular design has 20,032 GPUs and 37.58625 MW peak. The lower-energy integrated design has 20,016 GPUs and 35.469375 MW peak.
2. Open **Maximum compute** and choose **Simulate → leaf-01**. The 32 disconnected racks remove 2,304 of 56,376 GPUs. Clear the outage. A transformer outage should instead consume one spare.
3. Choose a rack in the inspector or click one in the scene, then focus. Use Site to see reserve land. Drag to orbit, right drag to pan, scroll to zoom. Inspect graph links via Dependencies.
4. Set grid capacity to 100 kW and validate to see shortfalls. Restore 100000 and optimize. Save uses browser storage keyed by name. Export baseline JSON for full precision and YAML for re-running. The PDF is a summary.

## CLI and Python

The core installs without React or FastAPI using `pip install .`. With the web environment activated via `source .venv/bin/activate` run

```sh
foundry init
foundry schema > schema.json
foundry validate examples/campus.yaml
foundry calculate examples/campus.yaml
foundry optimize examples/campus.yaml > designs.json
foundry simulate examples/campus.yaml --design integrated-783 --failure leaf-01
foundry compare examples/cluster.yaml examples/enterprise.yaml
foundry export examples/campus.yaml --format glb -o campus.glb
foundry report examples/campus.yaml -o campus.pdf
```

Commands default to the least capital cost. Use `--design` with simulate, export or report. Supported exports are json, csv, yaml, pdf and glb. Compare accepts YAML configurations or JSON objects and prints changed top-level fields. Exit codes are 0 for success, 1 for input or I/O error, 2 for infeasible or invalid CLI syntax.

```python
from pathlib import Path
from foundry import parse, solve, layout, simulate

config = parse(Path("examples/campus.yaml").read_text())
study = solve(config)
if study["designs"]:
    design = study["designs"][0]
    scene = layout(config, design)
    print(simulate(config, design, scene, "grid-half"))
```

## HTTP API

Browse FastAPI's interactive schema at `/docs`. GET `/api/library` returns examples and catalog. POST `/api/run` accepts JSON with `yaml` text and optional `design` and `failure` strings. Results include model inputs, hash, design alternatives, frontier triples (GPUs, USD, annual electricity USD), limits and selected scene. An infeasible study has an empty design list. Invalid requests return 422. POST `/api/export/{format}` with the same configuration and design downloads baseline bytes. No authentication. Keep the service on localhost.

## Technical notes

[Methodology](docs/engineering-assumptions.md) · [Scope](docs/model-limitations.md) · [Research](docs/research.md) · [Architecture](docs/architecture.md) · [Roadmap](docs/roadmap.md) · [Contributing](CONTRIBUTING.md) · [Verification](PROGRESS.md)

## License

ComputeFoundry is licensed under the [Apache License, Version 2.0](LICENSE). You may use, modify and distribute it commercially under those terms. When redistributing, include the license, preserve applicable notices and mark modified files.

Third-party dependencies and referenced vendor materials retain their own terms. See the [equipment sources](docs/equipment.md) and [infrastructure references](docs/validation.md).
