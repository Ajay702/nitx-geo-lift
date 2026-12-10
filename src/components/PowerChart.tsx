interface Props {
  grid: number[]
  curve: number[]
  mde: number | null
  maxLift?: number
}

const W = 460
const H = 250
const PAD = { l: 44, r: 12, t: 12, b: 34 }

export function PowerChart({ grid, curve, mde, maxLift = 0.1 }: Props) {
  const idx = grid.findIndex((g) => g > maxLift + 1e-9)
  const g = grid.slice(0, idx < 0 ? grid.length : idx)
  const c = curve.slice(0, g.length)
  const x = (v: number) => PAD.l + ((W - PAD.l - PAD.r) * v) / maxLift
  const y = (p: number) => PAD.t + (H - PAD.t - PAD.b) * (1 - p)
  const d = g.map((v, i) => `${i ? 'L' : 'M'}${x(v).toFixed(1)},${y(c[i]).toFixed(1)}`).join('')
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Power by true lift">
      {[0, 0.25, 0.5, 0.75, 1].map((p) => (
        <g key={p}>
          <line x1={PAD.l} x2={W - PAD.r} y1={y(p)} y2={y(p)} stroke="var(--color-line)" />
          <text x={PAD.l - 8} y={y(p) + 4} fontSize="11" textAnchor="end" fill="var(--color-muted)">
            {p * 100}%
          </text>
        </g>
      ))}
      {[0, 0.02, 0.04, 0.06, 0.08, 0.1].map((v) => (
        <text key={v} x={x(v)} y={H - 16} fontSize="11" textAnchor="middle" fill="var(--color-muted)">
          {Math.round(v * 100)}%
        </text>
      ))}
      <text x={(PAD.l + W - PAD.r) / 2} y={H - 1} fontSize="11" textAnchor="middle" fill="var(--color-muted)">
        True lift in orders
      </text>
      <line x1={PAD.l} x2={W - PAD.r} y1={y(0.8)} y2={y(0.8)} stroke="var(--color-muted)" strokeDasharray="3 3" />
      <text x={W - PAD.r} y={y(0.8) - 5} fontSize="11" textAnchor="end" fill="var(--color-muted)">
        80% power
      </text>
      {mde !== null && mde <= maxLift && (
        <>
          <line x1={x(mde)} x2={x(mde)} y1={y(0)} y2={y(0.8)} stroke="var(--color-accent)" strokeDasharray="3 3" />
          <circle cx={x(mde)} cy={y(0.8)} r={4} fill="var(--color-accent)" />
        </>
      )}
      <path d={d} fill="none" stroke="var(--color-ink)" strokeWidth={1.8} />
    </svg>
  )
}
