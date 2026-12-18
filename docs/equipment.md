# Equipment records and review

Version 0.2.0 ships four NVIDIA server records. All computations work offline. The records contain normalized facts, PDF page references and SHA-256 fingerprints. The manufacturer retains its guide content. Before redistributing data or automating access, check the applicable rights and terms. This repository does not ship vendor documents.

## Source register

Retrieved 2026-12-18. The date in each identifier is the publication date on the PDF cover. Page numbers count from the first physical PDF page. The two formats are editions of the same manufacturer's work. Agreement verifies transcription, without independent lab or site validation.

| System | Guide | PDF pages for hardware / size / maximum input | GPUs | Total GPU GB | Maximum AC W | U |
|---|---|---|---:|---:|---:|---:|
| DGX H100 | [HTML](https://docs.nvidia.com/dgx/dgxh100-user-guide/introduction-to-dgxh100.html) · [PDF](https://docs.nvidia.com/dgx/dgxh100-user-guide/dgxh100-user-guide.pdf) | 10 / 11 / 11 | 8 | 640 | 10200 | 8 |
| DGX H200 | [HTML](https://docs.nvidia.com/dgx/dgxh100-user-guide/introduction-to-dgxh100.html) · [PDF](https://docs.nvidia.com/dgx/dgxh100-user-guide/dgxh100-user-guide.pdf) | 10 / 11 / 11 | 8 | 1128 | 10200 | 8 |
| DGX B200 | [HTML](https://docs.nvidia.com/dgx/dgxb200-user-guide/introduction-to-dgxb200.html) · [PDF](https://docs.nvidia.com/dgx/dgxb200-user-guide/dgxb200-user-guide.pdf) | 10 / 10 / 11 | 8 | 1440 | 14300 | 10 |
| DGX B300 | [HTML](https://docs.nvidia.com/dgx/dgxb300-user-guide/introduction-to-dgxb300.html) · [PDF](https://docs.nvidia.com/dgx/dgxb300-user-guide/dgxb300-user-guide.pdf) | 14 / 13 / 16 | 8 | 2304 | 15000 | 10 |

Select the 200–240 V AC system maximum. The B300 guide separately lists 14.5 kW consumption, and gives 8 × 288 GB alongside a rounded total. Use the 15 kW system maximum and 2304 GB arithmetic total. Ignore individual PSU ratings and component TDP for system load. Use mechanical dimensions from each system guide, including the B200 guide's 482.3 mm maximum width. Sales pages can round measurements differently.

## Running a study

In Catalog, choose server count per rack and enter positive USD prices for the complete populated racks to compare. Empty prices exclude a model. Changing density in this panel clears prices. Applying selects catalog mode and air cooling. Review input prices when editing YAML directly. Example prices are invented for testing and have no purchasing value.

```yaml
version: "1.0"
name: Two candidates
hardware: catalog
grid_kw: 10 MW
budget_usd: 300000000 USD
target_gpus: 1024
cooling: air
min_gpu_memory_gb: 100
servers_per_rack: 4
rack_prices_usd:
  dgx-h200@2026-10-17: 1200000
  dgx-b200@2026-10-17: 1600000
```

Solve each quoted revision independently at fixed density. No cross-generation throughput equivalence is implied by a GPU count. The solver screens rack units against an assumed 42U rack, width against 500 mm and depth against 1000 mm in the existing rack geometry. Air is the only implemented cooling configuration for these servers. Clearances inside racks, rail fit, rack weight, floor loads, per-server network ports, airflow and power feed compatibility require external validation. Switches, infrastructure, heat allocation and operating curves remain assumptions.

In the shipped example, H100 misses the memory target by 20 GB per GPU. The minimum-cost H200 result needs 32 racks with 128 servers. Add five 1.5 kW switches to 128 × 10.2 kW, then multiply by 1.25 for a 1641.375 kW facility peak. The system maximum is an envelope. Average demand remains a scenario.

## Local review workflow

The CLI can read local English DGX introduction tables as UTF-8 HTML or text-based PDF. Install Poppler's `pdftotext` on PATH for PDF input. Only run the parser on trusted documents. PDF processing uses the first 24 pages with a 25-second timeout. The file limit is 64 MiB. No upload, paid model or rate-limited API is involved.

```sh
foundry catalog
foundry catalog --schema
foundry inspect b200.html --model B200
foundry inspect b200.pdf --model B200
foundry review b200.html b200.pdf --model B200 --published 2026-10-17 --retrieved 2026-12-18
```

`inspect` returns a candidate and field changes relative to the latest bundled revision. `review` checks agreement and compares the candidate, including both document fingerprints, with the exact revision. Supply the dates yourself after checking the cover and retrieval log. A pinned match returns 0, new or conflicting data returns 2, and parsing errors or disagreement return 1. Dynamic HTML may change without a specification change. Inspect both the field diff and file hashes.

Neither command changes the registry. For a new release, check authority, edition, selected variant, units and every PDF page manually. Store only the reviewed `candidate` object under `foundry/records/<id>.json`. Keep prior revisions and do not replace a pinned ID. Update the tests, source register and model version. The included IDs each have one reviewed edition so far. Unreviewed files should stay outside the package directory.
