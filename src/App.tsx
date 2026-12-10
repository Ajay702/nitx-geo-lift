import { useMemo, useState, type ReactNode } from 'react'
import { ArrowUpRight, Check, X } from 'lucide-react'
import { LiftChart } from '@/components/LiftChart'
import { PowerChart } from '@/components/PowerChart'
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs'
import { demo, evaluation, METHOD_LABEL, type Method } from '@/data'
import { cn, int, pct, spct } from '@/lib/utils'

const EVIDENCE = 'https://www.exchangewire.com/blog/2026/04/16/measurement-biggest-barrier-to-dooh-investment-azerion-finds-its-partly-a-perception-problem/'

function Section({ id, step, title, lead, children }: { id: string; step: string; title: string; lead?: ReactNode; children: ReactNode }) {
  return (
    <section id={id} className="border-t border-line py-14">
      <p className="mb-2 text-[14px] text-muted">{step}</p>
      <h2 className="text-[26px] font-semibold leading-tight tracking-[-0.01em]">{title}</h2>
      {lead && <p className="mt-2 max-w-[760px] text-[16px] leading-relaxed text-muted">{lead}</p>}
      <div className="mt-8">{children}</div>
    </section>
  )
}

function Stat({ label, value, sub, strong }: { label: string; value: string; sub?: ReactNode; strong?: boolean }) {
  return (
    <div>
      <div className="text-[14px] text-muted">{label}</div>
      <div className={cn('tabular mt-0.5 text-[24px] font-semibold', strong && 'text-accent')}>{value}</div>
      {sub && <div className="tabular mt-0.5 text-[14px] text-muted">{sub}</div>}
    </div>
  )
}

function Hero() {
  const s = demo.scenario
  return (
    <header className="pb-14 pt-16">
      <p className="text-[14px] text-muted">Unofficial demo for Nitx · geo-incrementality for screen campaigns</p>
      <h1 className="mt-3 max-w-[900px] text-[40px] font-semibold leading-[1.15] tracking-[-0.02em]">
        Did the screens drive orders? A lift engine that answers it per campaign.
      </h1>
      <p className="mt-5 max-w-[760px] text-[18px] leading-relaxed text-muted">
        A brand spends {int(s.spend_sar)} SAR on two weeks of screens and gets impressions and reach back. This engine
        compares the screen districts with a synthetic control built from other districts and reports the extra orders the
        screens caused, with an honest 90% interval. It uses district-level order totals only, no user tracking.
      </p>
      <div className="mt-8 flex flex-wrap items-center gap-x-8 gap-y-2 text-[15px]">
        <a href="#problem">See it on a campaign</a>
        <a href="#plan">Plan before launch</a>
        <a href="#readout">Bilingual readout</a>
        <a href="#evidence">How it was tested</a>
      </div>
    </header>
  )
}

function Problem() {
  const r = demo.readout
  const s = demo.scenario
  const [mode, setMode] = useState<'naive' | 'ascm'>('naive')
  const L = r.series.launch_index
  const naiveBase = useMemo(
    () => r.series.dates.map((_, i) => (i >= L - s.days ? r.series.naive_baseline : null)),
    [r, L, s.days],
  )
  const m = r.methods[mode]
  return (
    <Section
      id="problem"
      step="1 · The problem"
      title="A before/after comparison credits the screens with the calendar"
      lead={
        <>
          Example: restaurant and mall screens in 6 north Riyadh districts, {s.days} days from 29 March 2026, right after Eid al-Fitr. The data is a labelled
          synthetic panel with a true lift of {pct(s.true_lift, 0)} injected, so we know the right answer. Only 14% of DOOH
          buyers measure incrementality today (<a href={EVIDENCE}>ExchangeWire, April 2026</a>).
        </>
      }
    >
      <div className="grid grid-cols-[1fr_300px] gap-10">
        <div>
          <Tabs value={mode} onValueChange={(v) => setMode(v as 'naive' | 'ascm')}>
            <TabsList>
              <TabsTrigger value="naive">Before: compare with the previous 14 days</TabsTrigger>
              <TabsTrigger value="ascm">After: synthetic control</TabsTrigger>
            </TabsList>
          </Tabs>
          <div className="mt-4 rounded-lg border border-line bg-white p-4">
            <LiftChart
              dates={r.series.dates}
              observed={r.series.observed}
              baseline={mode === 'naive' ? naiveBase : r.series.counterfactual}
              band={r.series.band}
              launch={L}
              mode={mode}
            />
            <div className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-[14px] text-muted">
              <span className="flex items-center gap-2">
                <i className="inline-block h-0 w-5 border-t-2 border-ink" /> Orders in the 6 screen districts
              </span>
              <span className="flex items-center gap-2">
                <i className={cn('inline-block h-0 w-5 border-t-2 border-dashed', mode === 'naive' ? 'border-stone-500' : 'border-accent')} />
                {mode === 'naive' ? 'Average of the 14 days before (includes Eid)' : 'Synthetic control: expected without screens'}
              </span>
            </div>
          </div>
        </div>
        <div className="flex flex-col gap-6 pt-12">
          <Stat
            label={mode === 'naive' ? 'Lift a before/after comparison reports' : 'Lift the engine reports'}
            value={spct(m.lift)}
            sub={mode === 'ascm' ? <>90% interval {spct(m.lo)} to {spct(m.hi)}</> : 'No usable interval: it compares with a holiday'}
            strong={mode === 'ascm'}
          />
          <Stat
            label="Incremental orders claimed"
            value={int(m.incremental)}
            sub={mode === 'ascm' ? <>{int(m.incremental_lo)} to {int(m.incremental_hi)}</> : undefined}
          />
          <div className="border-t border-line pt-5">
            <Stat label="True injected lift" value={spct(demo.truth.lift)} sub={<>{int(demo.truth.incremental_orders)} extra orders</>} />
          </div>
        </div>
      </div>
    </Section>
  )
}

function Plan() {
  const p = demo.plan
  const [n, setN] = useState(6)
  const [len, setLen] = useState(14)
  const mine = p.per_length[String(len)]
  const mde = p.table.mde[p.table.sizes.indexOf(n)][p.table.lengths.indexOf(len)]
  return (
    <Section
      id="plan"
      step="2 · Before launch"
      title="Sales can quote how many districts and days a campaign needs"
      lead="The planner replays fake campaigns across the past 16 weeks, fits them exactly as the readout would, and finds the smallest lift detected 80% of the time at a 10% false-alarm rate."
    >
      <p className="mb-6 text-[20px] font-medium">
        With {n} Riyadh districts for {len} days you can detect{' '}
        <span className="text-accent">{mde !== null ? `+${(mde * 100).toFixed(1)}%` : 'no lift under 40%'}</span> orders with 80% power.
      </p>
      <div className="grid grid-cols-[1fr_1fr] gap-10">
        <div>
          <h3 className="mb-3 text-[15px] font-medium">Minimum detectable lift, any districts in the panel</h3>
          <table className="tabular w-full border-collapse text-[15px]">
            <thead>
              <tr className="text-left text-[12px] uppercase tracking-wide text-muted">
                <th className="py-2 font-medium">Districts</th>
                {p.table.lengths.map((l) => (
                  <th key={l} className="py-2 text-right font-medium">
                    {l} days
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {p.table.sizes.map((sz, i) => (
                <tr key={sz} className="border-t border-line">
                  <td className="py-2 text-muted">{sz}</td>
                  {p.table.lengths.map((l, j) => {
                    const v = p.table.mde[i][j]
                    const on = sz === n && l === len
                    return (
                      <td key={l} className="py-1 text-right">
                        <button
                          onClick={() => {
                            setN(sz)
                            setLen(l)
                          }}
                          className={cn(
                            'cursor-pointer rounded-md px-2.5 py-1 transition-colors hover:bg-soft',
                            on && 'bg-accent text-white hover:bg-accent',
                          )}
                        >
                          {v !== null ? `${(v * 100).toFixed(1)}%` : '>40%'}
                        </button>
                      </td>
                    )
                  })}
                </tr>
              ))}
            </tbody>
          </table>
          <p className="mt-3 text-[14px] text-muted">Click a cell to change the sentence above. Each cell averages random district groups of that size.</p>
        </div>
        <div>
          <h3 className="mb-3 text-[15px] font-medium">
            The brand's own six districts at {len} days
          </h3>
          <div className="rounded-lg border border-line bg-white p-3">
            <PowerChart grid={p.grid} curve={mine.curve} mde={mine.mde} />
          </div>
          <p className="mt-3 text-[14px] text-muted">
            {p.treated.join(', ')}: minimum detectable lift {mine.mde !== null ? `+${(mine.mde * 100).toFixed(1)}%` : 'over 40%'}.
          </p>
        </div>
      </div>
    </Section>
  )
}

function ReadoutPreview() {
  const [lang, setLang] = useState<'en' | 'ar'>('en')
  const src = `${import.meta.env.BASE_URL}reports/readout_${lang}.html`
  return (
    <Section
      id="readout"
      step="3 · After the campaign"
      title="The advertiser gets one page, in English and Arabic"
      lead="Generated by python3 -m lift readout: incremental orders and sales, cost per incremental order, the observed line against the synthetic control, and how well the control fitted before launch."
    >
      <div className="mb-4 flex items-center justify-between">
        <Tabs value={lang} onValueChange={(v) => setLang(v as 'en' | 'ar')}>
          <TabsList>
            <TabsTrigger value="en">English</TabsTrigger>
            <TabsTrigger value="ar">العربية</TabsTrigger>
          </TabsList>
        </Tabs>
        <a href={src} target="_blank" rel="noreferrer" className="flex items-center gap-1 text-[15px]">
          Open the page <ArrowUpRight className="size-4" />
        </a>
      </div>
      <div className="overflow-hidden rounded-lg border border-line bg-white">
        <iframe key={lang} title="Campaign readout" src={src} className="block h-[540px] w-full" />
      </div>
    </Section>
  )
}

const PANEL_TABS: { key: string; label: string }[] = [
  { key: 'riyadh', label: 'Riyadh districts, daily' },
  { key: 'riyadh_footprint', label: 'Riyadh, screen footprint' },
  { key: 'meridian', label: 'Google Meridian geos, weekly' },
]

function Criterion({ ok, label, value }: { ok: boolean; label: string; value: ReactNode }) {
  return (
    <li className="flex items-start gap-3 py-2.5">
      <span className={cn('mt-0.5 flex size-5 shrink-0 items-center justify-center rounded-full border', ok ? 'border-accent text-accent' : 'border-stone-400 text-stone-500')}>
        {ok ? <Check className="size-3" strokeWidth={3} /> : <X className="size-3" strokeWidth={3} />}
      </span>
      <span className="text-[15px]">
        <span className="font-medium">{label}</span> <span className="tabular text-muted">{value}</span>
      </span>
    </li>
  )
}

function Evidence() {
  const [key, setKey] = useState('riyadh')
  const P = evaluation.panels[key]
  if (!P) return null
  const total = Object.keys(evaluation.panels).length * evaluation.config.sims_per_panel
  const methods: Method[] = ['naive', 'did', 'scm', 'ascm']
  const cr = P.criteria
  return (
    <Section
      id="evidence"
      step="4 · Does it hold up?"
      title={`Tested on ${int(total)} simulated campaigns where the true lift is known`}
      lead={`Each run picks a random window and ${P.treated_sizes[0]} to ${P.treated_sizes[1]} treated regions, injects a lift of 0, 2, 5 or 10%, and checks every method against the truth. Intervals come from ${evaluation.config.placebo_groups} placebo groups per campaign.`}
    >
      <Tabs value={key} onValueChange={setKey}>
        <TabsList>
          {PANEL_TABS.filter((t) => evaluation.panels[t.key]).map((t) => (
            <TabsTrigger key={t.key} value={t.key}>
              {t.label}
            </TabsTrigger>
          ))}
        </TabsList>
      </Tabs>
      <p className="mt-3 text-[14px] text-muted">
        {P.label}. {P.campaign_length}-{P.unit.replace(/s$/, '')} campaigns, {evaluation.config.sims_per_panel} runs.
      </p>
      <div className="mt-5 grid grid-cols-[1.45fr_1fr] gap-10">
        <table className="tabular w-full border-collapse text-[15px]">
          <thead>
            <tr className="text-left text-[12px] uppercase tracking-wide text-muted">
              <th className="py-2 font-medium">Method</th>
              <th className="py-2 text-right font-medium">Error (RMSE)</th>
              <th className="py-2 text-right font-medium">Coverage</th>
              <th className="py-2 text-right font-medium">False alarms</th>
              <th className="py-2 text-right font-medium">Power at +5%</th>
            </tr>
          </thead>
          <tbody>
            {methods.map((m) => {
              const mm = P.metrics[m]
              return (
                <tr key={m} className={cn('border-t border-line', m === 'ascm' && 'font-medium')}>
                  <td className="py-2.5">{METHOD_LABEL[m]}</td>
                  <td className="py-2.5 text-right">{(mm.pooled_rmse * 100).toFixed(2)} pp</td>
                  <td className="py-2.5 text-right">{pct(mm['0.05'].coverage, 0)}</td>
                  <td className="py-2.5 text-right">{pct(mm['0.0'].reject, 1)}</td>
                  <td className="py-2.5 text-right">{pct(mm['0.05'].reject, 0)}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
        <ul className="-mt-2 divide-y divide-line">
          <Criterion ok={cr.a_false_positive.pass} label="False alarms at 0% lift ≤ 10%:" value={`${pct(cr.a_false_positive.value)} (95% CI ${pct(cr.a_false_positive.ci[0])}–${pct(cr.a_false_positive.ci[1])})`} />
          <Criterion ok={cr.b_coverage.pass} label="90% interval covers the truth 85–95%:" value={pct(cr.b_coverage.value[2])} />
          <Criterion
            ok={cr.c_rmse.vs_naive[0] <= 0.7}
            label="Error vs before/after:"
            value={`${Math.round((1 - cr.c_rmse.vs_naive[0]) * 100)}% lower (target 30%)`}
          />
          <Criterion
            ok={cr.c_rmse.vs_did[0] <= 0.7}
            label="Error vs difference-in-differences:"
            value={`${Math.round((1 - cr.c_rmse.vs_did[0]) * 100)}% lower (95% CI ${Math.round((1 - cr.c_rmse.vs_did[2]) * 100)} to ${Math.round((1 - cr.c_rmse.vs_did[1]) * 100)}%, target 30%)`}
          />
          <Criterion
            ok={cr.d_planner.pass}
            label="Planner's MDE detected on held-out windows:"
            value={`${pct(cr.d_planner.value, 0)} of the time (target 70–90%)`}
          />
        </ul>
      </div>
      {P.ramadan_draws > 0 && (
        <p className="mt-5 text-[15px] text-muted">
          In the {P.ramadan_draws} runs whose window touches Ramadan or Eid, the error is{' '}
          <span className="tabular text-ink">{(P.ramadan_rmse.naive * 100).toFixed(1)} pp</span> for before/after,{' '}
          <span className="tabular text-ink">{(P.ramadan_rmse.did * 100).toFixed(1)} pp</span> for difference-in-differences and{' '}
          <span className="tabular text-ink">{(P.ramadan_rmse.ascm * 100).toFixed(1)} pp</span> for the augmented synthetic control.
        </p>
      )}
      <Misses panel={key} />
    </Section>
  )
}

function Misses({ panel }: { panel: string }) {
  const P = evaluation.panels[panel]
  const rows = P.misses.filter((m, i, a) => a.findIndex((x) => x.start === m.start && x.k === m.k) === i).slice(0, 3)
  return (
    <div className="mt-8 rounded-lg border border-line bg-white p-5">
      <h3 className="text-[15px] font-medium">Where it misses</h3>
      <p className="mt-1 text-[14px] text-muted">
        The largest augmented-synthetic-control errors in this panel. Misses cluster in windows where the treated group moves
        in a way no mix of other regions can copy.
      </p>
      <table className="tabular mt-3 w-full border-collapse text-[14px]">
        <thead>
          <tr className="text-left text-[12px] uppercase tracking-wide text-muted">
            <th className="py-1.5 font-medium">Campaign start</th>
            <th className="py-1.5 font-medium">Regions</th>
            <th className="py-1.5 text-right font-medium">True lift</th>
            <th className="py-1.5 text-right font-medium">Estimate</th>
            <th className="py-1.5 text-right font-medium">90% interval</th>
            <th className="py-1.5 pl-6 font-medium">What happened</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={`${m.start}-${m.true_lift}`} className="border-t border-line">
              <td className="py-1.5">{m.start}</td>
              <td className="py-1.5">{m.k}</td>
              <td className="py-1.5 text-right">{spct(m.true_lift, 0)}</td>
              <td className="py-1.5 text-right">{spct(m.estimate)}</td>
              <td className="py-1.5 text-right">
                {spct(m.lo)} to {spct(m.hi)}
              </td>
              <td className="py-1.5 pl-6 text-muted">
                {m.kind}
                {m.ramadan ? ', window touches Ramadan or Eid' : ''}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function PlugIn() {
  return (
    <Section id="limits" step="5 · Fit and limits" title="How it would plug in, and what it cannot do">
      <div className="grid grid-cols-2 gap-12 text-[15px] leading-relaxed">
        <div>
          <h3 className="mb-3 font-medium">How it would plug in</h3>
          <ol className="list-decimal space-y-2 pl-5">
            <li>Input: daily orders or sales per district or city, from the advertiser or a delivery-app partner. A CSV with region, date, orders is enough.</li>
            <li>The campaign planner calls <code className="font-mono text-[14px]">plan</code> with the screen districts to quote a minimum detectable lift next to impressions and cost.</li>
            <li>When the flight ends, <code className="font-mono text-[14px]">readout</code> writes the English and Arabic page for the advertiser's report.</li>
          </ol>
        </div>
        <div>
          <h3 className="mb-3 font-medium">Honest limits</h3>
          <ul className="list-disc space-y-2 pl-5">
            <li>Needs at least about 15 untreated regions with 16+ weeks of history; on very noisy weekly data (the Meridian panel) it only matches DiD.</li>
            <li>It measures the total effect of everything that changed in the screen districts, so a store opening or app promo in the same districts during the flight would be counted as lift.</li>
            <li>Spillover into control districts (people who saw a screen and ordered at home elsewhere) biases the lift down.</li>
            <li>The Riyadh panel is synthetic. Real order data would need a fresh evaluation before quoting numbers to clients.</li>
          </ul>
        </div>
      </div>
    </Section>
  )
}

export default function App() {
  return (
    <div className="mx-auto max-w-[1100px] px-8">
      <Hero />
      <Problem />
      <Plan />
      <ReadoutPreview />
      <Evidence />
      <PlugIn />
      <footer className="border-t border-line py-8 text-[14px] text-muted">
        Unofficial demo built from public information; not affiliated with Nitx. Data: Google Meridian simulated geo data
        (Apache-2.0) and a synthetic Riyadh panel generated by this repository. Brand names in the example are invented.
      </footer>
    </div>
  )
}
