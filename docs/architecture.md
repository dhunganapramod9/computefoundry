# Architecture

```mermaid
flowchart LR
YAML --> Config --> Evaluate --> Search
Evaluate --> Layout --> Graph --> Failure
Search --> CLI
Search --> FastAPI --> React --> WebGL
Layout --> Export
```

A single Python wheel owns the model. Exact enumeration is tractable for two synthetic profiles or a set of version-pinned [server records](equipment.md) at fixed density with up to 2048 racks each. Every increase in rack count increases cost and power and cannot restore feasibility under the fixed hall packing rule. Stop at first violation per profile. Keep geometry out of the inner loop and check selected layouts independently. A static React client and same-origin API simplify local operation. Store named projects in the user's browser. No user accounts or server-side project state.

The [delivery options](delivery.md) run inside candidate evaluation. The fabric fixes the switch inventory before calculating IT demand. The feeder receives that demand and a loss allowance. The plan receives installed quantities. Under fixed shares, passive impedances and lagging loads on the normal high-voltage branch, increasing IT raises current and reduces receiving voltage. Task durations never decrease with quantity. Unresolved load flow stops the search with UNKNOWN unless another constraint already rules out the candidate. Layout expands aggregated rack connections after selection. The standalone audit reads only the export.

[Phased commissioning](commissioning.md) fixes final rack inventory from ordered batches. Once the engine screens final designs, it replays the baseline and task or switching alternatives on each selected design. An electrical load curve per policy avoids repeated feeder solves at identical loads. The event loop partitions time at utility steps, task milestones and acceptance completions. The operational set is a prefix of persistent rack IDs. The standalone audit checks baseline credit by taking the minimum powered prefix over a trailing window. The benchmark independently tracks each rack daily.
