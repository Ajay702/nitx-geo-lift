// Typed views of the JSON the Python engine writes (python3 -m lift demo / eval).
import demoJson from './data/demo.json'
import evalJson from './data/eval.json'

export type Method = 'naive' | 'did' | 'scm' | 'ascm'

export interface MethodResult {
  lift: number
  lo: number
  hi: number
  p: number
  incremental: number
  incremental_lo: number
  incremental_hi: number
  counterfactual: number
}

export interface Readout {
  treated: string[]
  start: string
  end: string
  days: number
  fit_len: number
  placebo_groups: number
  observed: number
  methods: Record<Method, MethodResult>
  pre_fit_mape: number
  weights: { region: string; region_ar: string; weight: number }[]
  series: {
    dates: string[]
    observed: number[]
    counterfactual: number[]
    naive_baseline: number
    launch_index: number
    band: [number, number][]
  }
}

export interface Demo {
  scenario: {
    brand: { en: string; ar: string }
    placements: string
    treated: string[]
    start: string
    days: number
    spend_sar: number
    true_lift: number
    impressions: number
    screens: number
  }
  truth: { lift: number; incremental_orders: number; incremental_sales: number }
  plan: {
    treated: string[]
    lengths: number[]
    unit: string
    grid: number[]
    per_length: Record<string, { mde: number | null; curve: number[]; aa_errors: number[] }>
    table: { sizes: number[]; lengths: number[]; mde: (number | null)[][] }
  }
  readout: Readout
  readout_sales: Readout
}

export interface Cell {
  n: number
  bias: number
  rmse: number
  coverage: number
  coverage_ci: [number, number]
  reject: number
  reject_ci: [number, number]
  width: number
}

export interface Miss {
  start: string
  k: number
  true_lift: number
  estimate: number
  lo: number
  hi: number
  p: number
  kind: string
  ramadan: boolean
}

export interface PanelEval {
  label: string
  campaign_length: number
  unit: string
  treated_sizes: [number, number]
  metrics: Record<Method, Record<string, Cell> & { pooled_rmse: number }>
  rmse_ratios: Record<string, [number, number, number]>
  planner: {
    sets: number
    sets_with_mde: number
    trials: number
    observed_power: number
    observed_power_ci: [number, number]
    median_mde: number | null
  }
  criteria: {
    a_false_positive: { value: number; ci: [number, number]; pass: boolean }
    b_coverage: { value: number[]; pass: boolean }
    c_rmse: { vs_did: [number, number, number]; vs_naive: [number, number, number]; pass: boolean }
    d_planner: { value: number; ci: [number, number]; pass: boolean }
  }
  misses: Miss[]
  ramadan_draws: number
  ramadan_rmse: Record<Method, number>
}

export interface Eval {
  config: { sims_per_panel: number; lifts: number[]; alpha: number; placebo_groups: number; quick: boolean }
  panels: Record<string, PanelEval>
  seconds: number
}

export const demo = demoJson as unknown as Demo
export const evaluation = evalJson as unknown as Eval

export const METHOD_LABEL: Record<Method, string> = {
  naive: 'Before/after (naive)',
  did: 'Difference-in-differences',
  scm: 'Synthetic control',
  ascm: 'Augmented synthetic control',
}
