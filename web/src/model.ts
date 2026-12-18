export type Box = {
  id: string;
  kind: string;
  x: number;
  z: number;
  w: number;
  d: number;
  h: number;
  kw: number;
  usd: number | null;
  gpus?: number;
  heat_kw?: number;
  rotation: number;
  upstream: string[];
  downstream: string[];
};
export type Scene = {
  boxes: Box[];
  floors: Box[];
  edges: [string, string][];
  cable_m: number;
  reserve_start: number;
};
type Numbers = Record<string, number>;
export type Design = {
  commissioning?: import("./Handover").HandoverReport;
  power_flow: null | {
    iterations: number;
    loss_kw: number;
    loss_budget_kw: number;
    buses: {
      bus: string;
      parent: string;
      voltage_pu: number;
      current_a: number;
      loading_pct: number;
      loss_kw: number;
    }[];
  };
  schedule: null | {
    days: number;
    ready: string;
    slack_days: number;
    tasks: {
      task: string;
      start: string;
      finish: string;
      days: number;
      start_day: number;
      float_days: number;
      critical: boolean;
    }[];
  };
  support_basis: string;
  warnings: string[];
  other_it_kw: number;
  cost_range: { capex_low?: number; capex_high?: number; scope?: string };
  servers: number;
  rack_kw: number;
  gpu_memory_gb: number;
  server_record: { html: string } | null;
  id: string;
  profile: string;
  objectives: string[];
  gpus: number;
  halls: number;
  racks: number;
  peak_kw: number;
  it_kw: number;
  headroom_kw: number;
  pue: number;
  capex: number;
  opex: number;
  tco: number;
  npc: number;
  usd_gpu_hour: number;
  average_kw: number;
  annual_kwh: number;
  gpu_m2: number;
  electricity: number;
  plant: Record<string, Numbers>;
  thermal: Numbers;
  network: Numbers;
  space: Numbers;
  costs: Numbers;
  margins: Numbers;
  price_sensitivity: Numbers;
};
export type Result = {
  audit?: {
    passed: boolean;
    checks: {
      field: string;
      expected: string;
      observed: string;
      pass: boolean;
    }[];
  };
  designs: Design[];
  selected: string;
  scene: Scene;
  inputs: Record<string, string | number>;
  hash: string;
  status: string;
  checked: number;
  limits: Record<string, string[]>;
  runtime_ms: number;
  rejected: { profile: string; violations: string[] }[];
  frontier: number[][];
  impact?: {
    affected: string[];
    failure: string;
    warning: string;
    lost_gpus: number;
    remaining_gpus: number;
  };
};
export const num = (v: number) =>
  v.toLocaleString("en-US", { maximumFractionDigits: 2 });
export const money = (v: number) => "$" + num(v / 1e6) + "M";
