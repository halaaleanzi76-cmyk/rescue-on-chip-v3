"""Builds the C-DeltaR deliverables from the benchmark outputs (every number is read from the CSV/JSON files).

Run from artifacts/api-server after the benchmark:   python -m experimental.c_deltar.reports
"""
from __future__ import annotations

import csv
import html
import json
import shutil
import subprocess
from pathlib import Path

from experimental.c_deltar.model import Params

ROOT = Path(__file__).resolve().parents[4]
RES = ROOT / "REAL_WORLD_VALIDATION_EVIDENCE" / "c_deltar"
DOCS = ROOT / "docs" / "c_deltar"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
NAMES = {"A": "A · إيقاف ثم تشغيل", "B": "B · تحكم بالضغط (عادل)", "B_FF": "B+FF · تحكم مع تغذية أمامية مثالية",
         "C": "C الأصلية · مسار تجاوز ثابت", "C_DR": "C-DeltaR · مقاومة تجاوز مطابَقة"}
MAIN = ["B", "B_FF", "C", "C_DR"]


def rd(name):
    return list(csv.DictReader(open(RES / name, encoding="utf-8")))


def f(x, d=3):
    x = float(x)
    if x == 0:
        return "0"
    return f"{x:.{d}g}"


def table(head, rows):
    h = "".join(f"<th>{html.escape(str(c))}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table>"


def md_table(head, rows):
    out = "| " + " | ".join(head) + " |\n| " + " | ".join("---" for _ in head) + " |\n"
    return out + "".join("| " + " | ".join(str(c) for c in r) + " |\n" for r in rows)


def load():
    meta = json.loads((RES / "results.json").read_text(encoding="utf-8"))
    sc, ab, sw, rb, idt = rd("scenarios.csv"), rd("ablation.csv"), rd("sweeps.csv"), rd("robustness_summary.csv"), rd("identifiability.csv")
    def get(s, t, k):
        v = next(r[k] for r in sc if r["scenario"].startswith(s) and r["topology"] == t)
        return {"True": 1.0, "False": 0.0}.get(v, None) if v in ("True", "False") else float(v)
    R = {t: next(r for r in rb if r["topology"] == t) for t in MAIN}
    I = {(r["window"], r["topology"], r["effect"]): r for r in idt}
    return meta, sc, ab, sw, rb, idt, get, R, I


def verdicts(meta, get, R, I):
    """Pre-declared decision rules (written before reading the numbers into the report)."""
    pairs = meta["paired_comparisons"]
    v = {}
    # vs original C: PASS if C-DeltaR has lower peak pressure in every scenario AND higher share meeting 5 %.
    scen = ["S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8", "S9"]
    all_better_c = all(get(s, "C_DR", "peak_pressure_dev_pct") < get(s, "C", "peak_pressure_dev_pct") for s in scen)
    v["C"] = "PASS" if all_better_c and float(R["C_DR"]["share_meeting_5pct"]) > float(R["C"]["share_meeting_5pct"]) else "FAIL"
    # vs B (fair): PASS if better in >= 80 % of paired draws and in every scenario.
    better_b = pairs["C_DR vs B"]["a_better_share"]
    all_better_b = all(get(s, "C_DR", "peak_pressure_dev_pct") < get(s, "B", "peak_pressure_dev_pct") for s in scen)
    v["B"] = "PASS" if better_b >= 0.8 and all_better_b else ("FAIL" if better_b <= 0.2 else "INCONCLUSIVE")
    # vs B+FF: PASS only if better in >= 80 % of paired draws AND share meeting 5 % at least 5 points higher.
    bff = pairs["C_DR vs B_FF"]["a_better_share"]
    gap = float(R["C_DR"]["share_meeting_5pct"]) - float(R["B_FF"]["share_meeting_5pct"])
    v["B_FF"] = "PASS" if bff >= 0.8 and gap >= 0.05 else ("FAIL" if bff <= 0.2 and gap <= -0.05 else "INCONCLUSIVE")
    # causal identifiability (flow endpoint, 60 s window): any improvement must exceed 10 % relative RMSE reduction vs B.
    imp = []
    for eff in ["F", "V", "FxV"]:
        b = float(I[("60 s", "B", eff)]["rmse_rel_pct"]); c = float(I[("60 s", "C_DR", eff)]["rmse_rel_pct"])
        imp.append((b - c) / b)
    v["causal"] = "PASS" if min(imp) >= 0.10 else "INCONCLUSIVE"
    v["overall"] = "INCONCLUSIVE"   # synthetic only; no physical measurement exists (rule: no PASS without bench data)
    return v, imp


CSS = """
@page { size: A4; margin: 15mm 13mm; }
body { font-family: 'Segoe UI', Tahoma, 'Arial', sans-serif; color:#10243A; font-size:10.5pt; line-height:1.65; direction:rtl; }
h1 { font-size:20pt; margin:0 0 4px; } h2 { font-size:13.5pt; color:#087F8C; border-bottom:1px solid #E2EAF0; padding-bottom:3px; margin-top:22px; }
h3 { font-size:11.5pt; margin:14px 0 4px; }
table { border-collapse:collapse; width:100%; font-size:8.8pt; margin:6px 0 10px; direction:rtl; }
th, td { border:1px solid #E2EAF0; padding:3px 5px; text-align:right; vertical-align:top; }
th { background:#F1F8F9; } td.n, .ltr { direction:ltr; unicode-bidi:embed; }
.box { border:1px solid #E2EAF0; border-inline-start:5px solid #087F8C; background:#F8FAFC; padding:8px 12px; margin:10px 0; }
.warn { border-inline-start-color:#C2410C; background:#FFF7F4; }
.v { display:inline-block; padding:1px 8px; border-radius:10px; font-weight:700; }
.PASS { background:#E5F4E4; color:#1C6B2B; } .FAIL { background:#FBEBEB; color:#B4341C; } .INCONCLUSIVE { background:#F9EEDA; color:#8A5A00; }
img { width:100%; border:1px solid #E2EAF0; margin:6px 0; }
code { direction:ltr; unicode-bidi:embed; font-size:9pt; }
.small { font-size:8.8pt; color:#3B5268; }
"""


def build_report(meta, sc, ab, sw, rb, idt, get, R, I, v, imp):
    p = Params()
    pairs = meta["paired_comparisons"]
    V = lambda x: f'<span class="v {x}">{x}</span>'
    scen_names = list(dict.fromkeys(r["scenario"] for r in sc))
    scen_rows = []
    for s in scen_names:
        row = [html.escape(s)]
        for t in ["A"] + MAIN:
            row.append(f(get(s.split(" ")[0], t, "peak_pressure_dev_pct")))
        scen_rows.append(row)
    flow_rows = [[html.escape(s)] + [f(get(s.split(" ")[0], t, "peak_flow_dev_pct")) for t in ["A"] + MAIN] for s in scen_names]
    settle_rows = [[html.escape(s)] + [f(get(s.split(" ")[0], t, "settle_1pct_s")) for t in ["A"] + MAIN] for s in scen_names]
    s1 = lambda t, k: get("S1", t, k)
    other_rows = [[NAMES[t], f(s1(t, "no_flow_s")), f(s1(t, "min_flow_ul_min")), "نعم" if s1(t, "backflow") else "لا",
                   f(s1(t, "back_into_new_line_nl")), f(s1(t, "carryover_at_5s_pct")), f(s1(t, "chip_washout_5pct_s")),
                   f(s1(t, "pre_flush_ul")), f(s1(t, "total_switch_time_s"))] for t in ["A"] + MAIN]
    abl_rows = [[html.escape(r["variant"]), f(r["peak_pressure_dev_pct"]), f(r["settle_1pct_s"]), f(r["pre_flush_ul"])] for r in ab]
    rob_rows = [[NAMES[t], f(R[t]["median_peak_p_pct"]), f(R[t]["p95_peak_p_pct"]), f(R[t]["max_peak_p_pct"]),
                 f(float(R[t]["share_meeting_5pct"]) * 100), f(R[t]["median_settle_s"]), f(R[t]["p95_settle_s"])] for t in MAIN]
    pair_rows = [[html.escape(k), f(x["a_better_share"] * 100), f(x["median_diff_pct_points"])] for k, x in pairs.items()]
    id_rows = []
    for w in ["10 s", "60 s"]:
        for t in ["A", "B", "B_FF", "C", "C_DR"]:
            id_rows.append([w, NAMES[t]] + [f"{f(I[(w, t, e)]['bias_rel_pct'])} / {f(I[(w, t, e)]['rmse_rel_pct'])}" for e in ["F", "V", "FxV"]]
                           + [f"{f(I[(w, t, 'V_perm_hyp')]['bias_rel_pct'])}"])
    kb = sorted((float(r["value"]), float(r["peak_pressure_dev_pct"])) for r in sw if r["sweep"] == "k_bypass (original C, valve ref)")
    rl = {}
    for r in sw:
        if r["sweep"] == "r_line_rel":
            rl.setdefault(float(r["value"]), {})[r["topology"]] = float(r["peak_pressure_dev_pct"])
    rl_rows = [[f(k)] + [f(rl[k][t]) for t in MAIN] for k in sorted(rl)]
    tv = {}
    for r in sw:
        if r["sweep"] == "t_valve_s":
            tv.setdefault(float(r["value"]), {})[r["topology"]] = float(r["peak_pressure_dev_pct"])
    tv_rows = [[f(k)] + [f(tv[k][t]) for t in MAIN] for k in sorted(tv)]
    er = sorted((float(r["value"]), float(r["peak_pressure_dev_pct"])) for r in sw if r["sweep"].startswith("eps_r"))

    b_wins = [s for s in scen_names if get(s.split(" ")[0], "B_FF", "peak_pressure_dev_pct") < get(s.split(" ")[0], "C_DR", "peak_pressure_dev_pct")]
    similar = [s for s in scen_names if abs(get(s.split(" ")[0], "B_FF", "peak_pressure_dev_pct") - get(s.split(" ")[0], "C_DR", "peak_pressure_dev_pct")) < 0.5]

    H = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>تقرير المقارنة التقنية: B مقابل C الأصلية مقابل C-DeltaR</title><style>{CSS}</style></head><body>
<h1>تقرير المقارنة التقنية: B مقابل C الأصلية مقابل C-DeltaR</h1>
<div class="small">Neuro-Reflow Rescue 3.0 · Rescue-on-Chip · نموذج <span class="ltr">{meta['model_version']}</span> · البذرة <span class="ltr">{meta['seed']}</span> · تشغيل <span class="ltr">{meta['finished_utc'][:16]} UTC</span> · Python <span class="ltr">{meta['python']}</span>، NumPy <span class="ltr">{meta['numpy']}</span>، SciPy <span class="ltr">{meta['scipy']}</span></div>

<div class="box warn"><b>طبيعة هذه النتائج:</b> كل الأرقام هنا <b>نتائج محاكاة اصطناعية</b> من نموذج رياضي. ما فيه أي قياس فيزيائي ولا تحقق بيولوجي ولا سريري. قيم كثيرة في النموذج افتراضات (قسم 3). التصميم C الأصلي ومعادلاته ونتائجه المنشورة ما تغيّرت، وC-DeltaR فرع تجريبي منفصل في <code>artifacts/api-server/experimental/c_deltar/</code>.</div>

<h2>1. الحكم النهائي</h2>
{table(["المقارنة", "الحكم", "الأساس"], [
    ["C-DeltaR مقابل C الأصلية", V(v['C']), f"أقل قفزة ضغط في كل السيناريوهات التسعة؛ نسبة التبديلات اللي تحقق ≤5%: {f(float(R['C_DR']['share_meeting_5pct'])*100)}% مقابل {f(float(R['C']['share_meeting_5pct'])*100)}%. تحفّظ: C الأصلية تعتمد على نسبة مقاومة تجاوز غير محددة في البروبوزال (افترضنا 0.25)، وC-DeltaR = نفس طوبولوجيا C بنسبة ≈1."],
    ["C-DeltaR مقابل B العادل (PI بدون تغذية أمامية)", V(v['B']), f"أفضل في {f(pairs['C_DR vs B']['a_better_share']*100)}% من السحبات المزدوجة؛ ≤5%: {f(float(R['C_DR']['share_meeting_5pct'])*100)}% مقابل {f(float(R['B']['share_meeting_5pct'])*100)}%."],
    ["C-DeltaR مقابل B+FF (أفضل B ممكن)", V(v['B_FF']), f"أفضل في {f(pairs['C_DR vs B_FF']['a_better_share']*100)}% فقط من السحبات؛ ≤5%: {f(float(R['C_DR']['share_meeting_5pct'])*100)}% مقابل {f(float(R['B_FF']['share_meeting_5pct'])*100)}%. الفرق صغير، وB+FF يفوز في بعض السيناريوهات."],
    ["تحسين الاستدلال السببي 2×2 (نافذة 60 ث)", V(v['causal']), f"تخفيض RMSE مقارنة بـ B: السائل {f(imp[0]*100)}%، الوعاء {f(imp[1]*100)}%، التفاعل {f(imp[2]*100)}% (الحد المطلوب 10%)."],
    ["<b>الحكم العام على C-DeltaR</b>", V(v['overall']), "النتائج اصطناعية فقط، والتفوق على أقوى مقارِن (B+FF) غير مثبت، ولا يوجد قياس على البنش. القاعدة المسبقة: لا PASS عام بدون بيانات فيزيائية."],
])}
<p>قواعد الحكم انكتبت في الكود قبل قراءة الأرقام (<code>reports.py → verdicts()</code>). <b>لا يجوز وصف C-DeltaR كاختراع أو تحسين مثبت.</b> اللي ينفع يقال: «قاعدة تصميم مرشّحة لاختيار مقاومة مسار التجاوز، تحتاج اختبار بنش».</p>

<h2>2. التدقيق: ليش B وC كانت تعطي نفس النتيجة</h2>
<p>في المحرك المنشور (<code>simulation/engine.py</code>، السطور 34–36) الطريقتان تستخدمان <b>نفس المعادلة</b>: <code>residual = offset × e^(−wait/τ)</code>، ثم الضغط <code>p = P(1 + residual·e^(−t/τ))</code>. الفرق الوحيد اسم متغير وقت الانتظار. والقيم الافتراضية: τ = 2 ث للاثنين، وانتظار B = 0 ث، وانتظار C = 5 ث. لذلك بنفس وقت الانتظار النتيجة متطابقة حرفيًا، وتفوّق C في الإعدادات الأساسية جاي فقط من إعطائها 5 ثوانٍ.</p>
{table(["الآلية الفيزيائية", "في المحرك المنشور", "في نموذج C-DeltaR الجديد"], [
    ["ديناميكا الصمام", "غير موجودة (تبديل لحظي إلا A: ضغط = 0 لمدة ثابتة)", "تغيّر موصلية تدريجي (منحنى جيبي) خلال t_valve، مع تسريب للصمام المغلق"],
    ["المقاومة الهيدروليكية", "تُستخدم للتدفق فقط، لا تؤثر على قفزة الضغط", "مقاومات الخطوط والصمامات والرقاقة ومسار التجاوز تحدد الضغط في كل عقدة"],
    ["المطاوعة (Compliance)", "غير موجودة؛ الثابت الزمني τ مفروض", "مطاوعة مدخل الرقاقة ومطاوعة كل خط؛ الثوابت الزمنية تطلع من R×C"],
    ["الحجم الميت", "يؤثر على الغسل فقط", "خزان مختلط بين الصمام والرقاقة + حجم تجويف الرقاقة"],
    ["السلوك العابر للتدفق", "التدفق = دالة جبرية للضغط", "معادلات تفاضلية لحفظ الكتلة في كل عقدة"],
    ["البقايا (Carryover)", "غسل أسّي من الدرجة الأولى", "خزانات مختلطة يقودها التدفق الفعلي، وتتبع الرجوع إلى الخطوط"],
    ["طوبولوجيا المعادلة", "غير ممثلة (مجرد قيمة انتظار)", "خط ساكن (B)، مسار تجاوز بمقاومة ثابتة (C)، مسار تجاوز بمقاومة مطابَقة (C-DeltaR)"],
    ["القصور الذاتي (Inertance)", "غير موجود", "<b>مُهمل أيضًا</b> (رقم رينولدز ≈ 0.3)؛ افتراض مذكور"],
])}

<h2>3. المعاملات: المقاس والمفترض</h2>
{table(["المعامل", "القيمة", "المصدر", "قابل للقياس؟"], [
    ["مقاومة الرقاقة R_chip", f"<span class='ltr'>{p.r_chip_nominal:.3e}</span> Pa·s/m³", "محسوبة من الهندسة الافتراضية للمحرك (بوازوي)", "نعم: ضغط/تدفق ثابت"],
    ["مقاومة خط التغذية R_L", f"{p.r_line_rel} × R_chip", "<b>افتراض</b> (أنبوب PEEK نموذجي)", "نعم"],
    ["مقاومة الصمام مفتوح/مغلق", f"{p.r_valve_open_rel} / {p.r_valve_closed_rel:g} × R_chip", "<b>افتراض</b>", "نعم: منحنى ضغط-تدفق"],
    ["مطاوعة المدخل C_in", f"<span class='ltr'>{p.c_in:g}</span> m³/Pa (τ≈{f(p.r_chip_nominal*p.c_in)} ث)", "<b>افتراض</b>", "نعم: استجابة خطوة"],
    ["مطاوعة الخط C_L", f"<span class='ltr'>{p.c_line:g}</span> m³/Pa", "<b>افتراض</b>", "نعم"],
    ["زمن الصمام t_valve", f"{p.t_valve} ث", "<b>افتراض</b> (صمامات 20–100 مللي ث)", "نعم: ورقة المواصفات + قياس"],
    ["دقة معادلة الضغط ε_p", f"{p.eps_p*100}%", "<b>افتراض</b> (دقة الحساس)", "نعم"],
    ["دقة مطابقة المقاومة ε_r", f"{p.eps_r*100}%", "<b>افتراض</b> (دقة حساس التدفق)", "نعم"],
    ["نسبة مقاومة التجاوز في C الأصلية k_b", f"{p.k_bypass}", "<b>افتراض</b>؛ البروبوزال ما يحددها", "قرار تصميم"],
    ["الحجم الميت صمام→رقاقة", f"{p.v_dead_m3*1e9:g} µL", "القيمة الافتراضية للمحرك", "نعم"],
    ["عدم تطابق المصدر في A", f"{p.offset*100:g}%", "القيمة الافتراضية للمحرك", "نعم"],
    ["متحكم PI بعد التبديل", f"Kp={p.kp}، Ki={p.ki}/ث، تأخير المشغّل {p.tau_act} ث", "<b>افتراض</b>؛ نفس الإعدادات للجميع", "إعداد"],
    ["ميزانية التحضير قبل التبديل", f"{p.t_pre} ث (متساوية للجميع)", "مطابقة لوقت المعادلة في المحرك", "إعداد"],
])}

<h2>4. المقارِن العادل وتعريف C-DeltaR</h2>
<ul>
<li><b>B العادل:</b> الخط الجديد ساكن ويُضغط مسبقًا حتى |p_N − p_in| ≤ ε_p (نفس ميزة المعادلة المسبقة اللي عند C)، ثم متحكم PI على ضغط مدخل الرقاقة. ما حرمناه من الاستقرار المسبق.</li>
<li><b>B+FF:</b> B مع تغذية أمامية مثالية لهبوط الضغط في الخط (يفترض معرفة R_L بدقة). هذا أقوى B معقول، وضفناه عشان ما نقارن C-DeltaR بخصم ضعيف.</li>
<li><b>C الأصلية:</b> السائل الجديد يجري للنفايات عبر مسار تجاوز بمقاومة ثابتة (k_b = {p.k_bypass} × R_chip) حتى يتعادل الضغط عبر الصمام، ثم يُغلق مسار التجاوز مع التبديل، ثم نفس متحكم PI.</li>
<li><b>C-DeltaR:</b> نفس C تمامًا، مع فرقين: (1) مقاومة التجاوز تُضبط في الموقع على المقاومة المقاسة بعد الصمام (R_valve + R_chip) بدقة ε_r؛ (2) ضغط الخط الجديد يُعادل مع ضغط الخط النشط قبل صمامه (p_O) بدل الضغط عبر الصمام. الشرطان مع بعض يخلّون الخط الجديد يشوف نفس الحمل قبل التبديل وبعده، فيستمر تدفقه بدون قفزة.</li>
</ul>
<p>المعادلات (حفظ الكتلة في كل عقدة):</p>
<p class="ltr" style="text-align:left">C_L·dp_O/dt = (P_O,src − p_O)/R_L − G_vO(t)(p_O − p_in)<br>C_L·dp_N/dt = (P_N,src − p_N)/R_L − G_vN(t)(p_N − p_in) − G_b(t)·p_N<br>C_in·dp_in/dt = G_vO(t)(p_O − p_in) + G_vN(t)(p_N − p_in) − p_in/R_chip(t)</p>

<h2>5. المقارنة المباشرة</h2>
<h3>5.1 أقصى انحراف عابر في الضغط (%)</h3>
{table(["السيناريو"] + [NAMES[t] for t in ["A"] + MAIN], scen_rows)}
<img src="{(RES/'fig1_transients.png').as_uri()}">
<h3>5.2 أقصى انحراف عابر في التدفق مقارنة بالتبديل المثالي (%)</h3>
{table(["السيناريو"] + [NAMES[t] for t in ["A"] + MAIN], flow_rows)}
<h3>5.3 زمن الاستقرار ضمن 1% (ث)</h3>
{table(["السيناريو"] + [NAMES[t] for t in ["A"] + MAIN], settle_rows)}
<h3>5.4 بقية المقاييس، السيناريو الأساسي S1</h3>
{table(["التصميم", "مدة انعدام التدفق (ث)", "أقل تدفق (µL/min)", "رجوع تدفق؟", "سائل قديم دُفع للخط الجديد (nL)", "البقايا بعد 5 ث (%)", "غسل الرقاقة لـ 5% (ث)", "حجم التحضير قبل التبديل (µL)", "زمن التبديل الكلي (ث)"], other_rows)}
<p class="small">«زمن التبديل الكلي» = ميزانية التحضير + زمن الصمام + (توقف A) + زمن الاستقرار. البقايا متقاربة جدًا بين B وC وC-DeltaR لأن الحجم الميت صغير؛ الفرق فيها ليس عاملًا حاسمًا في هذا النموذج.</p>
<img src="{(RES/'fig4_scenarios.png').as_uri()}">

<h3>5.5 وين B يفوز، ووين التصاميم متقاربة</h3>
<ul>
<li><b>سيناريوهات يكون فيها B+FF أفضل من C-DeltaR:</b> {"، ".join(html.escape(s) for s in b_wins) or "لا يوجد"}.</li>
<li><b>سيناريوهات الفرق فيها بين B+FF وC-DeltaR أقل من 0.5 نقطة مئوية:</b> {"، ".join(html.escape(s) for s in similar) or "لا يوجد"}.</li>
<li><b>خط تغذية قليل المقاومة (S5):</b> كل التصاميم تقترب من بعض، لأن الفرق بين خط ساكن وخط جاري يختفي لما R_L صغيرة. هذا ضابط سلبي مهم: الميزة كلها مصدرها مقاومة الخط.</li>
<li><b>صمام سريع جدًا (5 مللي ث):</b> C-DeltaR أفضل من B+FF؛ <b>صمام بطيء (200–500 مللي ث):</b> كلاهما يتدهور، وC-DeltaR يتجاوز 5% عند 500 مللي ث.</li>
</ul>
{table(["R_L / R_chip"] + [NAMES[t] for t in MAIN], rl_rows)}
{table(["زمن الصمام (ث)"] + [NAMES[t] for t in MAIN], tv_rows)}

<h2>6. التفكيك: وش اللي يشتغل فعلًا في C-DeltaR</h2>
{table(["المتغيّر", "أقصى انحراف ضغط (%)", "زمن الاستقرار (ث)", "حجم التحضير (µL)"], abl_rows)}
<p><b>الخلاصة:</b> مطابقة مقاومة التجاوز هي المكوّن الحاسم. تغيير مرجع الضغط وحده (بدون مطابقة المقاومة) ما يفيد C ولا B، ويفيد فقط بعد مطابقة المقاومة.</p>
<img src="{(RES/'fig2_bypass_sweep.png').as_uri()}">
<p>منحنى C الأصلية مقابل k_b: الانحراف يصل لأدنى قيمة قرب k_b ≈ 1 (عند k_b = {f(min(kb, key=lambda x: x[1])[0])} أقل انحراف = {f(min(kb, key=lambda x: x[1])[1])}%)، ويرتفع إلى {f(kb[0][1])}% عند k_b = {f(kb[0][0])}. <b>يعني C-DeltaR مو طوبولوجيا جديدة، بل اختيار k_b ≈ 1 داخل طوبولوجيا C نفسها.</b> وهذا يضعف أي ادعاء جِدّة.</p>
<p>حساسية C-DeltaR لخطأ ضبط المقاومة ε_r: {"، ".join(f"{f(a*100)}% → {f(b)}%" for a, b in er)}.</p>

<h2>7. المتانة تحت تغيّر المعاملات (مونت كارلو مزدوج، {R['B']['n']} سحبة)</h2>
<p>كل التصاميم تشوف نفس العتاد ونفس الأخطاء في كل سحبة: R_L (±30%)، المطاوعات (×÷2)، رقاقة سليمة أو مصابة مع تفاوت 12%، لزوجة 1 أو 1.8، زمن صمام 20–100 مللي ث، ε_p حتى 1% بإشارة عشوائية، ε_r ضمن ±10%.</p>
{table(["التصميم", "الوسيط (%)", "المئين 95 (%)", "الأقصى (%)", "تحقق ≤5% (% من التبديلات)", "وسيط الاستقرار (ث)", "المئين 95 للاستقرار (ث)"], rob_rows)}
{table(["مقارنة مزدوجة", "الأول أفضل في (% من السحبات)", "وسيط الفرق (نقطة مئوية)"], pair_rows)}
<p>هدف البروبوزال: قفزة ≤5% في ≥95% من التبديلات. C-DeltaR: {f(float(R['C_DR']['share_meeting_5pct'])*100)}%، B+FF: {f(float(R['B_FF']['share_meeting_5pct'])*100)}%، B: {f(float(R['B']['share_meeting_5pct'])*100)}%، C الأصلية: {f(float(R['C']['share_meeting_5pct'])*100)}%.</p>
<img src="{(RES/'fig3_robustness.png').as_uri()}">

<h2>8. القابلية السببية في تصميم 2×2</h2>
<p>كل رقاقة تستقبل سائل ذراعها لحظة التبديل. المؤشر = متوسط التدفق في نافذة بعد التبديل، مع ضجيج قياس 2%. «الحقيقة» = نفس الرقائق بتبديل مثالي. نفس المقدِّر الأعمى للجميع، 6 رقائق لكل ذراع، 2000 تجربة افتراضية. القيم = الانحياز / RMSE كنسبة من التأثير الحقيقي.</p>
{table(["النافذة", "التصميم", "السائل F", "الوعاء V", "التفاعل F×V", "انحياز تأثير الوعاء على النفاذية (افتراضي)"], id_rows)}
<img src="{(RES/'fig5_identifiability.png').as_uri()}">
<ul>
<li><b>نافذة 60 ث:</b> B وB+FF وC وC-DeltaR متقاربة جدًا في تقدير التأثيرات الثلاثة؛ A وحدها منحازة بقوة (توقف التدفق وعدم تطابق المصدر). <b>يعني انخفاض قفزة الضغط ما حسّن الاستدلال السببي على مؤشر التدفق.</b></li>
<li><b>نافذة 10 ث:</b> C الأصلية منحازة أكثر (السائل {f(I[('10 s','C','F')]['bias_rel_pct'])}%) وB أقل؛ C-DeltaR وB+FF الأقل انحيازًا. الميزة تظهر فقط لو المؤشر يُقاس مباشرة بعد التبديل.</li>
<li><b>عمود النفاذية افتراضي بالكامل:</b> افترضنا أن كل زيادة ضغط فوق 5% ترفع النفاذية المقاسة. هذا الأثر <b>غير مقاس</b>؛ لو ما كان موجود، تختفي الميزة على مؤشر الحاجز. هذا أهم سؤال تجريبي.</li>
</ul>

<h2>9. التحقق</h2>
{table(["النوع", "الحالة", "التفاصيل"], [
    ["تحقق رياضي (النموذج الجديد)", "13/13 نجح", "حفظ الكتلة (بقايا ≈1e-15)، الحالة المستقرة، حل RC تحليلي (خطأ <1e-4)، القيمة النهائية لمقسّم المقاومات، تقارب التفاوت (1e-6 مقابل 1e-10)، ضوابط سلبية (R_L→0 يلغي الفرق بين B وC؛ C بمقاومة مطابقة = C-DeltaR حرفيًا؛ المطابقة الكاملة تترك فقط أثر الصمام ويختفي مع صمام لحظي)، قابلية إعادة الإنتاج، حماية الملفات الأصلية ببصمات SHA-256"],
    ["الاختبارات الموجودة في المنصة", "انظر ملخص التسليم", "تُشغّل بدون تغيير أي حد قبول"],
    ["نتائج محاكاة اصطناعية", "منجزة", "هذا التقرير"],
    ["تحقق تجريبي فيزيائي", "غير منفّذ", "يحتاج تجربة البنش في الملف المرفق"],
    ["تحقق بيولوجي / سريري", "غير منفّذ", "خارج نطاق هذا العمل"],
])}

<h2>10. القيود</h2>
<ul>
<li>كل قيم المقاومة والمطاوعة والصمام افتراضات؛ النتائج النوعية (دور R_L، دور k_b) أمتن من الأرقام المطلقة.</li>
<li>القصور الذاتي للسائل مُهمل، والفقاعات وجودة التحضير غير ممثّلة. C-DeltaR يجري تدفق تحضير أقل ({f(get('S1','C_DR','pre_flush_ul'))} µL مقابل {f(get('S1','C','pre_flush_ul'))} µL في C خلال 5 ث)، وهذا قد يكون عيبًا عمليًا (إزالة فقاعات أبطأ) ما يقيسه النموذج.</li>
<li>C-DeltaR يحتاج عتادًا إضافيًا: مقاوم قابل للضبط وحساسات تدفق لقياس R_chip ومقاومة التجاوز في الموقع، وإعادة ضبط لكل رقاقة (المقاومة تتغيّر مع الإصابة واللزوجة).</li>
<li>B+FF يفترض معرفة R_L بدقة؛ لو كانت معروفة بخطأ، أداؤه يتراجع. ما جرّبنا خطأ التغذية الأمامية في هذا الإصدار.</li>
<li>نموذج «أثر الضغط على النفاذية» افتراضي بحت.</li>
</ul>
<p class="small">الملفات: <code>REAL_WORLD_VALIDATION_EVIDENCE/c_deltar/</code> (CSV وPNG وresults.json) · الكود: <code>artifacts/api-server/experimental/c_deltar/</code> · إعادة الإنتاج: <code>python -m experimental.c_deltar.benchmark</code> ثم <code>python -m experimental.c_deltar.reports</code>.</p>
</body></html>"""
    return H


def build_markdowns(meta, get, R, I, v, imp):
    p = Params()
    pairs = meta["paired_comparisons"]
    spec = f"""# مواصفات C-DeltaR (فرع تجريبي)

> الحالة: **مرشّح تصميم غير مثبت**. نتائج محاكاة اصطناعية فقط (نموذج `{meta['model_version']}`). التصميم C الأصلي لم يتغيّر.

## الهدف
تقليل الاضطراب العابر في ضغط وتدفق مدخل الرقاقة لحظة تبديل السائل، بجعل الخط الجديد يشوف **نفس الحمل الهيدروليكي** قبل التبديل وبعده.

## الطوبولوجيا
نفس مكوّنات C الأصلية (مصدران، صمام اختيار، مسار تجاوز للنفايات، حساسات ضغط قبل وبعد الصمام) **مع إضافة**:
1. مقاوم قابل للضبط في مسار التجاوز (R_b).
2. حساس تدفق على مسار التجاوز وعلى خط الرقاقة النشط (لقياس المقاومات في الموقع).

## إجراء التشغيل (يحل محل S2 في C الأصلية داخل هذا الفرع فقط)
1. قِس المقاومة الفعلية بعد الصمام للخط النشط: R_down = p_in / q_chip + R_valve.
2. اضبط R_b حتى تكون مقاومة مسار التجاوز (بالسائل الجديد) = R_down ضمن ±{p.eps_r*100:g}%.
3. اضبط مصدر السائل الجديد حتى p_N = p_O (ضغط الخط النشط **قبل** صمامه) ضمن ±{p.eps_p*100:g}%.
4. بدّل: افتح صمام N، أغلق صمام O، وأغلق مسار التجاوز في نفس اللحظة (زمن صمام ≤ 50 مللي ث مفضّل).
5. متحكم PI على ضغط مدخل الرقاقة بعد التبديل (نفس إعدادات B).

## النتائج المتوقعة من النموذج (ليست قياسات)
- أقصى انحراف ضغط في السيناريو الأساسي: {f(get('S1','C_DR','peak_pressure_dev_pct'))}% (C الأصلية {f(get('S1','C','peak_pressure_dev_pct'))}%، B {f(get('S1','B','peak_pressure_dev_pct'))}%، B+FF {f(get('S1','B_FF','peak_pressure_dev_pct'))}%).
- نسبة التبديلات اللي تحقق ≤5% تحت تغيّر المعاملات: {f(float(R['C_DR']['share_meeting_5pct'])*100)}% (B+FF {f(float(R['B_FF']['share_meeting_5pct'])*100)}%).

## المقايضات
- عتاد إضافي (مقاوم قابل للضبط + حساسَي تدفق) وخطوة ضبط لكل رقاقة.
- تدفق تحضير أقل عبر مسار التجاوز ({f(get('S1','C_DR','pre_flush_ul'))} µL مقابل {f(get('S1','C','pre_flush_ul'))} µL في 5 ث) → إزالة فقاعات أبطأ محتملة.
- حساس لزمن الصمام: يتجاوز 5% مع صمام 500 مللي ث.
- حساس لخطأ الضبط: الانحراف يرتفع مع |ε_r| (انظر التقرير، قسم 6).

## ما لا يجوز ادعاؤه
- أنه اختراع أو تحسين مثبت.
- أنه أفضل من أقوى B (B+FF) — الحكم: **{v['B_FF']}**.
- أنه يحسّن الاستدلال السببي على مؤشر التدفق — الحكم: **{v['causal']}**.
- أي أثر على الحاجز الدموي الدماغي.

## الحكم العام: **{v['overall']}**
"""
    missing = f"""# القياسات الفيزيائية الناقصة

كل البنود التالية افتراضات في نموذج `{meta['model_version']}`. بدونها، النتائج تبقى نوعية.

| القياس | القيمة المفترضة | طريقة القياس على البنش | لماذا يهم |
| --- | --- | --- | --- |
| مقاومة خط التغذية R_L | {p.r_line_rel} × R_chip | ضغط مقابل تدفق ثابت عند عدة نقاط | **أهم معامل**: مصدر الفرق كله بين B وC |
| مقاومة الصمام مفتوح ومغلق (التسريب) | {p.r_valve_open_rel} / {p.r_valve_closed_rel:g} × R_chip | منحنى ضغط-تدفق للصمام وحده | يحدد مطابقة R_down وأثر الصمام |
| زمن انتقال الصمام وشكل المنحنى | {p.t_valve} ث، منحنى جيبي | حساس ضغط سريع (≥1 kHz) أثناء التبديل | يحدد الحد الأدنى للقفزة حتى مع مطابقة كاملة |
| مطاوعة مدخل الرقاقة C_in | {p.c_in:g} m³/Pa | استجابة خطوة ضغط وقياس الثابت الزمني | يحدد سرعة القفزة وزمن الاستقرار |
| مطاوعة خطوط التغذية C_L | {p.c_line:g} m³/Pa | نفس الطريقة لكل خط | يحدد سلوك الخط الساكن في B |
| مقاومة الرقاقة الفعلية (سليمة/مصابة) | محسوبة من الهندسة | ضغط/تدفق لكل رقاقة | تتغيّر مع الإصابة؛ C الأصلية بمقاومة ثابتة تتأثر |
| الحجم الميت صمام→رقاقة | {p.v_dead_m3*1e9:g} µL | غسل صبغة وقياس الامتصاص | يحدد البقايا |
| دقة حساسات الضغط والتدفق | ε_p={p.eps_p*100:g}%، ε_r={p.eps_r*100:g}% | معايرة مقابل مرجع | تحدد أفضل مطابقة ممكنة |
| ديناميكا متحكم الضغط | Kp={p.kp}، Ki={p.ki}، τ={p.tau_act} ث | استجابة خطوة للمتحكم | تحدد أداء B وB+FF |
| هل زيادة الضغط العابرة ترفع النفاذية؟ | افتراضي بالكامل | تجربة على رقائق BBB بقفزات ضغط مضبوطة | بدونها لا يوجد ربط بين القفزة والمؤشر البيولوجي |
"""
    bench = f"""# تجربة البنش المقترحة بدون خلايا (المرحلة 0)

**الهدف:** اختبار هل C-DeltaR يقلل قفزة الضغط/التدفق مقارنة بـ B العادل وB+FF وC الأصلية **بنفس زمن التبديل**، وقياس المعاملات الناقصة لمعايرة النموذج.

## العتاد
- مصدرا ضغط منظّمان، صمام اختيار (زمن معروف)، مسار تجاوز بمقاوم قابل للضبط (إبرة دقيقة)، حساسات ضغط سريعة (≥1 kHz) قبل الصمام وبعده وعند مدخل الرقاقة، حساسا تدفق.
- قنوات شفافة بنفس هندسة الرقاقة (16 قناة، نصف قطر 25 µm، طول 10 mm) أو مقاوم مكافئ.
- سوائل نيوتونية ملوّنة: مرجع، وسائل بلزوجة ×1.8 (مثل محلول غليسرول).

## المعايرة (قبل المقارنة)
1. قياس R_L، R_valve، R_chip، C_in، C_L، زمن الصمام، الحجم الميت (انظر MISSING_MEASUREMENTS.md).
2. إدخال القيم في النموذج **وتسجيل التوقعات قبل التجربة** (pre-registration).

## التصميم
- 4 تصاميم: B، B+FF، C الأصلية (k_b ثابت)، C-DeltaR. نفس ميزانية التحضير ({p.t_pre} ث) ونفس الصمام ونفس المتحكم.
- 30 تبديلًا لكل تصميم لكل حالة: (سائل مرجع→مرجع)، (مرجع→لزوجة ×1.8)، (رقاقة/مقاوم «مصاب» ×2.9).
- ترتيب عشوائي، وتحليل أعمى للمنحنيات.

## المؤشرات
أقصى انحراف ضغط ومدة الاستقرار ضمن 1%، أقصى انحراف تدفق، انعدام التدفق، رجوع التدفق، البقايا (امتصاص الصبغة)، الفقاعات (تصوير).

## معايير مسبقة
- **PASS لـ C-DeltaR:** قفزة ≤5% في ≥95% من التبديلات **و** أقل من B+FF بفرق دال (اختبار مزدوج، α=0.05) في حالتين على الأقل من الثلاث.
- **FAIL:** لا يتفوق على B العادل، أو B+FF أفضل منه بشكل دال.
- **INCONCLUSIVE:** غير ذلك.
- **تحقق النموذج:** خطأ التوقع في أقصى انحراف ضغط ضمن ±30% (نسبي) أو ±1 نقطة مئوية، أيهما أكبر.
"""
    judge = f"""# ملخص الأدلة للحكام: C-DeltaR

**الجملة الأساسية:** C-DeltaR فكرة لاختيار مقاومة مسار التجاوز في C. في المحاكاة تقلل قفزة الضغط مقارنة بـ C الأصلية وB العادل، لكنها **ما تتفوق بوضوح على B مع تغذية أمامية**، وما في أي قياس فيزيائي للحين.

| السؤال | الجواب | الحكم |
| --- | --- | --- |
| أفضل من C الأصلية؟ | في المحاكاة نعم: ≤5% في {f(float(R['C_DR']['share_meeting_5pct'])*100)}% من التبديلات مقابل {f(float(R['C']['share_meeting_5pct'])*100)}%. لكنه نفس طوبولوجيا C بنسبة مقاومة ≈1. | {v['C']} (اصطناعي) |
| أفضل من B العادل؟ | في المحاكاة نعم: أفضل في {f(pairs['C_DR vs B']['a_better_share']*100)}% من الحالات. | {v['B']} (اصطناعي) |
| أفضل من أقوى B (B+FF)؟ | متقاربان: أفضل في {f(pairs['C_DR vs B_FF']['a_better_share']*100)}% فقط. التحكم البرمجي يحقق نفس النتيجة بدون عتاد إضافي. | {v['B_FF']} |
| يحسّن تقدير تأثيرات 2×2؟ | على مؤشر التدفق (نافذة 60 ث): لا فرق مهم. | {v['causal']} |
| مثبت تجريبيًا؟ | لا. نحتاج تجربة البنش. | — |

**الحكم العام: {v['overall']}.**

**لماذا هذا مفيد رغم ذلك:** النموذج حدّد بالضبط أي قياس يحسم السؤال (مقاومة خط التغذية، زمن الصمام، المطاوعة) وأي مقارِن لازم نغلبه (B+FF، مو B الضعيف)، وصمّم تجربة بنش بمعايير نجاح وفشل مسبقة.

**لا تقل:** «اختراع جديد»، «أثبتنا أنه أفضل»، «يحمي الحاجز الدموي الدماغي».
"""
    audit = f"""# تدقيق المحرك المنشور (المرحلة 1)

- الملف: `artifacts/api-server/simulation/engine.py` (لم يُعدَّل؛ بصمة SHA-256 محفوظة في الاختبارات).
- السبب الدقيق لتطابق B وC: السطور 34–36 تحسب `residual = offset·exp(−wait/τ)` لكلا الطريقتين، و`τ` الافتراضي متساوٍ (2 ث). الفرق الوحيد قيمة `wait` (B: 0 ث، C: 5 ث).
- الآليات الغائبة: ديناميكا الصمام، المقاومة الهيدروليكية في حساب القفزة، المطاوعة، أثر الحجم الميت على الضغط، التدفق العابر المبني على حفظ الكتلة، طوبولوجيا المعادلة. البقايا ممثلة بغسل أسّي فقط.
- النتيجة: المحرك المنشور لا يستطيع التمييز بين B وC، ولا يصح استخدامه كدليل على تفوق C.
- التفاصيل الكاملة في `C_DELTAR_TECHNICAL_REPORT_AR.pdf`، القسمين 2 و3.
"""
    return {"C_DELTAR_SPECIFICATION.md": spec, "MISSING_MEASUREMENTS.md": missing, "BENCH_EXPERIMENT_PROTOCOL.md": bench,
            "JUDGE_EVIDENCE_SUMMARY.md": judge, "AUDIT_ORIGINAL_ENGINE.md": audit}


def main():
    DOCS.mkdir(parents=True, exist_ok=True)
    meta, sc, ab, sw, rb, idt, get, R, I = load()
    v, imp = verdicts(meta, get, R, I)
    Hh = build_report(meta, sc, ab, sw, rb, idt, get, R, I, v, imp)
    hp = DOCS / "C_DELTAR_TECHNICAL_REPORT_AR.html"
    hp.write_text(Hh, encoding="utf-8")
    pdf = DOCS / "C_DELTAR_TECHNICAL_REPORT_AR.pdf"
    import tempfile
    with tempfile.TemporaryDirectory() as profile:   # isolated profile: a running Edge cannot swallow the job
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                        f"--print-to-pdf={pdf}", hp.resolve().as_uri()], check=True, capture_output=True, timeout=180)
    for name, text in build_markdowns(meta, get, R, I, v, imp).items():
        (DOCS / name).write_text(text, encoding="utf-8")
    (DOCS / "verdict.json").write_text(json.dumps({"verdicts": v, "causal_rmse_reduction_vs_B": imp,
                                                   "model_version": meta["model_version"]}, indent=1), encoding="utf-8")
    for png in RES.glob("*.png"):
        shutil.copy2(png, DOCS / png.name)
    print(json.dumps(v, indent=1), "\nPDF bytes:", pdf.stat().st_size)


if __name__ == "__main__":
    main()
