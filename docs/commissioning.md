# Phased commissioning

## Decision

When can the facility deliver **four complete 256-GPU blocks for 14 consecutive days**? Open **Projects → phased → Engineering**. Inspect July 14, 2027 and select **Stage leaves**. Change **Reserve kW** to 19 and choose **Replay scenarios**. The staging advantage disappears. Under Configuration, edit the dated power limits and task overrides to test other assumptions.

The [example](../examples/phased.yaml) is synthetic. The final build stays at 59 four-server H100 racks, 96 switches and 1,888 GPUs. Grid service steps from zero to 1,850 kW on July 1 and to 3,500 kW on September 1. The baseline powers all switches once the infrastructure is ready. Staging powers the 32 spines and only the groups of leaves needed by energized racks. Both policies assume zero load for switched-off devices.

| Scenario with zero reserve | First 14-day window starts | Days earlier | GPU-hours in complete blocks through October 31 |
|---|---|---:|---:|
| Baseline | September 4 | 0 | 3,452,928 |
| Stage leaves | July 14 | 52 | 3,772,416 |
| Shorten transformer delivery by 20 days | September 4 | 0 | 3,526,656 |
| Both changes | July 10 | 56 | 3,870,720 |

Expediting only the transformer accelerates a smaller deployment. The temporary power cap still prevents the fourth block. These are comparisons among supplied scenarios. Faster procurement costs, live switching procedures, crew conflicts and financial returns require additional evidence.

### Verify the boundary by hand

For 32 racks, IT load in kW is 32 × 40.8 + 50 + switch count × 1.716. Multiply by 1.25 PUE. With 96 switches that gives 1,900.42 kW. With 64 switches it gives 1,831.78 kW, leaving 18.22 kW. At 1,850 kW the full fabric fits 31 racks at 1,849.42 kW. Their 992 GPUs form three full blocks with 224 GPUs left over. Staging frees enough power for the fourth block. A 19 kW reserve makes the staged design short by 0.78 kW. The model reports that deficit even while other tasks are pending.

The [Arista datasheet](https://www.arista.com/assets/data/pdf/Datasheets/7060X5-Datasheet.pdf) gives 1,716 W maximum for the 7060DX5-64S. Its typical figure excludes transceivers. The break-even average across all 96 switches is about 1,296 W with zero reserve. Confirm optics, idle modes and metered draw before acting. The [NVIDIA reference](https://docs.nvidia.com/dgx-superpod/reference-architecture-scalable-infrastructure-h100/latest/network-fabrics.html) describes 32-node rail groups. This Ethernet implementation and the job size are study assumptions. See [delivery](delivery.md) for power flow, link scope and scheduling references.

## Contract and boundaries

- Commissioning is optional. Supply an eight-rail catalog design, a feeder and a task plan. The sum of 1–16 batches fixes final rack count within the 256-server fabric limit. Both the construction target and the service request must fit. Final site, cost, plant, feeder and baseline construction deadline checks still apply. An infeasible final candidate has no replay.
- Each batch names a chain of task completions for order, delivery, installation and cold testing. The chain must follow the dependency graph, even for zero-day milestones. Assign permanent rack IDs in batch order. Only the longest contiguous tested prefix can power up. A later batch cannot bypass unfinished earlier racks. Electrical, cooling and fabric task completions release their respective **whole** systems. These milestones describe installation readiness. Powered acceptance follows separately.
- Quote dates in YAML. Grid kW is an absolute limit from the named day through the next release. Provide the first limit at plan start, even if zero. Up to 64 ordered steps can increase or decrease. The study ends before `until`, at most 3,650 calendar days after start. All events on a date take effect together. No day has fractional operation.
- At each change, choose the largest eligible rack prefix whose peak demand plus facility reserve fits the release. Use peak power for racks in acceptance too. The radial solver checks each load level with fixed load shares. A converged final design bounds duties of the fully installed pooled banks under this model. No shared plant or network loads are counted before infrastructure release or if even shared loads cannot fit. The offline state assumes an isolated site. Construction power, black start, interrupted utilities for auxiliaries, independent electrical paths and maintenance switching are outside scope.
- When supply falls, shed highest rack IDs first. Only surviving racks retain continuous test credit. A rack powered on day D is operational on D + acceptance_days if continuously powered through that date. A power cut on the completion date takes precedence. Zero days allows immediate operation. Re-energized racks repeat acceptance. Operational GPUs divided by block size, rounded down, gives complete blocks. No fragmentation, job placement, throughput, measured availability or fabric fault guarantee is implied.
- First availability means meeting the quantity on any day. Sustained service reports the start of the first qualifying run, including one ending exactly at the horizon. Sum complete blocks × GPUs per block × interval days × 24 for capacity in GPU-hours. This includes all full blocks, even beyond the request. A day with three blocks contributes capacity even if the request requires four.
- Compare up to eight named alternatives. Each may override fixed task days and/or the switching policy. Quantity-based duration increments still apply. Construction slack and service windows are distinct. Only scenarios finishing construction by the deadline qualify for earliest service ranking. Days gained is undefined when either sustained date is absent. Alternatives do not change final cost or inventory. Staged activation assumes instant, safe transitions that preserve live service. Confirm that assumption with qualified personnel.
- The 3D scene, annual energy, CAPEX and outage simulator describe the final design only. The model does not optimize construction sequences, forecast workload throughput or predict actual acceptance. Treat operator sign-off and measured readiness as separate requirements.

## Reproduction

From the repository root with the development environment active, run

```sh
foundry validate examples/phased.yaml
foundry commission examples/phased.yaml
foundry export examples/phased.yaml -o phased.json
foundry audit phased.json
foundry report examples/phased.yaml -o phased.pdf
python benchmarks/commissioning.py
pytest -q tests/test_commissioning.py
```

The final solver status applies to sizing. Each replay reports READY, SHORTFALL within the observation period, or UNKNOWN on unresolved feeder convergence. The commission command returns exit code 2 unless the selected baseline is ready. Validate returns 2 if no selected baseline qualifies. A named alternative can succeed while the baseline fails. Invalid inputs return 1. JSON and CSV include dated intervals. The PDF summarizes service. The standalone audit checks baseline dates, applied power, acceptance credit and totals from reported energized counts. It does not prove maximality, solve the feeder or audit alternatives.

## ComputeFoundry Bench

The [daily reference](../benchmarks/commissioning.py) enumerates each possible prefix in integer watts and tracks uninterrupted days independently for each rack. It uses hand-derived release days for this fixture and assumes the previously screened feeder is sufficient. It verifies the production event solver against daily operational counts, first and sustained dates and block GPU-hours. The 12 synthetic cases span exact limits, one watt short, late or absent power, zero acceptance time, partial outages and coincident changes.

| Method | False-ready days | Missed-ready days | Absolute block-hour error |
|---|---:|---:|---:|
| Event replay | 0 | 0 | 0 |
| Correct fabric without acceptance | 56 | 0 | 7,464 |
| Resize fabric with acceptance | 221 | 0 | 5,592 |
| Resize fabric without acceptance | 275 | 0 | 12,864 |
| Linear power scaling | 275 | 0 | 12,864 |
| Final installation only | 9 | 302 | 47,568 |

A false-ready day counts a prediction of at least four blocks when fewer are available. A missed day reverses that condition. Absolute block-hour error sums the magnitude of each daily difference multiplied by 24. The linear model scales 59 racks by available MW divided by final peak MW and caps at installed inventory. Final-only waits for full inventory and sufficient power. Both omit test credit. These deliberately simplified comparators illustrate omitted assumptions. The 3,612 case-days share one design and are neither independent samples nor field validation. A useful next check is a separate operator dataset with actual utility releases, metered switch power, test interruptions and signed handover dates.
