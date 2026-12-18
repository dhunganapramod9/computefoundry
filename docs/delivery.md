# Delivery study

Open **Projects → delivery → Engineering**. The selected eight-rack design has 256 GPUs, 445.04 kW peak IT and 556.30 kW peak grid demand. With the example inputs the earliest ready date is August 18, 2027. Change Utility connection from 165 to 180 fixed days and re-optimize. Ready moves to September 2. Setting 209 misses the September 30 deadline by one day. Reopen the example to reset.

The largest feasible alternative has 59 racks (1,888 GPUs). At 60 racks the main feeder requires 130.527 A against 130 A despite spare grid capacity. The solver uses the same constraints for the CLI and browser. Check the first excluded count under Validate. The model assumes the same load fractions as the site grows.

## Reproduce

Run from the repository root in the activated development environment.

```sh
foundry optimize examples/delivery.yaml
foundry simulate examples/delivery.yaml --failure leaf-01
foundry export examples/delivery.yaml -o delivery.json
foundry audit delivery.json
foundry report examples/delivery.yaml -o delivery.pdf
pytest -q tests/test_delivery.py
curl -fLsS https://raw.githubusercontent.com/MATPOWER/matpower/master/data/case33bw.m -o case33bw.m
python benchmarks/radial.py case33bw.m
```

The benchmark checks the input SHA-256 before reading the original bus and closed branch tables as data. If upstream changes, review the revision before accepting a new hash. Only the download requires connectivity. The project does not redistribute the case.

## Electrical checks

The optional feeder covers IT at peak, including switches and fixed other IT. Specify line-to-line kV, lagging load power factor, minimum per-unit voltage and up to 100 branches in parent-first order from source. Each branch supplies a fraction of total IT at its receiving bus. Fractions sum to one. Supply series resistance and reactance per phase in ohms for the full run, plus allowable line current in amperes after derating. The support power factor independently converts equipment kVA ratings into kW.

Following [MATPOWER current summation](https://matpower.app/manual/matpower/DistributionPowerFlow.html), start at nominal phase voltage, accumulate conjugate constant-power currents upstream, then propagate complex voltage drops downstream. Stop when the maximum change is below 1e-10 pu. Unresolved convergence after 100 iterations or near-zero voltage returns UNKNOWN if other constraints permit the candidate. Reject excess current, undervoltage or losses above the distribution allowance. Three-phase real losses sum 3 × R × current squared. The PUE already covers this allowance. No second energy charge applies.

On the [Baran and Wu 33-bus case](https://doi.org/10.1109/61.25627) the sweep took nine iterations and reported 202.67712642 kW losses. A separate dense bus-admittance Newton calculation gave 202.67712646 kW and 0.91309048 pu at bus 18. Maximum complex voltage disagreement was below 8e-12 pu. Tests include the analytical high-voltage solution for a resistive two-bus feeder. These comparisons share input data and authorship. They establish numerical agreement for those cases only.

The model assumes a balanced, single-voltage radial feeder with a stiff source and passive branches. It omits transformer taps, shunts, harmonics, fault currents, protection, unbalance, transients and outage reconfiguration. Use site drawings, actual conductor data, qualified load-flow studies and metering for review.

## Fabric and failure scope

[NVIDIA's DGX guide](https://docs.nvidia.com/dgx/dgxh100-user-guide/introduction-to-dgxh100.html) describes the network modules. The [SuperPOD reference](https://docs.nvidia.com/dgx-superpod/reference-architecture-scalable-infrastructure-h100/latest/network-fabrics.html) groups 32 nodes by rail on InfiniBand. Our optional Ethernet design uses that grouping with the [US switch assumption](validation.md). It requires H100 or H200 records and US support. Validate NIC mode, breakout, optics, reach, congestion control and vendor compatibility separately.

Eight 400 Gb/s links per server connect to eight distinct leaves per group. Each leaf connects once to each of 32 shared spines. Each switch has 64 ports. This permits 256 servers in full racks at most. The extra 14 × 28 m hall holds up to 96 switch envelopes. Cost and power include the counted switches. Price cabling and optics explicitly within the owner allowance where absent from quotes. JSON groups parallel physical links by endpoint pair. Length uses horizontal Manhattan distance times link count with no slack, vertical allowance or routing obstacles.

A leaf loss removes one link per affected server. A spine loss removes 1/32 of the aggregate uplink capacity. A two-group max-flow test found 256 links across the cut, falling to 224 after one leaf failed. Remaining connectivity cannot guarantee job survival, throughput or recovery time. Storage, management and external fabrics require separate inventories.

## Schedule and commercial scope

The optional plan accepts up to 80 tasks. Quote ISO dates in YAML. Dependencies are finish-to-start, in calendar days, with exclusive finish dates. Add the ceiling of quantity divided by per_day to fixed days for racks, halls, switches, transformers, generators, ups or coolers. A forward pass finds earliest starts. A backward pass from the latest finish gives total float. Critical activities have zero float. Deadline slack is separate. All terminal activities must finish. Cycles and missing dependencies fail validation. The audit recomputes task completion by repeated dependency relaxation against the exported inventory.

Use the [GAO Schedule Assessment Guide](https://www.gao.gov/products/gao-16-89g) for schedule review. This example assumes unlimited parallel crews, fixed lead times, no holidays and no probabilistic delays. Replace all dates and rates with utility commitments, supplier lead times and contractor sequencing. The sample extrapolates the [60 MW construction benchmark](validation.md) far below its reference size. Pricing, feeder parameters and dates are illustrative. No independent engineering approval or site estimate is implied.
