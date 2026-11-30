/**
 * Plain-language layer for the simulation analysis page (for clinicians and judges).
 * Everything is computed from the stored run; nothing here changes the engine or its fingerprinted outputs.
 */
import type { SimulationRun } from '@workspace/api-client-react';
import { Scale, Lightbulb, FlaskConical } from 'lucide-react';
import { useI18n } from '@/lib/i18n';

type Cfg = Record<string, number | string | undefined>;
type Arm = { arm: string; normalized_flow_pct: number };
type Metric = { method: string; peak_deviation_pct: number };

const num = (x: unknown, d = 0) => (typeof x === 'number' && Number.isFinite(x) ? x : d);
const pct = (x: number) => `${Math.round(x)} %`;

/** What the 2x2 says, in one sentence per effect. */
export function PlainSummary({ run }: { run: SimulationRun }) {
  const { t } = useI18n();
  const arms = (run as unknown as { arms: Arm[] }).arms ?? [];
  const get = (a: string) => arms.find((x) => x.arm === a)?.normalized_flow_pct ?? NaN;
  const f0v1 = get('F0V1'), f1v0 = get('F1V0'), f1v1 = get('F1V1');
  if (![f0v1, f1v0, f1v1].every(Number.isFinite)) return null;
  const vesselLoss = 100 - f0v1, fluidLoss = 100 - f1v0;
  const bigger = vesselLoss >= fluidLoss ? t('ps.vessel') : t('ps.fluid');
  return (
    <section className="border rounded-sm bg-primary/5 border-primary/30 p-4 rise" data-testid="plain-summary">
      <h2 className="flex items-center gap-2 font-bold"><Lightbulb className="h-4 w-4 text-primary" />{t('ps.title')}</h2>
      <ul className="mt-2 space-y-1.5 text-sm leading-relaxed">
        <li>{t('ps.vesselLine', { v: pct(f0v1) })}</li>
        <li>{t('ps.fluidLine', { v: pct(f1v0) })}</li>
        <li>{t('ps.bothLine', { v: pct(f1v1) })}</li>
        <li className="font-semibold">{t('ps.bigger', { which: bigger })}</li>
      </ul>
      <p className="mt-3 text-xs text-muted-foreground">{t('ps.why')}</p>
    </section>
  );
}

/**
 * Fair check of the valve comparison: the stored table gives each topology its own wait (defaults: equalized 5 s,
 * pressure-controlled 0 s). Under the same exponential model, giving the pressure-controlled topology the SAME wait
 * yields offset·exp(−wait/τ_regulated). Shown next to the table so the advantage is not over-read.
 */
export function FairComparison({ run }: { run: SimulationRun }) {
  const { t } = useI18n();
  const c = (run as unknown as { config: Cfg }).config ?? {};
  const metrics = (run as unknown as { metrics: Metric[] }).metrics ?? [];
  const offset = Math.abs(num(c.offset_pct, 25));
  const wEq = num(c.equalization_s, 5), wReg = num(c.regulated_wait_s, 0);
  const tauReg = Math.max(num(c.regulated_tau_s, 2), 1e-6), tauEq = Math.max(num(c.equalized_tau_s, 2), 1e-6);
  const eq = metrics.find((m) => m.method === 'equalized')?.peak_deviation_pct;
  const reg = metrics.find((m) => m.method === 'pressure_controlled')?.peak_deviation_pct;
  if (eq === undefined || reg === undefined) return null;
  const regMatched = offset * Math.exp(-wEq / tauReg);
  const sameModel = Math.abs(tauReg - tauEq) < 1e-9;
  return (
    <section className="border rounded-sm bg-[#e8b04a]/10 border-[#e8b04a]/50 p-4 rise" data-testid="fair-comparison">
      <h2 className="flex items-center gap-2 font-bold"><Scale className="h-4 w-4 text-[#b7791f]" />{t('fc.title')}</h2>
      <p className="mt-2 text-sm leading-relaxed">
        {t('fc.table', { eq: eq.toFixed(1), wEq: wEq.toFixed(1), reg: reg.toFixed(1), wReg: wReg.toFixed(1) })}
      </p>
      <p className="mt-1 text-sm leading-relaxed font-semibold" data-testid="fair-matched">
        {t('fc.matched', { w: wEq.toFixed(1), reg: regMatched.toFixed(1) })}
      </p>
      <p className="mt-2 text-xs text-muted-foreground">{sameModel ? t('fc.sameModel') : t('fc.diffModel')}</p>
      <p className="mt-1 text-xs text-muted-foreground">{t('fc.test')}</p>
    </section>
  );
}

/** One-line reminder above the 2x2 that the injury is an input, not a measurement. */
export function AssumedInjuryNote({ run }: { run: SimulationRun }) {
  const { t } = useI18n();
  const c = (run as unknown as { config: Cfg }).config ?? {};
  return (
    <div className="flex gap-2 items-start text-xs border border-dashed rounded-sm p-2.5 bg-card" data-testid="assumed-injury">
      <FlaskConical className="h-4 w-4 shrink-0 text-muted-foreground" />
      <span>{t('ai2.note', { narrow: num(c.narrowing_pct).toFixed(0), occl: num(c.occlusion_pct).toFixed(0), visc: num(c.altered_viscosity_ratio, 1).toFixed(2) })}</span>
    </div>
  );
}
