import { useState } from "react";
import { num } from "./model";
type Window = {
  start: string;
  finish: string;
  days: number;
  grid_kw: number;
  peak_kw: number;
  it_kw: number;
  switches: number;
  energized_racks: number;
  operational_racks: number;
  blocks: number;
  gpus: number;
  blockers: string[];
  min_pu: number | null;
  max_loading_pct: number | null;
};
type Scenario = {
  name: string;
  switch_policy: string;
  first: string | null;
  sustained: string | null;
  status: string;
  reason?: string;
  days_gained: number | null;
  construction_slack_days: number;
  block_gpu_hours: number | null;
  timeline: Window[];
  milestones: {
    first_rack: number;
    last_rack: number;
    ordered: string;
    delivered: string;
    installed: string;
    tested: string;
  }[];
};
export type HandoverReport = {
  earliest_scenarios: string[];
  reserve_kw: number;
  acceptance_days: number;
  required_blocks: number;
  block_gpus: number;
  sustain_days: number;
  until: string;
  scenarios: Scenario[];
};

export function Handover({
  report: r,
  replay,
}: {
  report: HandoverReport;
  replay: (reserve_kw: number, acceptance_days: number) => void;
}) {
  const [index, select] = useState(0);
  const [date, setDate] = useState("");
  const scenario = r.scenarios[index];
  const rows = scenario.timeline;
  const first = rows[0]?.start;
  const current =
    date || r.scenarios[0].timeline.find((t) => t.gpus > 0)?.start || first;
  const row =
    rows.find((t) => t.start <= current && current < t.finish) ?? rows[0];
  const max = Math.max(
    r.required_blocks,
    ...r.scenarios.flatMap((s) => s.timeline.map((t) => t.blocks)),
  );
  return (
    <div className="handover">
      <h3>
        Commissioning · {r.required_blocks} × {r.block_gpus} GPUs for{" "}
        {r.sustain_days} consecutive days
      </h3>
      <p>
        Earliest service among on-time builds ·{" "}
        <strong>
          {r.earliest_scenarios.join(" / ") || "No qualifying scenario"}
        </strong>
        . Select a scenario to inspect the same date.
      </p>
      <div className="matrix">
        <table>
          <thead>
            <tr>
              <th>Scenario</th>
              <th>First available</th>
              <th>Sustained</th>
              <th>Days gained</th>
              <th>Block GPU-hours</th>
            </tr>
          </thead>
          <tbody>
            {r.scenarios.map((s, i) => (
              <tr key={s.name}>
                <th>
                  <button aria-pressed={i === index} onClick={() => select(i)}>
                    {s.name}
                  </button>
                </th>
                <td>{s.first ?? "—"}</td>
                <td>{s.sustained ?? s.status}</td>
                <td>{s.days_gained ?? "—"}</td>
                <td>
                  {s.block_gpu_hours === null ? "—" : num(s.block_gpu_hours)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {scenario.reason && <p role="status">{scenario.reason}</p>}
      {row && (
        <>
          <h3>
            {scenario.name} · {scenario.switch_policy} fabric ·{" "}
            {scenario.construction_slack_days} days construction slack
          </h3>
          <div
            className="block-chart"
            aria-label="Complete GPU blocks by interval"
          >
            {rows.map((t) => (
              <button
                key={t.start}
                style={{ flex: t.days }}
                aria-pressed={t === row}
                onClick={() => setDate(t.start)}
                title={t.start + " · " + t.blocks + " blocks"}
                aria-label={t.start + " · " + t.blocks + " blocks"}
              >
                <span
                  style={{
                    height: (100 * t.blocks) / max + "%",
                    background:
                      t.blocks >= r.required_blocks ? "var(--cyan)" : "#f8b765",
                  }}
                />
              </button>
            ))}
          </div>
          <div className="chart-axis">
            <span>{first}</span>
            <span>Complete blocks · cyan meets quantity</span>
            <span>{r.until}</span>
          </div>
          <label>
            Inspect date
            <input
              type="date"
              aria-label="Inspect date"
              min={first}
              max={new Date(Date.parse(r.until) - 86400000)
                .toISOString()
                .slice(0, 10)}
              value={current}
              onChange={(e) => {
                const v = e.target.value;
                if (v >= first && v < r.until) setDate(v);
              }}
            />
          </label>
          <div className="cards">
            <article>
              <h3>Operational</h3>
              <b>
                {row.blocks} blocks · {num(row.gpus)} GPUs
              </b>
              <p>
                {row.operational_racks} of {row.energized_racks} powered racks
                accepted
              </p>
            </article>
            <article>
              <h3>Peak / grid</h3>
              <b>
                {num(row.peak_kw)} / {num(row.grid_kw)} kW
              </b>
              <p>
                {row.switches} switches · {num(row.it_kw)} kW IT
              </p>
            </article>
            <article>
              <h3>Service constraints</h3>
              <b>{row.blockers.join(" · ") || "Quantity met"}</b>
              <p>
                {row.min_pu === null
                  ? "Offline"
                  : row.min_pu.toFixed(5) + " pu minimum"}
              </p>
            </article>
          </div>
          <details>
            <summary>Rack milestones</summary>
            <div className="matrix">
              <table>
                <thead>
                  <tr>
                    <th>Racks</th>
                    <th>Ordered</th>
                    <th>Delivered</th>
                    <th>Installed</th>
                    <th>Cold tested</th>
                  </tr>
                </thead>
                <tbody>
                  {scenario.milestones.map((m) => (
                    <tr key={m.first_rack}>
                      <th>
                        {m.first_rack}–{m.last_rack}
                      </th>
                      <td>{m.ordered}</td>
                      <td>{m.delivered}</td>
                      <td>{m.installed}</td>
                      <td>{m.tested}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        </>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          const fd = new FormData(e.currentTarget);
          replay(Number(fd.get("reserve")), Number(fd.get("acceptance")));
        }}
      >
        <label>
          Reserve kW
          <input
            name="reserve"
            type="number"
            min="0"
            max="1000000000"
            step="any"
            required
            defaultValue={r.reserve_kw}
          />
        </label>
        <label>
          Acceptance days
          <input
            name="acceptance"
            type="number"
            min="0"
            max="3650"
            required
            defaultValue={r.acceptance_days}
          />
        </label>
        <button className="primary">Replay scenarios</button>
      </form>
      <p>
        Fixed inventory · whole blocks only · modeled capacity through {r.until}{" "}
        exclusive. Costs and annual energy cover the final design. Edit grid
        steps and alternatives in Configuration.
      </p>
    </div>
  );
}
