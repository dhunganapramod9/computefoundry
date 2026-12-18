import { useState } from "react";
import { ExternalLink, Database } from "lucide-react";
import { num } from "./model";

type Server = {
  id: string;
  manufacturer: string;
  published: string;
  retrieved: string;
  html: string;
  pdf: string;
  record_sha256: string;
  hardware_page: number;
  mechanical_page: number;
  power_page: number;
  input: string;
  spec: {
    model: string;
    gpus: number;
    memory_gb: number;
    system_max_w: number;
    rack_u: number;
    width_mm: number;
    height_mm: number;
    depth_mm: number;
  };
};
export type Catalog = {
  support_sources: Record<
    string,
    { name: string; rating: string; url: string }
  >;
  servers: Record<string, Server>;
  version: string;
};
type Prices = Record<string, number>;

export function Equipment({
  catalog,
  input,
  apply,
}: {
  catalog: Catalog;
  input: Record<string, unknown>;
  apply: (quotes: Prices, count: number) => void;
}) {
  const { servers, support_sources, ...fixtures } = catalog;
  const [prices, setPrices] = useState<Prices>(() =>
    typeof input.rack_prices_usd === "object" && input.rack_prices_usd !== null
      ? (input.rack_prices_usd as Prices)
      : {},
  );
  const [count, setCount] = useState(String(input.servers_per_rack ?? 4));
  const list = Object.values(servers).sort(
    (a, b) =>
      a.spec.system_max_w - b.spec.system_max_w ||
      a.spec.memory_gb - b.spec.memory_gb,
  );
  const metrics: [string, (record: Server) => string | number][] = [
    ["GPU count", (r) => r.spec.gpus],
    ["GPU memory · GB", (r) => num(r.spec.memory_gb)],
    ["System max · W", (r) => num(r.spec.system_max_w)],
    ["Rack units", (r) => r.spec.rack_u],
    ["Height · mm", (r) => r.spec.height_mm],
    ["Width · mm", (r) => r.spec.width_mm],
    ["Depth · mm", (r) => r.spec.depth_mm],
    ["AC input", (r) => r.input],
    ["Guide revision", (r) => r.published],
  ];
  const valid =
    Object.keys(prices).length > 0 &&
    Object.entries(prices).every(
      ([k, v]) => servers[k] && v > 0 && Number.isFinite(v),
    ) &&
    Number.isInteger(+count) &&
    +count >= 1 &&
    +count <= 42;
  return (
    <div className="equipment">
      <h3>NVIDIA DGX · Server comparison</h3>
      <p>
        Specifications cross-checked against the HTML and PDF editions of each
        NVIDIA guide. Pricing is unknown until supplied.
      </p>
      <div className="matrix">
        <table>
          <thead>
            <tr>
              <th>Per server</th>
              {list.map((r) => (
                <th key={r.id}>DGX {r.spec.model}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {metrics.map(([label, render]) => (
              <tr key={label}>
                <th>{label}</th>
                {list.map((r) => (
                  <td key={r.id}>{render(r)}</td>
                ))}
              </tr>
            ))}
            <tr>
              <th>Evidence</th>
              {list.map((r) => (
                <td key={r.id}>
                  <a href={r.html} target="_blank" rel="noreferrer">
                    Guide <ExternalLink />
                  </a>
                </td>
              ))}
            </tr>
            <tr>
              <th>Loaded rack · USD</th>
              {list.map((r) => (
                <td key={r.id}>
                  <input
                    aria-label={r.spec.model + " rack price"}
                    type="number"
                    min="0"
                    placeholder="Skip"
                    value={prices[r.id] ?? ""}
                    onChange={(e) => {
                      const next = { ...prices };
                      if (e.target.value === "") delete next[r.id];
                      else next[r.id] = Number(e.target.value);
                      setPrices(next);
                    }}
                  />
                </td>
              ))}
            </tr>
          </tbody>
        </table>
      </div>
      <div className="quote">
        <label>
          Servers per rack
          <input
            type="number"
            min="1"
            max="42"
            value={count}
            onChange={(e) => {
              setCount(e.target.value);
              setPrices({});
            }}
          />
        </label>
        <p>
          Enter one or more fully loaded rack prices. Changing density clears
          prices. Applying uses air cooling in a planning envelope of 42U.
          Support model follows the project configuration.
        </p>
        <button
          className="primary"
          disabled={!valid}
          onClick={() => apply(prices, +count)}
        >
          <Database />
          Apply & optimize
        </button>
      </div>
      <details>
        <summary>PDF evidence and revision fingerprints</summary>
        {list.map((r) => (
          <article key={r.id}>
            <h3>
              {r.id} · Retrieved {r.retrieved}
            </h3>
            {Object.entries({
              Hardware: r.hardware_page,
              Mechanical: r.mechanical_page,
              Power: r.power_page,
            }).map(([name, page]) => (
              <a
                key={name}
                href={r.pdf + "#page=" + page}
                target="_blank"
                rel="noreferrer"
              >
                {name} p. {page}{" "}
              </a>
            ))}
            <p>Record SHA-256 · {r.record_sha256}</p>
          </article>
        ))}
      </details>
      <details>
        <summary>US reference equipment and cost sources</summary>
        {Object.entries(support_sources).map(([key, s]) => (
          <article key={key}>
            <a target="_blank" rel="noreferrer" href={s.url}>
              {s.name} ↗
            </a>
            <p>{s.rating}</p>
          </article>
        ))}
      </details>
      <details>
        <summary>Synthetic fixtures and reference components</summary>
        <pre>{JSON.stringify(fixtures, null, 2)}</pre>
      </details>
    </div>
  );
}
