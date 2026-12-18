import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { parse, stringify } from "yaml";
import {
  Workflow,
  Boxes,
  Download,
  Save,
  ScanLine,
  Play,
  GitCompare,
  Activity,
  FileCode,
  BookOpen,
  FolderOpen,
  Plus,
  Network,
  ChevronRight,
  X,
  Database,
  ChartColumn,
  TriangleAlert,
  SlidersHorizontal,
} from "lucide-react";
import { Design, Result, num, money } from "./model";
import { Equipment, Catalog } from "./Equipment";
import { Engineering } from "./Engineering";
import Viewport from "./Viewport";
import "./style.css";

type Library = { examples: Record<string, string>; catalog: Catalog };
function Rows({ data }: { data: object }) {
  return (
    <>
      {Object.entries(data).map(([k, v]) => (
        <div key={k} className="row">
          <span>{k.replaceAll("_", " ")}</span>
          <b>
            {typeof v === "number"
              ? num(v)
              : v === null
                ? "Bundled"
                : String(v)}
          </b>
        </div>
      ))}
    </>
  );
}
function Compare({ r, choose }: { r: Result; choose: (id: string) => void }) {
  const [axis, A] = useState(1);
  const maxX = Math.max(...r.frontier.map((p) => p[0])),
    maxY = Math.max(1, ...r.frontier.map((p) => p[axis]));
  return (
    <>
      <div className="cards">
        {r.designs.map((d) => (
          <article key={d.id}>
            <h3>{d.id}</h3>
            <Rows
              data={{
                GPUs: d.gpus,
                racks: d.racks,
                GPU_m2: d.gpu_m2,
                IT_kW: d.it_kw,
                facility_kW: d.peak_kw,
                PUE: d.pue,
                spare_kW: d.headroom_kw,
                cooling_kW: d.plant.cooler.usable_kw,
                CAPEX: money(d.capex),
                annual: money(d.opex),
                TCO: money(d.tco),
                ...Object.fromEntries(
                  Object.entries(d.plant).map(([k, v]) => [k, v.count]),
                ),
              }}
            />
            <button onClick={() => choose(d.id)}>
              Open design <ChevronRight />
            </button>
          </article>
        ))}
      </div>
      <h3>Pareto frontier · {r.frontier.length} designs</h3>
      <select
        aria-label="Chart axis"
        value={axis}
        onChange={(e) => A(+e.target.value)}
      >
        <option value={1}>CAPEX</option>
        <option value={2}>Annual electricity</option>
      </select>{" "}
      ↑ 0 – {money(maxY)}
      <svg className="plot" viewBox="0 0 700 150">
        {r.frontier.map((p, i) => (
          <circle
            key={i}
            cx={5 + (690 * p[0]) / maxX}
            cy={145 - (140 * p[axis]) / maxY}
            r={2}
            fill="#63e4ee"
          >
            <title>
              {p[0]} GPUs · {money(p[axis])}
            </title>
          </circle>
        ))}
      </svg>
      GPUs → 0 – {num(maxX)}
    </>
  );
}
function DependencyGraph({ scene }: { scene: Result["scene"] }) {
  const [node, setNode] = useState("rack-01");
  const names = Array.from(new Set(scene.edges.flat()));
  const incoming = scene.edges.filter((e) => e[1] === node).map((e) => e[0]);
  const outgoing = scene.edges.filter((e) => e[0] === node).map((e) => e[1]);
  const nodes = (list: string[]) =>
    list.length
      ? list.map((n) => (
          <button key={n} onClick={() => setNode(n)}>
            {n}
          </button>
        ))
      : "None";
  return (
    <>
      <select
        aria-label="Graph node"
        value={node}
        onChange={(e) => setNode(e.target.value)}
      >
        {names.map((n) => (
          <option key={n}>{n}</option>
        ))}
      </select>
      <h3>Upstream · {incoming.length}</h3>
      {nodes(incoming)}
      <h2 style={{ marginTop: 20, color: "#64ddec" }}>↓ {node} ↓</h2>
      <h3>Downstream · {outgoing.length}</h3>
      {nodes(outgoing)}
    </>
  );
}

function Inspector({
  r,
  d,
  id,
  pick,
}: {
  r: Result;
  d: Design;
  id: string;
  pick: (s: string) => void;
}) {
  const b = r.scene.boxes.find((o) => o.id === id);
  return (
    <aside>
      <h2>
        <ScanLine /> Inspector
      </h2>
      <select
        aria-label="Select equipment"
        value={id}
        onChange={(e) => pick(e.target.value)}
      >
        <option value="">Facility overview</option>
        {r.scene.boxes.map((x) => (
          <option key={x.id}>{x.id}</option>
        ))}
      </select>
      {b ? (
        <>
          <h3>{b.id}</h3>
          <Rows
            data={{
              ...Object.fromEntries(
                Object.entries(b).filter(
                  ([k]) => !["id", "upstream", "downstream"].includes(k),
                ),
              ),
              units: "kW · USD · m",
            }}
          />
          <h3>Dependencies</h3>
          {b.upstream.join(" / ")}
          <h3>Feeds</h3>
          {b.downstream.join(", ") || "Terminal node"}
        </>
      ) : (
        <>
          {d.server_record && (
            <>
              <h3>{d.profile}</h3>
              <Rows
                data={{
                  servers: d.servers,
                  rack_kW: d.rack_kw,
                  GB_per_GPU: d.gpu_memory_gb,
                }}
              />
              <a
                style={{ color: "var(--cyan)" }}
                href={d.server_record.html}
                target="_blank"
                rel="noreferrer"
              >
                System guide ↗
              </a>
            </>
          )}
          {d.support_basis !== "synthetic" && (
            <>
              <h3>US benchmark · 2026</h3>
              <Rows
                data={{
                  other_IT_kW: d.other_it_kw,
                  checks: r.audit?.passed ? "Passed" : "Review",
                }}
              />
            </>
          )}
          {d.commissioning && (
            <>
              <h3>Commissioning · Engineering</h3>
              <p>
                Baseline sustained service ·{" "}
                {d.commissioning.scenarios[0].sustained ??
                  d.commissioning.scenarios[0].status}
              </p>
            </>
          )}
          <h3>Grid allocation</h3>
          <strong>
            {num(d.peak_kw / 1000)}{" "}
            <small>/ {num(+r.inputs.grid_kw / 1000)} MW</small>
          </strong>
          <progress max={+r.inputs.grid_kw} value={d.peak_kw} />
          <Rows
            data={{
              headroom_MW: d.headroom_kw / 1000,
              average_MW: d.average_kw / 1000,
              annual_GWh: d.annual_kwh / 1e6,
            }}
          />
          <h3>Installed · {r.inputs.redundancy}</h3>
          {Object.entries(d.plant).map(([k, v]) => (
            <details key={k}>
              <summary>
                {k} <b>× {v.count}</b>
              </summary>
              <Rows data={v} />
            </details>
          ))}
          <h3>Thermal balance</h3>
          <Rows data={d.thermal} />
          <h3>Fabric</h3>
          <Rows data={{ ...d.network, cable_m: r.scene.cable_m }} />
          <h3>Footprint</h3>
          <Rows data={d.space} />
        </>
      )}
    </aside>
  );
}
function App() {
  const [lib, B] = useState<Library>(),
    [raw, W] = useState(""),
    [loaded, D] = useState(""),
    [r, S] = useState<Result>(),
    [id, P] = useState(""),
    [modal, M] = useState(""),
    [busy, U] = useState(false),
    [error, E] = useState(""),
    [fail, F] = useState("leaf-01"),
    [saved, H] = useState<Record<string, string>>(() =>
      JSON.parse(localStorage.getItem("projects") || "{}"),
    );
  async function run(
    yaml: string,
    design?: string,
    failure?: string,
    fmt?: string,
    open = "",
  ) {
    U(true);
    E("");
    try {
      const res = await fetch(fmt ? "/api/export/" + fmt : "/api/run", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ yaml, design, failure }),
      });
      if (!res.ok) throw Error(String((await res.json()).detail));
      if (fmt) {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(await res.blob());
        a.download = "foundry-" + design + "." + fmt;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 5000);
        M("");
        return;
      }
      const next: Result = await res.json();
      S(next);
      D(stringify(next.inputs, { version: "1.1" }));
      W(stringify(next.inputs, { version: "1.1" }));
      M(next.designs.length ? open : "Validation");
      if (design !== r?.selected) P("");
      if (!failure) F("leaf-01");
    } catch (e) {
      E(String(e));
    } finally {
      U(false);
    }
  }
  useEffect(() => {
    fetch("/api/library")
      .then((x) => x.json())
      .then((data) => {
        B(data);
        run(data.examples.campus);
      })
      .catch((e) => E(String(e)));
  }, []);
  let input: Record<string, unknown> = {};
  try {
    const obj = parse(raw, { maxAliasCount: 0 });
    if (obj && typeof obj === "object") input = obj;
  } catch {
    /* API presents detailed YAML errors */
  }
  const dirty = raw !== loaded;
  const d = r?.designs.find((a) => a.id === r.selected);
  const choose = (design: string) => run(loaded, design);
  function field(key: string, label: string, options?: string[]) {
    const update = (v: string) =>
      W(
        stringify(
          {
            ...input,
            ...(key === "hardware" && v !== "catalog"
              ? { rack_prices_usd: {}, servers_per_rack: 4 }
              : {}),
            [key]: options || key === "name" ? v : v === "" ? "" : Number(v),
          },
          { version: "1.1" },
        ),
      );
    return (
      <label key={key}>
        {label}
        {options ? (
          <select
            value={String(input[key] ?? "")}
            onChange={(e) => update(e.target.value)}
          >
            {options.map((v) => (
              <option key={v}>{v}</option>
            ))}
          </select>
        ) : (
          <input
            type={key === "name" ? "text" : "number"}
            value={String(input[key] ?? "")}
            onChange={(e) => update(e.target.value)}
          />
        )}
      </label>
    );
  }
  const support =
    input.support && typeof input.support === "object"
      ? (input.support as Record<string, unknown>)
      : null;
  const fields = (
    <>
      {field("grid_kw", "Grid capacity · kW")}
      {field("budget_usd", "Budget · USD")}
      {field("target_gpus", "Minimum GPUs")}
      {field("hardware", "Hardware", [
        ...(support ? [] : ["auto", "modular", "integrated"]),
        "catalog",
      ])}
      {input.hardware === "catalog" && (
        <button onClick={() => M("Catalog")}>Set rack prices</button>
      )}
      {field("min_gpu_memory_gb", "Min memory · GB/GPU")}
      {field("cooling", "Cooling", ["air", "hybrid", "direct_to_chip"])}
      {field("redundancy", "Redundancy", ["N", "N+1", "2N"])}
      {field("pue", "Target PUE")}
      {support && (
        <details>
          <summary>US benchmark inputs</summary>
          {Object.entries({
            power_factor: "Power factor",
            chiller_fraction: "Chiller capacity fraction",
            switch_usd: "Switch · USD",
            other_it_kw: "Other IT · kW",
            other_usd: "Owner allowance · USD",
          }).map(([key, label]) => (
            <label key={key}>
              {label}
              <input
                type="number"
                value={String(support[key] ?? "")}
                onChange={(e) =>
                  W(
                    stringify(
                      {
                        ...input,
                        support: {
                          ...support,
                          [key]:
                            e.target.value === "" ? "" : Number(e.target.value),
                        },
                      },
                      { version: "1.1" },
                    ),
                  )
                }
              />
            </label>
          ))}
          {field("usd_kwh", "Electricity · USD/kWh")}
          <p>{String(support.price_note)}</p>
        </details>
      )}
    </>
  );
  const actions = [
    ["Projects", FolderOpen],
    ["New project", Plus],
    ["Configuration", FileCode],
    ["Catalog", Database],
    ["Financial", ChartColumn],
    ["Engineering", Workflow],
    ["Dependencies", Network],
    ["Documentation", BookOpen],
  ] as const;
  return (
    <div className="app" aria-busy={busy}>
      <header>
        <button className="brand" onClick={() => M("ComputeFoundry")}>
          <Boxes /> ComputeFoundry
        </button>
        <button onClick={() => M("Projects")}>
          {String(input.name || "Project")} ▾
        </button>
        <div className="push" />
        <button
          title="Save project"
          onClick={() => {
            try {
              const s = { ...saved, [String(input.name)]: raw };
              localStorage.setItem("projects", JSON.stringify(s));
              H(s);
              M("Projects");
            } catch (e) {
              E(String(e));
            }
          }}
        >
          <Save /> Save
        </button>
        <button
          onClick={() =>
            run(raw, undefined, undefined, undefined, "Validation")
          }
        >
          <ScanLine /> Validate
        </button>
        <button className="primary" onClick={() => run(raw)}>
          <Play /> Optimize
        </button>
        {["Simulate", "Compare", "Export"].map((v, i) => {
          const Icon = [Activity, GitCompare, Download][i];
          return (
            <button disabled={!d || dirty} key={v} onClick={() => M(v)}>
              <Icon />
              {v}
            </button>
          );
        })}
      </header>
      {error && (
        <div role="alert" onClick={() => E("")}>
          {error} ×
        </div>
      )}
      {dirty && (
        <div className="warning">
          Inputs changed · displayed results reflect the previous run. Optimize
          to refresh.
        </div>
      )}
      {busy && <div className="busy">Processing…</div>}
      <div className="work">
        <nav>
          {actions.map(([k, Icon]) => (
            <button
              key={k}
              disabled={
                ["Financial", "Dependencies", "Engineering"].includes(k) &&
                (!d || dirty)
              }
              title={k}
              onClick={() => M(k)}
            >
              <Icon />
            </button>
          ))}
        </nav>
        <aside>
          <h2>
            <SlidersHorizontal /> Design inputs
          </h2>
          {fields}
          <button onClick={() => M("Configuration")}>
            <FileCode /> Edit YAML
          </button>
          <h3>Site envelope</h3>
          {field("width_m", "Width · m")}
          {field("depth_m", "Depth · m")}
        </aside>
        <main>
          {d && r ? (
            <>
              <div className="metrics">
                {Object.entries({
                  "Facility MW": num(d.peak_kw / 1000),
                  "IT MW": num(d.it_kw / 1000),
                  GPUs: num(d.gpus),
                  Racks: d.racks,
                  PUE: d.pue,
                  CAPEX: money(d.capex),
                  "OPEX / yr": money(d.opex),
                }).map(([k, v]) => (
                  <div key={k}>
                    {k}
                    <b>{v}</b>
                  </div>
                ))}
              </div>
              <Viewport
                key={r.hash + r.selected}
                r={r}
                selected={id}
                pick={P}
              />
              {r.impact && (
                <div className="warning">
                  {r.impact.failure} · {d.gpus} → {r.impact.remaining_gpus} GPUs
                  · {r.impact.lost_gpus} lost · {r.impact.warning}{" "}
                  <button onClick={() => choose(d.id)}>Clear</button>
                </div>
              )}
              <div className="results">
                <h2>
                  Design alternatives{" "}
                  <small>
                    {r.checked} evaluated · {num(r.runtime_ms)} ms
                  </small>
                  <button onClick={() => M("Validation")}>Validation ↗</button>
                </h2>
                {r.designs.map((x) => (
                  <button
                    key={x.id}
                    className={"design " + (x.id === d.id ? "active" : "")}
                    disabled={dirty}
                    onClick={() => choose(x.id)}
                  >
                    <span title={x.objectives.join(" · ")}>
                      {x.objectives[0].replace(/@[^ ]+/, "")}
                    </span>
                    <span title={x.id}>
                      {x.id.replace(/@\d{4}-\d{2}-\d{2}/, "")}
                    </span>
                    <span>{num(x.gpus)} GPUs</span>
                    <span>{money(x.capex)}</span>
                    <ChevronRight />
                  </button>
                ))}
              </div>
            </>
          ) : (
            <div className="empty">
              {r ? (
                <>
                  <TriangleAlert /> No feasible design{" "}
                  <button onClick={() => M("Validation")}>
                    View constraints
                  </button>
                </>
              ) : (
                "Loading engineering model…"
              )}
            </div>
          )}
        </main>
        {d && r && <Inspector r={r} d={d} id={id} pick={P} />}
      </div>
      <footer>
        <span>
          {r?.status} · {r?.hash.slice(0, 12)}
        </span>{" "}
        Preliminary ·{" "}
        {d?.support_basis === "us-ai-2026"
          ? "US construction benchmark"
          : "Synthetic support systems"}{" "}
        · Assumed prices · Qualified review required
      </footer>
      {modal && (
        <div className="shade" onClick={() => M("")}>
          <section
            role="dialog"
            aria-label={modal}
            onClick={(e) => e.stopPropagation()}
          >
            <h2>
              {modal}
              <button title="Close" onClick={() => M("")}>
                <X />
              </button>
            </h2>
            {modal === "Projects" && (
              <>
                <h3>Saved on this device</h3>
                {Object.keys(saved).length === 0
                  ? "No saved projects"
                  : Object.entries(saved).map(([k, v]) => (
                      <button key={k} onClick={() => run(v)}>
                        {k}
                      </button>
                    ))}
                <h3>Example projects & constraint tests</h3>
                {Object.entries(lib?.examples || {}).map(([k, v]) => (
                  <button key={k} onClick={() => run(v)}>
                    {k}
                  </button>
                ))}
              </>
            )}
            {modal === "New project" && (
              <>
                <p>Start from current inputs. Save under a unique name.</p>
                {field("name", "Project name")}
                {fields}
                <button onClick={() => run(raw)}>Create design</button>
              </>
            )}
            {modal === "Configuration" && (
              <>
                <textarea
                  aria-label="YAML"
                  value={raw}
                  onChange={(e) => W(e.target.value)}
                />
                <button onClick={() => run(raw)}>Apply & optimize</button>
                <button onClick={() => W(loaded)}>Revert</button>
              </>
            )}
            {modal === "Catalog" && lib && (
              <Equipment
                catalog={lib.catalog}
                input={input}
                apply={(rack_prices_usd, servers_per_rack) =>
                  run(
                    stringify(
                      {
                        ...input,
                        hardware: "catalog",
                        cooling: "air",
                        rack_prices_usd,
                        servers_per_rack,
                      },
                      { version: "1.1" },
                    ),
                  )
                }
              />
            )}
            {modal === "Validation" && r && (
              <>
                <h3>
                  {r.status} · {r.checked} candidates
                </h3>
                {r.rejected.map((x) => (
                  <p key={x.profile}>
                    {x.profile} · {x.violations.join(" / ")}
                  </p>
                ))}
                {d && (
                  <>
                    {d.commissioning && (
                      <p>
                        Final design · {r.status} / Baseline service ·{" "}
                        {d.commissioning.scenarios[0].status}
                      </p>
                    )}
                    <h3>{d.id} · constraint margins</h3>
                    <Rows data={d.margins} />
                    <h3>
                      {d.commissioning
                        ? "Sizing scope"
                        : "Next rack beyond each profile limit"}
                    </h3>
                    <Rows data={r.limits} />
                  </>
                )}
                {d?.warnings.map((w) => (
                  <p key={w}>{w}</p>
                ))}
                {r.audit && (
                  <details>
                    <summary>
                      {r.audit.checks.filter((x) => x.pass).length}/
                      {r.audit.checks.length} baseline calculation checks passed
                    </summary>
                    <p>
                      Independent calculation path. Professional sign-off
                      required.
                    </p>
                    {r.audit.checks.map((x) => (
                      <Rows
                        key={x.field}
                        data={{
                          [x.field]: x.pass
                            ? "Pass"
                            : x.observed + " vs " + x.expected,
                        }}
                      />
                    ))}
                  </details>
                )}
                <pre>{r.hash}</pre>
              </>
            )}
            {modal === "Compare" && r && <Compare r={r} choose={choose} />}
            {modal === "Financial" && d && (
              <>
                {d.cost_range.capex_low !== undefined && (
                  <>
                    <h3>US advanced AI · construction range</h3>
                    <strong>
                      {money(d.cost_range.capex_low)} – {money(d.capex)}
                    </strong>
                    <p>
                      Total CAPEX scenarios using $14–16 per peak IT watt for
                      construction. The budget test uses the upper scenario.{" "}
                      {d.cost_range.scope}
                    </p>
                    {["construction", "scope"].map((k) => (
                      <p key={k}>
                        <a
                          style={{ color: "var(--cyan)" }}
                          href={lib?.catalog.support_sources[k].url}
                          target="_blank"
                          rel="noreferrer"
                        >
                          {lib?.catalog.support_sources[k].name} ↗
                        </a>
                      </p>
                    ))}
                  </>
                )}
                <h3>CAPEX · USD</h3>
                {Object.entries(d.costs).map(([k, v]) => (
                  <div key={k}>
                    <Rows data={{ [k]: money(v) }} />
                    <progress max={d.capex} value={v} />
                  </div>
                ))}
                <Rows
                  data={{
                    TCO: money(d.tco),
                    NPC: money(d.npc),
                    USD_GPU_hour: d.usd_gpu_hour,
                  }}
                />
                <h3>Annual OPEX · electricity price multiplier</h3>
                <Rows data={d.price_sensitivity} />
              </>
            )}
            {modal === "Engineering" && d && r && (
              <Engineering
                key={r.hash}
                d={d}
                input={r.inputs}
                apply={(yaml) =>
                  run(yaml, undefined, undefined, undefined, "Engineering")
                }
              />
            )}
            {modal === "Dependencies" && r && (
              <>
                <p>
                  Directed supply and network links · {r.scene.edges.length}{" "}
                  edges
                </p>
                <DependencyGraph scene={r.scene} />
              </>
            )}
            {modal === "Simulate" && d && r && (
              <>
                <p>
                  Single outage · pooled reserves · shed highest rack IDs first
                </p>
                <select
                  aria-label="Failure"
                  value={fail}
                  onChange={(e) => F(e.target.value)}
                >
                  {["grid-half", ...r.scene.boxes.map((x) => x.id)].map((v) => (
                    <option key={v}>{v}</option>
                  ))}
                </select>
                <button onClick={() => run(loaded, d.id, fail)}>
                  Run failure
                </button>
              </>
            )}
            {modal === "Export" && d && (
              <>
                <p>Baseline design · {d.id} · YAML exports inputs only</p>
                {["json", "yaml", "csv", "pdf", "glb"].map((v) => (
                  <button
                    key={v}
                    onClick={() => run(loaded, d.id, undefined, v)}
                  >
                    {v.toUpperCase()}
                  </button>
                ))}
              </>
            )}
            {["Documentation", "ComputeFoundry"].includes(modal) && (
              <>
                <h1>Design the infrastructure behind intelligence.</h1>
                <p>
                  Choose a project, edit requirements and optimize. Search
                  covers uniform full racks, four spines and fixed halls. Select
                  a row to load a design. Drag to orbit, right-drag to pan,
                  scroll to zoom. Select equipment for dependencies. Site shows
                  the reserve strip.
                </p>
                <p>
                  Peak facility power = IT × PUE. IT includes switches.
                  Electricity uses a linear idle-to-peak utilization curve.
                  Price and cooling assumptions are illustrative. No CFD,
                  scheduling or construction certification.
                </p>
                <button onClick={() => M("")}>Launch workspace</button>
                <button onClick={() => run(lib!.examples.campus)}>
                  Explore example
                </button>
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
