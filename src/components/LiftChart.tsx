import { motion } from 'motion/react'
import { int } from '@/lib/utils'

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']

interface Props {
  dates: string[]
  observed: number[]
  baseline: (number | null)[] // counterfactual per date; null where the method draws nothing
  band?: [number, number][] // campaign period only
  launch: number
  mode: 'naive' | 'ascm'
}

const W = 720
const H = 300
const PAD = { l: 52, r: 12, t: 14, b: 28 }

export function LiftChart({ dates, observed, baseline, band, launch, mode }: Props) {
  const n = observed.length
  const all = [...observed, ...baseline.filter((v): v is number => v !== null), ...(band ?? []).flat()]
  let lo = Math.min(...all)
  let hi = Math.max(...all)
  const pad = (hi - lo) * 0.08
  lo -= pad
  hi += pad
  const x = (i: number) => PAD.l + ((W - PAD.l - PAD.r) * i) / (n - 1)
  const y = (v: number) => PAD.t + (H - PAD.t - PAD.b) * (1 - (v - lo) / (hi - lo))
  const path = (vals: (number | null)[]) => {
    let out = ''
    let pen = false
    vals.forEach((v, i) => {
      if (v === null) {
        pen = false
        return
      }
      out += `${pen ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`
      pen = true
    })
    return out
  }
  const ticks: number[] = []
  const step = 250
  for (let v = Math.ceil(lo / step) * step; v < hi; v += step) ticks.push(v)

  // In the campaign window, shade the gap between observed and the baseline: that area is the claimed lift.
  const gap =
    observed
      .slice(launch)
      .map((v, i) => `${i ? 'L' : 'M'}${x(launch + i).toFixed(1)},${y(v).toFixed(1)}`)
      .join('') +
    baseline
      .slice(launch)
      .map((v, i) => [launch + i, v] as const)
      .reverse()
      .map(([i, v]) => `L${x(i).toFixed(1)},${y(v ?? 0).toFixed(1)}`)
      .join('') +
    'Z'
  const bandPath = band
    ? band.map(([, h], i) => `${i ? 'L' : 'M'}${x(launch + i).toFixed(1)},${y(h).toFixed(1)}`).join('') +
      band
        .map(([l], i) => [launch + i, l] as const)
        .reverse()
        .map(([i, l]) => `L${x(i).toFixed(1)},${y(l).toFixed(1)}`)
        .join('') +
      'Z'
    : ''

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Daily orders in the screen districts">
      <rect x={x(launch)} y={PAD.t} width={x(n - 1) - x(launch)} height={H - PAD.t - PAD.b} fill="var(--color-soft)" />
      <text x={x(launch) + 6} y={PAD.t + 14} fontSize="12" fill="var(--color-muted)">
        Campaign
      </text>
      {ticks.map((v) => (
        <g key={v}>
          <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} stroke="var(--color-line)" />
          <text x={PAD.l - 8} y={y(v) + 4} fontSize="11" textAnchor="end" fill="var(--color-muted)" className="tabular">
            {int(v)}
          </text>
        </g>
      ))}
      {dates.map((d, i) =>
        i % 14 === 0 || i === launch ? (
          <text key={d} x={x(i)} y={H - 8} fontSize="11" textAnchor="middle" fill="var(--color-muted)">
            {Number(d.slice(8))} {MONTHS[Number(d.slice(5, 7)) - 1]}
          </text>
        ) : null,
      )}
      <motion.path key={`gap-${mode}`} d={gap} fill={mode === 'naive' ? '#78716c' : 'var(--color-accent)'} fillOpacity={0.14} initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ duration: 0.4 }} />
      {band && mode === 'ascm' && <path d={bandPath} fill="var(--color-accent)" fillOpacity={0.12} />}
      <motion.path
        key={mode}
        d={path(baseline)}
        fill="none"
        stroke={mode === 'naive' ? '#78716c' : 'var(--color-accent)'}
        strokeWidth={1.8}
        strokeDasharray="5 3"
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.35 }}
      />
      <path d={path(observed)} fill="none" stroke="var(--color-ink)" strokeWidth={1.7} />
    </svg>
  )
}
