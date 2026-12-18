import { Handover } from "./Handover";
import { useState } from "react";
import { Design, num } from "./model";
import { stringify } from "yaml";

type Plan = { deadline: string; tasks: Record<string, { days: number }> };
export function Engineering({
  d,
  input,
  apply,
}: {
  d: Design;
  input: Record<string, unknown>;
  apply: (yaml: string) => void;
}) {
  const f = d.power_flow,
    s = d.schedule,
    n = d.network;
  const plan = input.plan as Plan | null;
  const [task, setTask] = useState(s?.tasks[0].task ?? "");
  return (
    <div className="engineering">
      {d.commissioning && (
        <Handover
          report={d.commissioning}
          replay={(reserve_kw, acceptance_days) =>
            apply(
              stringify(
                {
                  ...input,
                  commissioning: {
                    ...(input.commissioning as object),
                    reserve_kw,
                    acceptance_days,
                  },
                },
                { version: "1.1" },
              ),
            )
          }
        />
      )}
      <p>
        {d.id} · {num(d.it_kw)} kW IT · {num(n.rails)}{" "}
        {n.rails === 1 ? "rail" : "rails"} · {num(n.downlinks)} downlinks ·{" "}
        {num(n.uplinks)} uplinks at 400 Gb/s
      </p>
      {f && (
        <>
          <h3>
            IT feeder · {f.iterations} iterations · {f.loss_kw.toFixed(3)} of{" "}
            {num(f.loss_budget_kw)} kW loss allowance
          </h3>
          <div className="matrix">
            <table>
              <thead>
                <tr>
                  <th>Branch</th>
                  <th>Voltage (pu)</th>
                  <th>Current (A)</th>
                  <th>Loading</th>
                  <th>Loss (kW)</th>
                </tr>
              </thead>
              <tbody>
                {f.buses.map((b) => (
                  <tr key={b.bus}>
                    <th>
                      {b.parent} → {b.bus}
                    </th>
                    <td>{b.voltage_pu.toFixed(5)}</td>
                    <td>{num(b.current_a)}</td>
                    <td>{num(b.loading_pct)}%</td>
                    <td>{b.loss_kw.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
      {s && plan && (
        <>
          <h3>
            {d.commissioning ? "Construction complete" : "Ready"} {s.ready} ·{" "}
            {s.days} days · {s.slack_days} days to deadline
          </h3>
          <p>
            Calendar days from {s.tasks[0].start} · finish dates exclusive ·{" "}
            <strong>Critical path</strong> in amber
          </p>
          <div className="matrix">
            <table>
              <thead>
                <tr>
                  <th>Activity</th>
                  <th>Elapsed time</th>
                  <th>Finish</th>
                  <th>Float (days)</th>
                </tr>
              </thead>
              <tbody>
                {[...s.tasks]
                  .sort((a, b) => a.start_day - b.start_day)
                  .map((t) => (
                    <tr key={t.task}>
                      <th>{t.critical ? <strong>{t.task}</strong> : t.task}</th>
                      <td className="timeline">
                        <div
                          style={{
                            marginLeft:
                              (100 * t.start_day) / (s.days || 1) + "%",
                            width: (100 * t.days) / (s.days || 1) + "%",
                            background: t.critical ? "#f8b765" : "var(--cyan)",
                          }}
                        />
                      </td>
                      <td>{t.finish}</td>
                      <td>{t.float_days}</td>
                    </tr>
                  ))}
              </tbody>
            </table>
          </div>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const days = Number(new FormData(e.currentTarget).get("days"));
              apply(
                stringify(
                  {
                    ...input,
                    plan: {
                      ...plan,
                      tasks: {
                        ...plan.tasks,
                        [task]: { ...plan.tasks[task], days },
                      },
                    },
                  },
                  { version: "1.1" },
                ),
              );
            }}
          >
            <label>
              Activity
              <select
                aria-label="Activity"
                value={task}
                onChange={(e) => setTask(e.target.value)}
              >
                {s.tasks.map((t) => (
                  <option key={t.task}>{t.task}</option>
                ))}
              </select>
            </label>
            <label>
              Fixed days
              <input
                key={task}
                name="days"
                required
                type="number"
                min="0"
                max="3650"
                defaultValue={plan.tasks[task].days}
              />
            </label>
            <button className="primary">Re-optimize</button>
          </form>
          <p>
            Installation time from quantities is added to fixed days.
            Re-optimizing opens the lowest CAPEX design.
          </p>
        </>
      )}
      {(!s || !f) && (
        <p>
          Use Projects → delivery to explore the feeder and construction
          schedule, or add the optional sections in Configuration.
        </p>
      )}
    </div>
  );
}
