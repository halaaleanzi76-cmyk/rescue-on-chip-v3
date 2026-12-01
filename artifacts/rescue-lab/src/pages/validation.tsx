import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { CheckCircle2, XCircle, MinusCircle, Loader2, RefreshCw, Download } from 'lucide-react';
import { usePageTitle } from '@/components/shell';
import { useI18n, trd } from '@/lib/i18n';
import { apiJson } from '@/lib/auth';
import { PageHeader, Card } from '@/components/page-parts';
import { cn } from '@/lib/utils';

export type SuiteRow = { category: 'A' | 'S' | 'R'; group: string; check: string; metric: string; value: number; tolerance: number; pass: boolean; detail?: Record<string, unknown> };
export type Suite = {
  suite_version: string; generated_at_utc: string; engine_versions: Record<string, string>;
  verdicts: Record<string, { status: string; passed?: number; total?: number; statement?: string }> & {
    B_independent_empirical_validation?: Empirical; R_regression_previous_build?: Regression };
  results: SuiteRow[];
  cache?: { fingerprint: string; served_from_cache: boolean; executed_at_utc: string };
};
type Env = Record<string, string>;
export type Regression = { status: string; passed?: number; total?: number; baseline_environment: Env | null; current_environment: Env | null;
  environment_matches: boolean | null; environment_mismatches: string[] | null };
type BSystem = { rel_error: number; En: number };
export type BTest = {
  id: string; compared: string; n?: number; errors_rel: number[]; bias_rel?: number; max_abs_rel?: number;
  tolerance_rel?: number; tolerance_En?: number; verdict: string; verdict_rederived: string;
  pressure_mmHg?: number[]; temperature_C?: number; temperature_range_C?: number[]; radius_um?: number; systems?: Record<string, BSystem>;
};
export type BStudy = {
  id: string; name: string; citation: string; doi: string; protocol: string; verdict: string; consistent: boolean;
  inputs: Record<string, number>; tests: BTest[];
  failure_cause?: { fRe_square_duct: number | null; fRe_circle: number; reference_rectangular_series: { systems: Record<string, BSystem> } };
};
export type BPosthoc = { id: string; study: string; verdict: string; systems: Record<string, BSystem>; file: string; preregistered: boolean };
export type Empirical = {
  status: string; passed?: number; total?: number; statement?: string; studies?: BStudy[]; posthoc?: BPosthoc[];
  supporting_verification?: { passed: number; total: number; worst_rel_error: number };
  integrity?: { ok: boolean; checked: number; mismatched: string[]; unlisted: string[] }; verdicts_consistent_with_numbers?: boolean;
};
type T = ReturnType<typeof useI18n>['t'];

const pct = (x: number, signed = true) => `${signed ? (x >= 0 ? '+' : '−') : ''}${(Math.abs(x) * 100).toFixed(Math.abs(x) >= 0.1 ? 1 : 2)} %`;
const sysErr = (sy: Record<string, BSystem>) => Object.entries(sy).map(([k, v]) => `${k} ${pct(v.rel_error)} (En ${v.En.toFixed(2)})`).join(' · ');

function Verdict({ v }: { v: string }) {
  const { t } = useI18n();
  return v === 'PASS' ? <span className="text-[#087F8C] font-semibold">✓ {t('val.pass')}</span> : <span className="text-[#C2410C] font-semibold">✗ {t('val.fail')}</span>;
}

const testWhat = (t: T, x: BTest) => trd(`val.Bwhat.${x.id}`, x.compared, {
  n: x.n ?? '', T: x.temperature_C ?? '', r: x.radius_um?.toFixed(2) ?? '',
  p: (x.pressure_mmHg ?? []).map((v) => v.toFixed(0)).join(', '), a: x.temperature_range_C?.[0] ?? '', b: x.temperature_range_C?.[1] ?? '' });

function testTol(t: T, x: BTest) {
  if (x.tolerance_En != null) return t('val.Btol.En', { s: Object.keys(x.systems ?? {}).join(', ') });
  const u = pct(x.tolerance_rel ?? NaN, false);
  return x.id === 'S1-a' ? t('val.Btol.all', { u }) : x.max_abs_rel != null ? t('val.Btol.max', { u }) : t('val.Btol.one', { u });
}

function testErr(t: T, x: BTest) {
  if (x.systems) return sysErr(x.systems);
  if (x.max_abs_rel != null) return `${t('val.Berr.max', { m: pct(x.max_abs_rel, false) })} · ${t('val.Berr.bias', { b: pct(x.bias_rel ?? NaN) })}`;
  const list = x.errors_rel.map((e) => pct(e)).join(', ');
  return x.bias_rel != null && x.errors_rel.length > 1 ? `${list} · ${t('val.Berr.bias', { b: pct(x.bias_rel) })}` : list;
}

/** Category R: regression against the previous build, with both build environments side by side. */
export function RegressionSection({ r }: { r?: Regression }) {
  const { t } = useI18n();
  if (!r) return null;
  const env = (e: Env | null) => (e ? `Python ${e.python} · NumPy ${e.numpy} · SciPy ${e.scipy} · pandas ${e.pandas}${e.platform ? ` · ${e.platform}` : ''}` : '—');
  return (
    <Card title={t('val.Rtitle')}>
      <p className="text-sm text-[#10243A]" data-testid="text-regression-statement">{t('val.Rstatement')}</p>
      <p className={cn('mt-2 text-xs', r.environment_matches ? 'text-[#3B5268]' : 'font-semibold text-[#C2410C]')} data-testid="text-baseline-environment">
        {t('val.baselineEnv', { base: env(r.baseline_environment), now: env(r.current_environment) })}{' '}
        {r.environment_matches ? t('val.baselineEnvMatch') : t('val.baselineEnvMismatch', { k: (r.environment_mismatches ?? []).join(', ') })}
      </p>
    </Card>
  );
}

/** Category B: every number, tolerance and verdict comes from the API, which reads the evidence files. */
export function EmpiricalSection({ b }: { b?: Empirical }) {
  const { t } = useI18n();
  if (!b?.studies) return null;
  const v = b.supporting_verification;
  return (
    <Card title={t('val.Btitle')}>
      <p className="text-sm text-[#10243A] font-medium" data-testid="text-verdict-B">{t('val.Bsummary', { p: b.passed ?? 0, n: b.total ?? 0 })}</p>
      <p className="mt-1 text-xs text-[#3B5268]">{t('val.Bscope')}</p>
      <div className="mt-4 space-y-5">
        {b.studies.map((st) => {
          const fc = st.failure_cause;
          return (
            <div key={st.id} className={cn('rounded-xl border p-4', st.verdict === 'PASS' ? 'border-[#087F8C]/30' : 'border-[#C2410C]/30 bg-[#FFF7F4]')} data-testid={`study-${st.id}`}>
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-num text-xs font-semibold text-[#5B6F84]">{st.id}</span>
                <span className="text-sm font-semibold text-[#10243A]">{trd(`val.Bstudy.${st.id}`, st.name, { w: st.inputs.width_um ?? '', h: st.inputs.height_um ?? '' })}</span>
                <span className="ms-auto text-sm"><Verdict v={st.verdict} /></span>
              </div>
              <div className="mt-1 text-xs text-[#3B5268]" dir="ltr">{st.citation} · <a className="text-[#087F8C] hover:underline" href={`https://doi.org/${st.doi}`} target="_blank" rel="noreferrer">doi:{st.doi}</a></div>
              <div className="mt-0.5 text-[11px] text-muted-foreground">{t('val.Bprotocol', { p: st.protocol })}</div>
              {st.verdict === 'PASS' && (() => {
                const all = st.tests.flatMap((x) => x.errors_rel.map(Math.abs));
                const raw = (st.tests.find((x) => x.compared === 'raw_points')?.errors_rel ?? []).map(Math.abs);
                const u = Math.min(...st.tests.map((x) => x.tolerance_rel ?? Infinity));
                return (
                  <p className="mt-2 text-xs font-medium text-[#087F8C]" data-testid={`text-independent-${st.id}`}>
                    {t(raw.length ? 'val.BindependentRaw' : 'val.Bindependent', {
                      max: pct(Math.max(...all), false), lo: pct(Math.min(...raw), false), hi: pct(Math.max(...raw), false), u: pct(u, false) })}
                  </p>
                );
              })()}
              <div className="mt-3 overflow-x-auto">
                <table className="w-full text-xs min-w-[720px]">
                  <thead><tr className="text-muted-foreground border-b">
                    <th className="py-1.5 pe-3 text-start font-medium">{t('val.Bcol.test')}</th>
                    <th className="py-1.5 pe-3 text-start font-medium">{t('val.Bcol.what')}</th>
                    <th className="py-1.5 pe-3 text-start font-medium">{t('val.Bcol.tol')}</th>
                    <th className="py-1.5 pe-3 text-start font-medium">{t('val.Bcol.err')}</th>
                    <th className="py-1.5 text-start font-medium">{t('val.Bcol.verdict')}</th>
                  </tr></thead>
                  <tbody>
                    {st.tests.map((x) => (
                      <tr key={x.id} className="border-b border-dashed last:border-0 align-top">
                        <td className="py-1.5 pe-3 whitespace-nowrap"><span className="font-num" dir="ltr">{x.id}</span></td>
                        <td className="py-1.5 pe-3">{testWhat(t, x)}</td>
                        <td className="py-1.5 pe-3"><span className="font-num" dir="ltr">{testTol(t, x)}</span></td>
                        <td className="py-1.5 pe-3"><span className="font-num" dir="ltr">{testErr(t, x)}</span></td>
                        <td className="py-1.5 whitespace-nowrap"><Verdict v={x.verdict} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
              <p className="mt-1 text-[11px] text-muted-foreground">{t('val.Bnotation')}</p>
              {st.verdict !== 'PASS' && fc && (
                <p className="mt-3 text-xs text-[#10243A]" data-testid={`text-cause-${st.id}`}>{t('val.Bcause', {
                  sq: fc.fRe_square_duct?.toFixed(1) ?? '?', circ: fc.fRe_circle, ref: sysErr(fc.reference_rectangular_series.systems) })}</p>
              )}
            </div>
          );
        })}
      </div>
      {(b.posthoc ?? []).map((ph) => (
        <div key={ph.id} className="mt-5 rounded-xl border-2 border-dashed border-[#5B6F84]/60 p-4 text-xs text-[#10243A]" data-testid={`posthoc-${ph.id}`}>
          <div className="text-sm font-semibold">{t('val.BengTitle')}</div>
          <p className="mt-1">{t(ph.verdict === 'PASS' ? 'val.BengBody' : 'val.BengBodyFail', { id: ph.id, study: ph.study })}{' '}
            <span className="font-num" dir="ltr">{sysErr(ph.systems)}</span></p>
          <p className="mt-2 font-medium" data-testid={`text-why-not-${ph.id}`}>{t('val.BengWhy', { study: ph.study, p: b.passed ?? 0, n: b.total ?? 0 })}</p>
        </div>
      ))}
      {v && <p className="mt-4 text-xs text-[#3B5268]">{t('val.Bverif', { p: v.passed, n: v.total, w: v.worst_rel_error.toExponential(1) })}</p>}
      {b.integrity && (b.integrity.ok
        ? <p className="mt-1 text-[11px] text-muted-foreground">{t('val.BintegrityOk', { n: b.integrity.checked })}</p>
        : <p className="mt-1 text-xs font-semibold text-[#C2410C]">{t('val.BintegrityBad', { f: [...b.integrity.mismatched, ...b.integrity.unlisted].join(', ') })}</p>)}
      {b.verdicts_consistent_with_numbers === false && <p className="mt-1 text-xs font-semibold text-[#C2410C]">{t('val.Binconsistent')}</p>}
    </Card>
  );
}

export function useValidation() {
  return useQuery({ queryKey: ['validation'], queryFn: () => apiJson<Suite>('/api/validation/run'), staleTime: 300_000 });
}

const sci = (v: number) => (v === 0 ? '0' : Math.abs(v) >= 0.01 && Math.abs(v) < 1000 ? v.toPrecision(4) : v.toExponential(2));

export function VerdictCards({ s, compact = false }: { s?: Suite; compact?: boolean }) {
  const { t } = useI18n();
  const v = s?.verdicts;
  const card = (title: string, desc: string, st: string | undefined, count?: string, tid?: string) => {
    const ok = st === 'PASS', bad = st === 'FAIL';
    const Icon = ok ? CheckCircle2 : bad ? XCircle : MinusCircle;
    const label = ok ? t('val.pass') : bad ? t('val.fail') : st === 'NOT_POSSIBLE' ? t('val.notPossible') : st === 'NOT_PERFORMED' ? t('val.notPerformed') : st === 'EVIDENCE_MISSING' ? t('val.evidenceMissing') : '…';
    return (
      <div className={cn('rounded-2xl border bg-white p-4', ok && 'border-[#087F8C]/40', bad && 'border-[#C2410C]/40')} data-testid={tid}>
        <div className="flex items-center gap-2">
          <Icon className={cn('h-5 w-5', ok ? 'text-[#087F8C]' : bad ? 'text-[#C2410C]' : 'text-[#7A8CA0]')} />
          <span className={cn('text-sm font-bold', ok ? 'text-[#087F8C]' : bad ? 'text-[#C2410C]' : 'text-[#5B6F84]')}>{label}</span>
          {count && <span className="ms-auto font-num text-sm font-semibold text-[#10243A]" dir="ltr">{count}</span>}
        </div>
        <div className="mt-2 text-sm font-semibold text-[#10243A]">{title}</div>
        {!compact && <div className="text-xs text-[#3B5268] mt-0.5">{desc}</div>}
      </div>
    );
  };
  return (
    <div className="grid sm:grid-cols-2 lg:grid-cols-5 gap-3">
      {card(t('val.A'), t('val.Ad'), v?.A_mathematical_verification?.status, v ? `${v.A_mathematical_verification.passed}/${v.A_mathematical_verification.total}` : undefined, 'verdict-A')}
      {card(t('val.S'), t('val.Sd'), v?.S_synthetic_benchmarks?.status, v ? `${v.S_synthetic_benchmarks.passed}/${v.S_synthetic_benchmarks.total}` : undefined, 'verdict-S')}
      {card(t('val.R'), t('val.Rd'), v?.R_regression_previous_build?.status, v?.R_regression_previous_build?.total ? `${v.R_regression_previous_build.passed}/${v.R_regression_previous_build.total}` : undefined, 'verdict-R')}
      {card(t('val.B'), t('val.Bd'), v?.B_independent_empirical_validation?.status, v?.B_independent_empirical_validation?.total ? `${v.B_independent_empirical_validation.passed}/${v.B_independent_empirical_validation.total}` : undefined, 'verdict-B')}
      {card(t('val.C'), t('val.Cd'), v?.C_clinical_validation?.status, undefined, 'verdict-C')}
    </div>
  );
}

export default function Validation() {
  const { t, fmtDate } = useI18n();
  usePageTitle(t('nav2.validation'));
  const qc = useQueryClient();
  const q = useValidation();
  const [rerunning, setRerunning] = useState(false);
  const rerun = async () => {
    setRerunning(true);
    try { qc.setQueryData(['validation'], await apiJson<Suite>('/api/validation/run?fresh=true')); } finally { setRerunning(false); }
  };
  const s = q.data;
  const failed = s?.results.filter((r) => !r.pass) ?? [];
  const busy = q.isLoading || rerunning;
  const download = () => {
    if (!s) return;
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob([JSON.stringify(s, null, 2)], { type: 'application/json' }));
    a.download = `rescue-on-chip-validation-${s.generated_at_utc.slice(0, 19)}.json`; a.click();
  };
  return (
    <div className="max-w-[1200px] mx-auto px-4 md:px-6 py-10 space-y-5">
      <PageHeader kicker={t('val.kicker')} title={t('val.h1')} lead={t('val.lead')} />
      <div className="flex flex-wrap items-center gap-3">
        <button type="button" onClick={rerun} disabled={busy} data-testid="button-run-validation"
          className="inline-flex items-center gap-2 rounded-full bg-[#087F8C] px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
          {busy ? <Loader2 className="h-4 w-4 animate-spin" /> : <RefreshCw className="h-4 w-4" />}{busy ? t('val.running') : t('val.run')}
        </button>
        {s && <span className="text-xs text-muted-foreground" data-testid="text-validation-meta">{t('val.lastRun', { t: fmtDate(s.generated_at_utc), v: s.suite_version, e: s.engine_versions.switching })}</span>}
        {s && <button type="button" onClick={download} className="ms-auto inline-flex items-center gap-1.5 text-xs text-[#087F8C] hover:underline"><Download className="h-3.5 w-3.5" />{t('val.download')}</button>}
      </div>
      {s?.cache && <p className="-mt-2 text-xs text-muted-foreground" data-testid="text-validation-cache">
        {s.cache.served_from_cache ? t('val.cached', { t: fmtDate(s.cache.executed_at_utc), fp: s.cache.fingerprint.slice(0, 12) }) : t('val.fresh', { fp: s.cache.fingerprint.slice(0, 12) })}</p>}
      <VerdictCards s={s} />
      <RegressionSection r={s?.verdicts.R_regression_previous_build} />
      <EmpiricalSection b={s?.verdicts.B_independent_empirical_validation} />
      <Card><p className="text-sm text-[#10243A]">{t('val.Cstatement')}</p><p className="mt-2 text-xs text-muted-foreground">{t('val.never')}</p></Card>

      <Card title={t('val.neg')}>
        {!s ? <Loader2 className="h-4 w-4 animate-spin" /> : failed.length === 0 ? <p className="text-sm text-muted-foreground">{t('val.noNeg')}</p> : (
          <ul className="space-y-3" data-testid="list-negative-findings">
            {failed.map((r) => {
              const diag = r.detail?.posthoc_multi_seed_diagnostic as Record<string, unknown> | undefined;
              return (
                <li key={r.check} className="rounded-xl border border-[#C2410C]/30 bg-[#FFF7F4] p-3">
                  <div className="text-sm font-semibold text-[#10243A]" dir="ltr">{r.check}</div>
                  <div className="text-xs text-[#3B5268] mt-1 font-num" dir="ltr">{r.metric} = {sci(r.value)} · tolerance {sci(r.tolerance)}
                    {typeof r.detail?.posthoc_z === 'number' && ` · z = ${(r.detail.posthoc_z as number).toFixed(2)}`}</div>
                  {diag && (
                    <div className="mt-2 text-xs text-[#3B5268]">
                      <b>{t('val.diag')}: </b>
                      <span dir="ltr" className="font-num">seeds {String(diag.seeds)} · mean z {(diag.mean_z as number).toFixed(2)} · |z|&gt;1.96: {String(diag.count_abs_z_gt_1_96)}/20 · mean bias {(100 * (diag.mean_relative_bias as number)).toFixed(2)} % (expected {(100 * (diag.expected_jensen_bias_r4_lognormal as number)).toFixed(2)} %)</span>
                      <div className="mt-1" dir="ltr">{String(diag.interpretation)}</div>
                    </div>
                  )}
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <Card>
        <div className="overflow-x-auto">
          <table className="w-full text-xs min-w-[760px]" data-testid="table-validation">
            <thead><tr className="text-start text-muted-foreground border-b">
              <th className="py-2 pe-3 text-start font-medium">{t('val.colStatus')}</th>
              <th className="py-2 pe-3 text-start font-medium">{t('val.colGroup')}</th>
              <th className="py-2 pe-3 text-start font-medium">{t('val.colCheck')}</th>
              <th className="py-2 pe-3 text-end font-medium">{t('val.colValue')}</th>
              <th className="py-2 text-end font-medium">{t('val.colTol')}</th>
            </tr></thead>
            <tbody>
              {(s?.results ?? []).map((r) => (
                <tr key={r.check} className="border-b border-dashed last:border-0">
                  <td className="py-1.5 pe-3">{r.pass ? <span className="text-[#087F8C] font-semibold">✓ {t('val.pass')}</span> : <span className="text-[#C2410C] font-semibold">✗ {t('val.fail')}</span>}</td>
                  <td className="py-1.5 pe-3 font-num" dir="ltr">{r.category} · {r.group}</td>
                  <td className="py-1.5 pe-3" dir="ltr">{r.check}</td>
                  <td className="py-1.5 pe-3 text-end font-num" dir="ltr">{r.metric} = {sci(r.value)}</td>
                  <td className="py-1.5 text-end font-num" dir="ltr">{r.metric.includes('identical') || r.metric.includes('differs') || r.metric.includes('better') || r.metric.includes('failed') || r.metric.includes('ordered') || r.metric === 'rejected' || r.metric === 'ok' ? '= 1' : `≤ ${sci(r.tolerance)}`}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
