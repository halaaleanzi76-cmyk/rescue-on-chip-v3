import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Play, Pause, Upload, Loader2, Activity, FlaskConical, ShieldCheck, Clock, Info } from 'lucide-react';
import { usePageTitle } from '@/components/shell';
import { useI18n, type MessageKey } from '@/lib/i18n';
import { backendText } from '@/lib/v4-backend-ar';
import { apiJson } from '@/lib/auth';
import { cn } from '@/lib/utils';

type Preview = { raw: string[]; processed: string[]; overlay: string; ttp_map: string; roi_box: Record<string, number[]>; width: number; height: number; ttp_range_s: number[] };
type Result = {
  color: 'GREEN' | 'RED' | 'YELLOW' | 'GRAY'; headline: string; imaging_finding: string; outcome?: string;
  tpai: number | null; tpai_threshold?: number; reliability: number; abstain: boolean; abstain_reasons: string[]; warnings: string[];
  affected_territory: string | null; mechanism: { hypothesis: string; supported: boolean; reason: string };
  estimated_relative_flow: number | null; timing_ms?: Record<string, number>; preview?: Preview | null; data_type?: string;
  input?: { frames: number; size: number[] };
  curves?: Record<string, { vessel: number[]; parenchyma: number[] }> | null;
  v6?: V6 | null;
  v6_second_view?: V6 | null;
  v7?: V7 | null;
};
type V7 = {
  available: boolean; reason?: string; score_poor_reperfusion?: number; per_view_scores?: { frontal: number; lateral: number };
  band?: 'poor_leaning' | 'borderline' | 'good_leaning'; band_poor_fraction_oof?: number; caveats: string[];
  performance?: { nested_cv_auroc: number; nested_cv_ci95: number[]; per_repeat_mean: number; frame_trend_removed: number; frame_count_alone: number } | null;
};
type V6 = {
  available: boolean; reason?: string; view?: string | null; score_poor_reperfusion?: number;
  band?: 'poor_leaning' | 'borderline' | 'good_leaning'; band_test_poor_fraction?: number; caveats: string[];
  performance: { test_auroc_lateral: number; test_auroc_lateral_ci95: number[]; test_auroc_frontal: number; test_auroc_frontal_ci95: number[];
    frame_count_alone_auroc_lateral: number; adjusted_for_frame_count_auroc_lateral: number; frame_count_alone_auroc_frontal: number; adjusted_for_frame_count_auroc_frontal: number };
};
type Sim = {
  baseline_flow_ul_min: number; simulated_flow_ul_min: number; normal_flow_ul_min: number; relative_improvement: number;
  uncertainty_range: number[]; per_mechanism: Record<string, { relative_improvement: number; range: number[] }>;
  assumptions: string[]; parameter_status: Record<string, string>;
};
type CaseInfo = { id: string; title: string; data_type: string; evidence: Record<string, number | string> | null };

const COLORS: Record<string, { bg: string; ring: string; text: string; dot: string }> = {
  GREEN: { bg: 'bg-[#E8F6EE]', ring: 'ring-[#1E8E4E]/40', text: 'text-[#14653A]', dot: 'bg-[#1E8E4E]' },
  RED: { bg: 'bg-[#FBEBEA]', ring: 'ring-[#C0392B]/40', text: 'text-[#962D22]', dot: 'bg-[#C0392B]' },
  YELLOW: { bg: 'bg-[#FDF5DE]', ring: 'ring-[#D4A017]/50', text: 'text-[#8A6508]', dot: 'bg-[#D4A017]' },
  GRAY: { bg: 'bg-[#EEF1F4]', ring: 'ring-[#6B7C8F]/40', text: 'text-[#3B4C5E]', dot: 'bg-[#6B7C8F]' },
};

function toB64(buf: ArrayBuffer) {
  let s = ''; const b = new Uint8Array(buf);
  for (let i = 0; i < b.length; i += 0x8000) s += String.fromCharCode(...b.subarray(i, i + 0x8000));
  return btoa(s);
}

function Viewer({ r, t, lang }: { r: Result | null; t: (k: MessageKey, v?: Record<string, string | number>) => string; lang: string }) {
  const bt = (x: string | null | undefined) => backendText(x, lang);
  const p = r?.preview;
  const [i, setI] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [mode, setMode] = useState<'raw' | 'processed'>('processed');
  const [showV, setShowV] = useState(true);
  const [showT, setShowT] = useState(false);
  const [showR, setShowR] = useState(true);
  const n = p ? p.raw.length : 0;
  // open on the frame of maximum vessel opacification (the most informative still image); the user presses Play
  const peak = useMemo(() => {
    const c = r?.curves; if (!c || !p) return 0;
    const sides = Object.values(c); const len = sides[0]?.vessel.length ?? 0;
    let best = 0, bv = -Infinity;
    for (let k = 0; k < len; k++) { const v = sides.reduce((a, sd) => a + (sd.vessel[k] ?? 0), 0); if (v > bv) { bv = v; best = k; } }
    return Math.min(best, p.raw.length - 1);
  }, [r, p]);
  useEffect(() => { setI(peak); setPlaying(false); }, [p, peak]);
  useEffect(() => {
    if (!playing || !n) return;
    const id = setInterval(() => setI((x) => (x + 1) % n), 220);
    return () => clearInterval(id);
  }, [playing, n]);
  if (!p) return (
    <div className="aspect-square w-full rounded-2xl border border-dashed bg-[#0E1B2A] grid place-items-center text-sm text-[#9FB3C8] p-6 text-center" data-testid="viewer-empty">{t('v4.empty')}</div>
  );
  const frame = (mode === 'raw' ? p.raw : p.processed)[Math.min(i, n - 1)];
  return (
    <div className="space-y-2" data-testid="viewer">
      <div className="relative w-full aspect-square overflow-hidden rounded-2xl bg-black" style={{ direction: 'ltr' }}>
        <img src={`data:image/png;base64,${frame}`} alt={t('v4.viewer')} className="absolute inset-0 h-full w-full object-contain [image-rendering:auto]" data-testid="viewer-frame" />
        {showT && <img src={`data:image/png;base64,${p.ttp_map}`} alt="" className="absolute inset-0 h-full w-full object-contain opacity-90" data-testid="overlay-ttp" />}
        {showV && <img src={`data:image/png;base64,${p.overlay}`} alt="" className="absolute inset-0 h-full w-full object-contain opacity-70 mix-blend-screen" data-testid="overlay-vessels" />}
        {showR && (
          <svg viewBox={`0 0 ${p.width} ${p.height}`} className="absolute inset-0 h-full w-full" preserveAspectRatio="xMidYMid meet">
            {Object.entries(p.roi_box).map(([side, b]) => (
              <g key={side}>
                <rect x={b[0]} y={b[1]} width={b[2] - b[0]} height={b[3] - b[1]} fill="none"
                  stroke={r?.affected_territory === side ? '#F5B041' : '#24B6B7'} strokeWidth={r?.affected_territory === side ? 2 : 1} strokeDasharray={r?.affected_territory === side ? '0' : '4 3'} />
                <text x={b[0] + 3} y={b[1] + 10} fontSize="9" fill={r?.affected_territory === side ? '#F5B041' : '#7FD8D9'}>{side === 'left' ? 'L' : 'R'}</text>
              </g>
            ))}
          </svg>
        )}
        <span className="absolute top-2 start-2 rounded bg-black/60 px-2 py-0.5 text-[10px] text-white">{bt(r?.data_type)}</span>
      </div>
      <div className="flex flex-wrap items-center gap-2 text-xs">
        <button type="button" onClick={() => setPlaying((x) => !x)} data-testid="button-play" className="inline-flex items-center gap-1 rounded-full bg-[#10243A] px-3 py-1.5 text-white">
          {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}{playing ? t('v4.pause') : t('v4.play')}
        </button>
        <input type="range" min={0} max={Math.max(0, n - 1)} value={i} onChange={(e) => { setPlaying(false); setI(Number(e.target.value)); }} className="flex-1 min-w-[120px] accent-[#087F8C]" aria-label={t('v4.frame', { n: i + 1, t: n })} data-testid="frame-slider" />
        <span className="font-num text-muted-foreground" data-testid="frame-label">{t('v4.frame', { n: i + 1, t: n })}</span>
      </div>
      <div className="flex flex-wrap gap-1.5 text-xs">
        {(['raw', 'processed'] as const).map((m) => (
          <button key={m} type="button" onClick={() => setMode(m)} data-testid={`toggle-${m}`}
            className={cn('rounded-full border px-3 py-1', mode === m ? 'bg-[#087F8C] text-white border-[#087F8C]' : 'bg-white')}>{t(m === 'raw' ? 'v4.original' : 'v4.processed')}</button>
        ))}
        {[['v4.vessels', showV, setShowV, 'vessels'], ['v4.ttp', showT, setShowT, 'ttp'], ['v4.roi', showR, setShowR, 'roi']].map(([k, v, s, id]) => (
          <button key={id as string} type="button" onClick={() => (s as (x: boolean) => void)(!(v as boolean))} data-testid={`toggle-${id}`}
            className={cn('rounded-full border px-3 py-1', v ? 'bg-[#E6F4F5] border-[#087F8C] text-[#087F8C]' : 'bg-white')}>{t(k as MessageKey)}</button>
        ))}
      </div>
      {showT && <div className="flex items-center gap-2 text-[11px] text-muted-foreground"><span className="h-2 w-28 rounded" style={{ background: 'linear-gradient(90deg,#087F8C,#24B6B7,#F5C842,#E87828,#C2410C)' }} />{t('v4.ttpLegend')}</div>}
      <p className="text-[11px] text-muted-foreground">{t('v4.vesselNote')}</p>
    </div>
  );
}

function ResultCard({ r, t, lang }: { r: Result | null; t: (k: MessageKey, v?: Record<string, string | number>) => string; lang: string }) {
  const bt = (x: string | null | undefined) => backendText(x, lang);
  if (!r) return <div className="rounded-2xl border bg-white p-6 text-sm text-muted-foreground">{t('v4.empty')}</div>;
  const c = COLORS[r.color];
  const interp: MessageKey = r.color === 'GRAY' ? (r.abstain ? 'v4.interp.GRAYabstain' : 'v4.interp.GRAYimpaired') : (`v4.interp.${r.color}` as MessageKey);
  return (
    <div className={cn('rounded-2xl p-5 ring-2', c.bg, c.ring)} data-testid="result-card" data-color={r.color}>
      <div className="flex items-center gap-3">
        <span className={cn('h-5 w-5 rounded-full shrink-0', c.dot)} />
        <div className={cn('text-xs font-bold tracking-wide', c.text)} data-testid="result-color">{t(`v4.cn.${r.color}` as MessageKey)} · {t(`v4.c.${r.color}` as MessageKey)}</div>
      </div>
      <h2 className="mt-2 text-xl md:text-2xl font-extrabold text-[#10243A] leading-snug" data-testid="result-headline">{r.abstain && (r.v7?.available || r.v6?.available) ? t('v4.oneSidedHeadline') : bt(r.headline)}</h2>
      <p className="mt-1 text-sm text-[#3B5268]">{t(interp)}</p>
      {r.abstain && (r.v7?.available || r.v6?.available) && (
        <p className="mt-2 rounded-lg bg-white/70 px-3 py-2 text-sm font-semibold text-[#087F8C]" data-testid="result-onesided-note">
          {t(r.v7?.available ? 'v4.oneSidedNoteV7' : 'v4.oneSidedNoteV6')}</p>
      )}
      <div className="mt-4 grid grid-cols-2 gap-3">
        <div className="rounded-xl bg-white/80 p-3">
          <div className="text-[11px] text-muted-foreground flex items-center gap-1"><Activity className="h-3.5 w-3.5" />{t('v4.tpai')}</div>
          <div className="font-num text-2xl font-bold text-[#10243A]" data-testid="result-tpai">{r.tpai == null ? '—' : r.tpai.toFixed(2)}</div>
          {r.tpai_threshold != null && <div className="text-[10px] text-muted-foreground">{t('v4.threshold', { t: r.tpai_threshold.toFixed(2) })}</div>}
        </div>
        <div className="rounded-xl bg-white/80 p-3">
          <div className="text-[11px] text-muted-foreground flex items-center gap-1"><ShieldCheck className="h-3.5 w-3.5" />{t('v4.reliability')}</div>
          <div className="font-num text-2xl font-bold text-[#10243A]" data-testid="result-reliability">{Math.round(r.reliability)}<span className="text-sm text-muted-foreground">/100</span></div>
          <div className="mt-1 h-1.5 rounded bg-[#E2EAF0]"><div className="h-1.5 rounded bg-[#087F8C]" style={{ width: `${Math.max(2, r.reliability)}%` }} /></div>
        </div>
      </div>
      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-muted-foreground">{t('v4.findingImaging')}</dt><dd className="font-medium text-[#10243A]" data-testid="result-finding">{bt(r.imaging_finding)}</dd>
        <dt className="text-muted-foreground">{t('v4.territory')}</dt><dd data-testid="result-territory">{r.affected_territory ? t(r.affected_territory === 'left' ? 'v4.left' : 'v4.right') : t('v4.none')}</dd>
        <dt className="text-muted-foreground">{t('v4.mechanism')}</dt><dd data-testid="result-mechanism"><b>{bt(r.mechanism.hypothesis)}</b> <span className="text-xs text-muted-foreground">— {bt(r.mechanism.reason)}</span></dd>
        <dt className="text-muted-foreground flex items-center gap-1"><Clock className="h-3.5 w-3.5" />{t('v4.time')}</dt>
        <dd className="font-num" data-testid="result-time">{r.timing_ms ? `${(r.timing_ms.total_compute / 1000).toFixed(2)} s` : '—'}</dd>
      </dl>
      {r.abstain_reasons.length > 0 && (
        <div className="mt-3 rounded-xl bg-white/80 p-3 text-xs" data-testid="result-reasons">
          <div className="font-semibold text-[#10243A] mb-1">{t('v4.reasons')}</div>
          <ul className="list-disc ps-4 space-y-0.5">{r.abstain_reasons.map((x) => <li key={x}>{bt(x)}</li>)}</ul>
        </div>
      )}
      {r.warnings.length > 0 && !r.abstain && (
        <details className="mt-2 text-xs text-[#3B5268]"><summary className="cursor-pointer">{t('v4.warnings')} ({r.warnings.length})</summary>
          <ul className="list-disc ps-4 mt-1">{r.warnings.map((x) => <li key={x}>{bt(x)}</li>)}</ul></details>
      )}
      <p className="mt-2 text-[10px] text-muted-foreground flex items-start gap-1"><Info className="h-3 w-3 mt-0.5 shrink-0" />{t('v4.reliabilityNote')}</p>
    </div>
  );
}

const V6_STYLE: Record<string, string> = {
  poor_leaning: 'bg-[#FBEBEA] text-[#962D22] ring-[#C0392B]/40', borderline: 'bg-[#EEF1F4] text-[#3B4C5E] ring-[#6B7C8F]/40',
  good_leaning: 'bg-[#E8F6EE] text-[#14653A] ring-[#1E8E4E]/40',
};

function V6Card({ r, t, lang, isCase }: { r: Result | null; t: (k: MessageKey, v?: Record<string, string | number>) => string; lang: string; isCase: boolean }) {
  const bt = (x: string | null | undefined) => backendText(x, lang);
  if (!r) return null;
  const v = r.v6;
  const primary = r.abstain;   // shown first when V4 could not compare the two sides
  return (
    <div className={cn('rounded-2xl border bg-white p-5', primary && 'ring-2 ring-[#087F8C]/50')} data-testid="v6-card" data-available={v?.available ? 'yes' : 'no'}>
      <div className="text-sm font-bold text-[#10243A]">{t('v6.title')}</div>
      <p className="text-[11px] text-muted-foreground">{t('v6.sub')}</p>
      {!v || !v.available ? (
        <p className="mt-3 text-xs text-[#3B5268]" data-testid="v6-na"><b>{t('v6.na')}:</b> {isCase || !v ? t('v6.demoNote') : bt(v.reason)}</p>
      ) : (
        <div className="mt-3 space-y-2">
          <div className="flex items-center gap-3">
            <span className={cn('rounded-full px-3 py-1 text-sm font-extrabold ring-2', V6_STYLE[v.band!])} data-testid="v6-band" data-band={v.band}>{t(`v6.band.${v.band}` as MessageKey)}</span>
            <span className="text-xs text-muted-foreground">{t('v6.score')}: <b className="font-num text-[#10243A] text-base" data-testid="v6-score">{v.score_poor_reperfusion!.toFixed(2)}</b></span>
            <span className="text-[11px] text-muted-foreground">{t(v.view === 'S' ? 'v4.viewS' : 'v4.viewC')}</span>
          </div>
          <div className="relative h-2 rounded bg-gradient-to-r from-[#1E8E4E] via-[#9FB3C8] to-[#C0392B]" dir="ltr">
            <span className="absolute -top-1 h-4 w-1 rounded bg-[#10243A]" style={{ left: `calc(${(100 * v.score_poor_reperfusion!).toFixed(1)}% - 2px)` }} />
          </div>
          <p className="text-xs text-[#3B5268]">{t('v6.bandNote', { p: Math.round(100 * (v.band_test_poor_fraction ?? 0)) })}</p>
          <p className="text-xs text-[#3B5268]" data-testid="v6-perf">{v.view === 'S'
            ? t('v6.perf', { a: v.performance.test_auroc_lateral.toFixed(2), lo: v.performance.test_auroc_lateral_ci95[0].toFixed(2), hi: v.performance.test_auroc_lateral_ci95[1].toFixed(2) })
            : t('v6.perf', { a: v.performance.test_auroc_frontal.toFixed(2), lo: v.performance.test_auroc_frontal_ci95[0].toFixed(2), hi: v.performance.test_auroc_frontal_ci95[1].toFixed(2) })}</p>
          <p className="text-xs text-[#3B5268]" data-testid="v6-confound">{v.view === 'S'
            ? t('v6.confound', { f: v.performance.frame_count_alone_auroc_lateral.toFixed(2), a: v.performance.adjusted_for_frame_count_auroc_lateral.toFixed(2) })
            : t('v6.confound', { f: v.performance.frame_count_alone_auroc_frontal.toFixed(2), a: v.performance.adjusted_for_frame_count_auroc_frontal.toFixed(2) })}</p>
          <p className="text-[10px] text-muted-foreground">{t('v6.bandsDisclaimer')}</p>
        </div>
      )}
      <details className="mt-2 text-[11px] text-[#3B5268]"><summary className="cursor-pointer font-medium">{t('v6.caveats')}</summary>
        <ul className="list-disc ps-4 mt-1 space-y-0.5">{(v?.caveats ?? []).map((c) => <li key={c}>{bt(c)}</li>)}</ul></details>
    </div>
  );
}

function V7Card({ r, t, lang }: { r: Result | null; t: (k: MessageKey, v?: Record<string, string | number>) => string; lang: string }) {
  const bt = (x: string | null | undefined) => backendText(x, lang);
  const v = r?.v7;
  if (!v) return null;
  return (
    <div className="rounded-2xl border bg-white p-5 ring-2 ring-[#087F8C]/50" data-testid="v7-card" data-available={v.available ? 'yes' : 'no'}>
      <div className="text-sm font-bold text-[#10243A]">{t('v7.title')}</div>
      <p className="text-[11px] text-muted-foreground">{t('v7.sub')}</p>
      {!v.available ? (
        <p className="mt-3 text-xs text-[#3B5268]" data-testid="v7-na"><b>{t('v6.na')}:</b> {bt(v.reason)}</p>
      ) : (
        <div className="mt-3 space-y-2">
          <div className="flex flex-wrap items-center gap-3">
            <span className={cn('rounded-full px-3 py-1 text-sm font-extrabold ring-2', V6_STYLE[v.band!])} data-testid="v7-band" data-band={v.band}>{t(`v6.band.${v.band}` as MessageKey)}</span>
            <span className="text-xs text-muted-foreground">{t('v6.score')}: <b className="font-num text-[#10243A] text-base" data-testid="v7-score">{v.score_poor_reperfusion!.toFixed(2)}</b></span>
            <span className="text-[11px] text-muted-foreground font-num">{t('v7.perView', { c: v.per_view_scores!.frontal.toFixed(2), s: v.per_view_scores!.lateral.toFixed(2) })}</span>
          </div>
          <div className="relative h-2 rounded bg-gradient-to-r from-[#1E8E4E] via-[#9FB3C8] to-[#C0392B]" dir="ltr">
            <span className="absolute -top-1 h-4 w-1 rounded bg-[#10243A]" style={{ left: `calc(${(100 * v.score_poor_reperfusion!).toFixed(1)}% - 2px)` }} />
          </div>
          <p className="text-xs text-[#3B5268]">{t('v7.bandNote', { p: Math.round(100 * (v.band_poor_fraction_oof ?? 0)) })}</p>
          {v.performance && <p className="text-xs text-[#3B5268]" data-testid="v7-perf">{t('v7.perf', { a: v.performance.nested_cv_auroc.toFixed(2),
            lo: v.performance.nested_cv_ci95[0].toFixed(2), hi: v.performance.nested_cv_ci95[1].toFixed(2), f: v.performance.frame_count_alone.toFixed(2), adj: v.performance.frame_trend_removed.toFixed(2) })}</p>}
          <p className="text-[10px] text-muted-foreground">{t('v6.bandsDisclaimer')}</p>
        </div>
      )}
      <details className="mt-2 text-[11px] text-[#3B5268]"><summary className="cursor-pointer font-medium">{t('v6.caveats')}</summary>
        <ul className="list-disc ps-4 mt-1 space-y-0.5">{(v.caveats ?? []).map((c) => <li key={c}>{bt(c)}</li>)}</ul></details>
    </div>
  );
}

function SimulateCard({ r, t, lang }: { r: Result | null; t: (k: MessageKey, v?: Record<string, string | number>) => string; lang: string }) {
  const bt = (x: string | null | undefined) => backendText(x, lang);
  const [sim, setSim] = useState<Sim | null>(null);
  const [busy, setBusy] = useState(false);
  const [iv, setIv] = useState({ viscosity_reduction: 0.15, dilation: 0.1, obstruction_clearance: 0.3 });
  useEffect(() => setSim(null), [r]);
  const run = async () => {
    setBusy(true);
    try { setSim(await apiJson<Sim>('/api/v4/simulate', { method: 'POST', body: JSON.stringify({ estimated_relative_flow: null, intervention: iv }) })); }
    finally { setBusy(false); }
  };
  const pct = (x: number) => `${x >= 0 ? '+' : ''}${(100 * x).toFixed(0)} %`;
  return (
    <div className="rounded-2xl border bg-white p-5" data-testid="simulate-card">
      <button type="button" onClick={run} disabled={busy} data-testid="button-simulate"
        className="w-full rounded-xl bg-[#087F8C] px-5 py-4 text-lg font-extrabold tracking-wide text-white shadow hover:bg-[#066e79] disabled:opacity-60 inline-flex items-center justify-center gap-2">
        {busy ? <Loader2 className="h-5 w-5 animate-spin" /> : <FlaskConical className="h-5 w-5" />}{busy ? t('v4.simulating') : t('v4.simulate')}
      </button>
      <p className="mt-2 text-xs text-muted-foreground text-center">{t('v4.simulateSub')}</p>
      <div className="mt-3 grid grid-cols-3 gap-2 text-[11px]">
        {([['viscosity_reduction', 'v4.visc', 0.5], ['dilation', 'v4.dil', 0.5], ['obstruction_clearance', 'v4.clear', 1]] as const).map(([k, lab, mx]) => (
          <label key={k} className="space-y-1"><span className="block text-muted-foreground">{t(lab)} <b className="font-num">{Math.round(iv[k] * 100)}%</b></span>
            <input type="range" min={0} max={mx} step={0.05} value={iv[k]} onChange={(e) => setIv({ ...iv, [k]: Number(e.target.value) })} className="w-full accent-[#087F8C]" data-testid={`slider-${k}`} /></label>
        ))}
      </div>
      {sim && (
        <div className="mt-4 space-y-3" data-testid="sim-result">
          <div className="grid grid-cols-3 gap-2 text-center">
            <div className="rounded-xl bg-[#F1F5F8] p-2"><div className="text-[10px] text-muted-foreground">{t('v4.baseFlow')}</div><div className="font-num font-bold" data-testid="sim-base">{(sim.baseline_flow_ul_min / sim.normal_flow_ul_min * 100).toFixed(0)}%</div></div>
            <div className="rounded-xl bg-[#E6F4F5] p-2"><div className="text-[10px] text-muted-foreground">{t('v4.simFlow')}</div><div className="font-num font-bold" data-testid="sim-after">{(sim.simulated_flow_ul_min / sim.normal_flow_ul_min * 100).toFixed(0)}%</div></div>
            <div className="rounded-xl bg-[#10243A] text-white p-2"><div className="text-[10px] opacity-80">{t('v4.improve')}</div><div className="font-num font-bold" data-testid="sim-improve">{pct(sim.relative_improvement)}</div></div>
          </div>
          <div className="space-y-1 text-[11px]">
            {[['v4.baseFlow', sim.baseline_flow_ul_min, '#9FB3C8'], ['v4.simFlow', sim.simulated_flow_ul_min, '#087F8C'], ['v4.normal', sim.normal_flow_ul_min, 'hsl(var(--foreground) / .8)']].map(([k, v, col]) => (
              <div key={k as string} className="flex items-center gap-2"><span className="w-28 text-muted-foreground">{t(k as MessageKey)}</span>
                <div className="flex-1 h-3 rounded bg-[#F1F5F8]"><div className="h-3 rounded" style={{ width: `${Math.min(100, (v as number) / sim.normal_flow_ul_min * 100)}%`, background: col as string }} /></div></div>
            ))}
          </div>
          <div className="text-xs text-[#3B5268]" data-testid="sim-range">{t('v4.range')}: <b className="font-num">{pct(sim.uncertainty_range[0])} … {pct(sim.uncertainty_range[1])}</b></div>
          <div className="text-xs"><div className="text-muted-foreground mb-1">{t('v4.perMech')}</div>
            <div className="grid grid-cols-3 gap-1.5">{Object.entries(sim.per_mechanism).map(([m, v]) => (
              <div key={m} className="rounded-lg border p-1.5 text-center"><div className="text-[10px] text-muted-foreground">{t(m === 'viscosity' ? 'v4.mViscosity' : m === 'constriction' ? 'v4.mConstriction' : 'v4.mObstruction')}</div><div className="font-num font-semibold">{pct(v.relative_improvement)}</div></div>
            ))}</div></div>
          <details className="text-[11px] text-[#3B5268]"><summary className="cursor-pointer font-medium">{t('v4.assumptions')}</summary>
            <ul className="list-disc ps-4 mt-1 space-y-0.5">{sim.assumptions.map((a) => <li key={a}>{bt(a)}</li>)}</ul>
            <div className="mt-1 font-medium">{t('v4.paramStatus')}</div>
            <ul className="ps-4 list-disc">{Object.entries(sim.parameter_status).map(([k, v]) => <li key={k}><b>{bt(k)}</b>: {bt(v)}</li>)}</ul>
          </details>
        </div>
      )}
    </div>
  );
}

type InboxItem = { id: string; status: 'analyzing' | 'done' | 'failed'; received_at: number; calling_aet: string; patient: string;
  patient_id: string; study: string; institution: string; runs: number; views: string[]; color?: string; v7_band?: string | null;
  v6_band?: string | null; analysed_s?: number; error?: string };
type Inbox = { receiver: { listening: boolean; port: number | null; ae_title: string; error: string | null }; items: InboxItem[] };

/** Studies sent by the hospital PACS to this platform's DICOM receiver (RESCUE_NODE). New finished studies open automatically. */
function HospitalInbox({ t, onOpen, activeId }: { t: (k: MessageKey, v?: Record<string, string | number>) => string;
  onOpen: (id: string) => void; activeId: string | null }) {
  const [inbox, setInbox] = useState<Inbox | null>(null);
  const opened = useRef<Set<string> | null>(null);
  useEffect(() => {
    let alive = true;
    const tick = async () => {
      try {
        const d = await apiJson<Inbox>('/api/hospital/inbox');
        if (!alive) return;
        if (opened.current === null) opened.current = new Set(d.items.map((i) => i.id));   // ignore history on page load
        const fresh = d.items.find((i) => i.status === 'done' && !opened.current!.has(i.id));
        if (fresh) { opened.current.add(fresh.id); onOpen(fresh.id); }
        d.items.filter((i) => i.status === 'failed').forEach((i) => opened.current!.add(i.id));
        setInbox(d);
      } catch { /* platform restarting */ }
    };
    tick();
    const h = setInterval(tick, 1500);
    return () => { alive = false; clearInterval(h); };
  }, [onOpen]);
  if (!inbox) return null;
  const rx = inbox.receiver;
  const time = (s: number) => new Date(s * 1000).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
  return (
    <section className="rounded-2xl border bg-white p-3" data-testid="hospital-inbox">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-sm font-bold text-[#10243A]">{t('inbox.title')}</span>
        <span className="inline-flex items-center gap-1.5 text-[11px] text-muted-foreground" data-testid="inbox-receiver" data-listening={rx.listening ? 'yes' : 'no'}>
          <span className={cn('h-2 w-2 rounded-full', rx.listening ? 'bg-[#1E8E4E]' : 'bg-[#C0392B]')} />
          <span dir="ltr">{rx.ae_title} :{rx.port ?? '—'}</span> · {rx.listening ? t('inbox.listening') : t('inbox.off')}
        </span>
        {!inbox.items.length && <span className="text-[11px] text-muted-foreground">{t('inbox.empty')}</span>}
      </div>
      {!!inbox.items.length && (
        <div className="mt-2 flex gap-2 overflow-x-auto pb-1" data-testid="inbox-items">
          {inbox.items.slice(0, 8).map((i) => (
            <button key={i.id} type="button" disabled={i.status !== 'done'} onClick={() => onOpen(i.id)} data-testid="inbox-item" data-status={i.status}
              className={cn('min-w-[210px] rounded-xl border px-3 py-2 text-start text-xs transition', activeId === i.id ? 'ring-2 ring-[#087F8C]' : 'hover:border-[#087F8C]',
                i.status !== 'done' && 'opacity-80')}>
              <div className="flex items-center gap-2">
                {i.status === 'analyzing' ? <Loader2 className="h-3.5 w-3.5 animate-spin text-[#087F8C]" />
                  : <span className={cn('h-2.5 w-2.5 rounded-full', i.status === 'failed' ? 'bg-[#C0392B]' : COLORS[i.color ?? 'GRAY']?.dot)} />}
                <b className="truncate">{i.patient.replace(/\^/g, ' ')}</b>
                <span className="ms-auto font-num text-muted-foreground">{time(i.received_at)}</span>
              </div>
              <div className="mt-0.5 text-muted-foreground truncate">{i.status === 'analyzing' ? t('inbox.analyzing')
                : i.status === 'failed' ? t('inbox.failed') : t('inbox.views', { n: i.runs })} · <span dir="ltr">{i.calling_aet}</span></div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}

export default function V4Dashboard() {
  const { t, lang } = useI18n();
  const bt = (x: string | null | undefined) => backendText(x, lang);
  usePageTitle(t('v4.nav'));
  const [cases, setCases] = useState<CaseInfo[]>([]);
  const [r, setR] = useState<Result | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [presub, setPresub] = useState<'' | 'yes' | 'no'>('');     // '' = Auto (the server detects it)
  const presubVal = presub === '' ? null : presub === 'yes';
  const [view, setView] = useState<'' | 'C' | 'S'>('');
  const [fps, setFps] = useState('4');
  const [second, setSecond] = useState<{ name: string; data_b64: string } | null>(null);   // other projection -> V7
  const [ev, setEv] = useState({ rv: '', xr: '' });
  const [last, setLast] = useState<{ kind: 'case'; id: string } | { kind: 'upload'; payload: Record<string, unknown> } | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  useEffect(() => { apiJson<CaseInfo[]>('/api/v4/cases').then(setCases).catch(() => setCases([])); }, []);
  const [inboxId, setInboxId] = useState<string | null>(null);
  const openInbox = useCallback(async (id: string) => {
    setBusy('inbox'); setErr(null);
    try {
      const it = await apiJson<{ result: Result }>(`/api/hospital/inbox/${id}`);
      setR(it.result); setInboxId(id); setLast(null);
    } catch (e) { setErr((e as Error).message); } finally { setBusy(null); }
  }, []);
  const evidence = useMemo(() => {
    const rv = parseFloat(ev.rv), xr = parseFloat(ev.xr);
    return (Number.isFinite(rv) || Number.isFinite(xr)) ? { relative_blood_viscosity: Number.isFinite(rv) ? rv : null, crossover_recovery_ratio: Number.isFinite(xr) ? xr : null } : null;
  }, [ev]);
  const analyzeCase = async (id: string, withEv = false) => {
    setBusy(id); setErr(null);
    try {
      const c = cases.find((x) => x.id === id);
      if (!withEv && c?.evidence) setEv({ rv: String(c.evidence.relative_blood_viscosity ?? ''), xr: String(c.evidence.crossover_recovery_ratio ?? '') });
      else if (!withEv) setEv({ rv: '', xr: '' });
      const body = withEv ? { evidence } : {};
      setR(await apiJson<Result>(`/api/v4/cases/${id}/analyze`, { method: 'POST', body: JSON.stringify(body) }));
      setLast({ kind: 'case', id }); setInboxId(null);
    } catch (e) { setErr((e as Error).message); } finally { setBusy(null); }
  };
  const onFiles = async (files: FileList | null) => {
    if (!files || !files.length) return;
    setBusy('upload'); setErr(null);
    try {
      const arr = await Promise.all(Array.from(files).map(async (f) => ({ name: f.name, data_b64: toB64(await f.arrayBuffer()) })));
      const payload: Record<string, unknown> = { files: arr, fps: parseFloat(fps) || null, presubtracted: presubVal, view: view || null, evidence };
      if (second && view) payload.second_view = { files: [second], fps: parseFloat(fps) || null, presubtracted: presubVal, view: view === 'S' ? 'C' : 'S' };
      setR(await apiJson<Result>('/api/v4/analyze', { method: 'POST', body: JSON.stringify(payload) }));
      setLast({ kind: 'upload', payload }); setInboxId(null);
    } catch (e) { setErr((e as Error).message); } finally { setBusy(null); if (fileRef.current) fileRef.current.value = ''; }
  };
  const reanalyze = async () => {
    if (!last) return;
    if (last.kind === 'case') return analyzeCase(last.id, true);
    setBusy('upload');
    try { setR(await apiJson<Result>('/api/v4/analyze', { method: 'POST', body: JSON.stringify({ ...last.payload, evidence }) })); } finally { setBusy(null); }
  };
  return (
    <div className="max-w-[1400px] mx-auto px-3 md:px-5 py-4 space-y-4" data-testid="v4-dashboard">
      <header className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="text-2xl md:text-3xl font-extrabold tracking-tight text-[#10243A]">{t('v4.title')}</h1>
          <p className="text-sm text-[#3B5268] max-w-[80ch]">{t('v4.subtitle')}</p>
        </div>
      </header>
      <HospitalInbox t={t} onOpen={openInbox} activeId={inboxId} />
      <div className="grid lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)] gap-4">
        <section className="rounded-2xl border bg-white p-3"><Viewer r={r} t={t} lang={lang} /></section>
        <div className="space-y-4">
          {busy && busy !== 'sim' ? <div className="rounded-2xl border bg-white p-6 text-sm flex items-center gap-2" data-testid="analyzing"><Loader2 className="h-4 w-4 animate-spin" />{t('v4.analyzing')}</div> : (
            <><V7Card r={r} t={t} lang={lang} />
              {r?.abstain && <V6Card r={r} t={t} lang={lang} isCase={last?.kind === 'case'} />}
              <ResultCard r={r} t={t} lang={lang} />
              {r && !r.abstain && <V6Card r={r} t={t} lang={lang} isCase={last?.kind === 'case'} />}</>
          )}
          {err && <p className="text-sm text-destructive" data-testid="error">{t('v4.err', { e: err })}</p>}
          <SimulateCard r={r} t={t} lang={lang} />
        </div>
      </div>
      <section className="rounded-2xl border bg-white p-3 flex flex-wrap items-center gap-2" data-testid="bottom-bar">
        <label className="inline-flex items-center gap-2 rounded-xl bg-[#10243A] px-4 py-2.5 text-sm font-semibold text-white cursor-pointer hover:bg-[#16314f]">
          <Upload className="h-4 w-4" />{t('v4.upload')}
          <input ref={fileRef} type="file" multiple accept=".dcm,.dicom,.png,.jpg,.jpeg,.npz,.nii,.gz,application/dicom,image/*" className="hidden" onChange={(e) => onFiles(e.target.files)} data-testid="input-upload" />
        </label>
        <span className="text-[11px] text-muted-foreground">{t('v4.uploadHint')}</span>
        <label className="inline-flex items-center gap-1 text-xs" title={t('v4.presubHint')}>{t('v4.presub')}
          <select value={presub} onChange={(e) => setPresub(e.target.value as '' | 'yes' | 'no')} className="rounded border px-1 py-0.5" data-testid="select-presub">
            <option value="">{t('v4.presubAuto')}</option><option value="yes">{t('v4.presubYes')}</option><option value="no">{t('v4.presubNo')}</option>
          </select></label>
        <label className="inline-flex items-center gap-1 text-xs">{t('v4.view')}
          <select value={view} onChange={(e) => setView(e.target.value as '' | 'C' | 'S')} className="rounded border px-1 py-0.5" data-testid="select-view">
            <option value="">{t('v4.viewNone')}</option><option value="C">{t('v4.viewC')}</option><option value="S">{t('v4.viewS')}</option>
          </select></label>
        <label className="inline-flex items-center gap-1 text-xs rounded border border-dashed px-2 py-1 cursor-pointer" title={t('v7.secondHint')}>
          {second ? t('v7.secondSet', { n: second.name }) : t('v7.second')}
          <input type="file" accept=".dcm,.dicom,.npz,.nii,.gz,application/dicom" className="hidden" data-testid="input-second-view"
            onChange={async (e) => { const f = e.target.files?.[0]; setSecond(f ? { name: f.name, data_b64: toB64(await f.arrayBuffer()) } : null); }} />
        </label>
        {second && <button type="button" className="text-[11px] underline" onClick={() => setSecond(null)} data-testid="clear-second-view">{t('v7.clear')}</button>}
        <label className="inline-flex items-center gap-1 text-xs"><input type="text" inputMode="decimal" value={fps} onChange={(e) => setFps(e.target.value)} className="w-12 rounded border px-1 py-0.5" />{t('v4.fps')}</label>
        <span className="mx-1 h-6 w-px bg-[#E2EAF0]" />
        {cases.map((c, k) => (
          <button key={c.id} type="button" onClick={() => analyzeCase(c.id)} disabled={!!busy} data-testid={`case-${c.id}`} title={bt(c.title)}
            className="rounded-xl border px-3 py-2 text-left hover:border-[#087F8C] disabled:opacity-50">
            <div className="text-sm font-semibold text-[#10243A]">{t('v4.case', { n: k + 1 })}</div>
            <div className="text-[10px] text-muted-foreground max-w-[170px] truncate">{bt(c.title)}</div>
            <span className="mt-0.5 inline-block rounded bg-[#FFF4D6] px-1.5 text-[9px] font-bold text-[#8A6508]">{bt(c.data_type)}</span>
          </button>
        ))}
      </section>
      <details className="rounded-2xl border bg-white p-3 text-sm" data-testid="evidence-panel">
        <summary className="cursor-pointer font-semibold text-[#10243A]">{t('v4.evidence')}</summary>
        <div className="mt-2 flex flex-wrap items-end gap-3">
          <label className="text-xs">{t('v4.evViscosity')}<input type="text" inputMode="decimal" value={ev.rv} onChange={(e) => setEv({ ...ev, rv: e.target.value })} className="block w-28 rounded border px-2 py-1" data-testid="input-ev-viscosity" /></label>
          <label className="text-xs">{t('v4.evCrossover')}<input type="text" inputMode="decimal" value={ev.xr} onChange={(e) => setEv({ ...ev, xr: e.target.value })} className="block w-28 rounded border px-2 py-1" data-testid="input-ev-crossover" /></label>
          <button type="button" onClick={reanalyze} disabled={!last || !!busy} className="rounded-full bg-[#087F8C] px-4 py-1.5 text-xs font-semibold text-white disabled:opacity-50" data-testid="button-reanalyze">{t('v4.reanalyze')}</button>
        </div>
        <p className="mt-1 text-[11px] text-muted-foreground">{t('v4.evNote')}</p>
      </details>
    </div>
  );
}
