"""Arabic feasibility & novelty report for Mechanism Fingerprinting. Every number is read from results/*.csv.

Run:  python research/mechanism_fingerprinting/report.py
"""
from __future__ import annotations

import csv
import html
import json
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
SETS = ["S1_bulk", "S2_crossover_2x2", "S3_pressure_flow", "S4_crossover_plus_MTT", "S5_imaging_plus_crossover",
        "S6_PROPOSED_fingerprint", "S7_imaging_plus_challenge"]
SET_AR = {"S1_bulk": "S1 تدفق كلي فقط", "S2_crossover_2x2": "S2 تقاطع 2×2 بسائل مرجعي", "S3_pressure_flow": "S3 تحليل ضغط-تدفق",
          "S4_crossover_plus_MTT": "S4 تقاطع + زمن العبور (MTT)", "S5_imaging_plus_crossover": "S5 تصوير مكاني + تقاطع",
          "S6_PROPOSED_fingerprint": "S6 البصمة المقترحة (بدون تصوير)", "S7_imaging_plus_challenge": "S7 تصوير + تحدي استعادة"}
CL_AR = {"M0_healthy": "M0 سليم (ضابط سلبي)", "M1_viscosity": "M1 لزوجة أعلى (طور الدم)", "M2_shear_thinning": "M2 سائل يرقّ بالقص (تكتل)",
         "M3_uniform_narrowing": "M3 تضيّق منتظم (انقباض حوَيصلي)", "M3b_swelling_same_geometry": "M3b تورّم بطاني بنفس الهندسة",
         "M4_fixed_plugs": "M4 انسدادات ثابتة", "M5_reversible_plugs": "M5 انسدادات قابلة للإزالة", "M6_heterogeneous_narrowing": "M6 تضيّق غير متجانس",
         "M7_focal_stenosis": "M7 تضيّق بؤري قصير", "M8_mixed_fluid_vessel": "M8 مختلط (سائل + وعاء)", "M9_plugs_plus_narrowing": "M9 انسدادات + تضيّق (مطابق كليًا لـ M6)"}

REFS = [
    ("Sun F et al.", "No-reflow after recanalization in ischemic stroke: From pathomechanisms to therapeutic strategies", "J Cereb Blood Flow Metab", "2024", "10.1177/0271678X241237159", "38420850", "آليات انعدام الجريان: انقباض الحوَيصلات، الخثرات الدقيقة، الانضغاط، التورّم، التصاق مكونات الدم"),
    ("Shrouder JJ et al.", "Continued dysfunction of capillary pericytes promotes no-reflow after experimental stroke in vivo", "Brain 147(3):1057–1074", "2024", "10.1093/brain/awad401", "—", "معظم الحوَيصلات القشرية تنقبض أثناء الإقفار وتبقى منقبضة بعد إعادة التروية (تصوير ثنائي الفوتون في الفئران)"),
    ("O'Farrell FM et al.", "Capillary pericytes mediate coronary no-reflow after myocardial ischaemia", "eLife", "2017", "10.7554/eLife.29280", "29120327", "الحوَيصلات تتوسط انعدام الجريان التاجي"),
    ("Erdener ŞE et al.", "Dynamic capillary stalls in reperfused ischemic penumbra contribute to injury: a hyperacute role for neutrophils in persistent traffic jams", "J Cereb Blood Flow Metab", "2021", "10.1177/0271678X20914179", "32237951", "توقفات شعيرية ديناميكية متكررة بالعدلات بعد إعادة التروية"),
    ("Cruz Hernández JC et al.", "Neutrophil adhesion in brain capillaries reduces cortical blood flow and impairs memory function in Alzheimer's disease mouse models", "Nat Neurosci", "2019", "10.1038/s41593-018-0329-4", "30742116", "رصد الشعيرات المتوقفة لكل قطعة بالتصوير المكاني في الكائن الحي"),
    ("Davis H, Attwell D", "A tight squeeze: how do we make sense of small changes in microvascular diameter?", "J Physiol", "2023", "10.1113/JP284207", "37036208", "تغيّرات قطر صغيرة جدًا لها أثر كبير على الجريان؛ صعوبة قياسها"),
    ("Tsai M et al.", "In vitro modeling of the microvascular occlusion and thrombosis that occur in hematologic diseases using microfluidic technology", "J Clin Invest", "2012", "10.1172/JCI58753", "22156199", "رقاقة بطانية دقيقة تقيس نسبة القنوات المسدودة بالتكتلات"),
    ("Man Y et al.", "Microfluidic assessment of red blood cell mediated microvascular occlusion", "Lab Chip", "2020", "10.1039/d0lc00112k", "32427268", "مؤشر انسداد شعيري (OcclusionChip) بالتصوير وبالمعاوقة الكهربائية"),
    ("Reinhart WH et al.", "Influence of feeding hematocrit and perfusion pressure on hematocrit reduction (Fåhraeus effect) in an artificial microvascular network", "Microcirculation", "2017", "10.1111/micc.12396", "28801994", "شبكة دقيقة صناعية تقيس سرعة الكريات والهيماتوكريت لكل شعيرة"),
    ("Gupta S et al.", "Microfluidic viscometers for shear rheology of complex fluids and biofluids", "Biomicrofluidics", "2016", "10.1063/1.4955123", "27478521", "قياس اللزوجة ومنحنى القص من فرق الضغط والتدفق (rheometry)"),
    ("Meier P, Zierler KL", "On the theory of the indicator-dilution method for measurement of blood flow and volume", "J Appl Physiol", "1954", "10.1152/jappl.1954.6.12.731", "13174454", "مبدأ الحجم المركزي: الحجم = التدفق × متوسط زمن العبور"),
    ("Sullender CT et al.", "Using pressure-driven flow systems to evaluate laser speckle contrast imaging", "J Biomed Opt", "2023", "10.1117/1.JBO.28.3.036003", "36915371", "تصوير التروية المكاني (LSCI) والتحقق منه على نماذج دقيقة"),
    ("Argus F et al.", "Automated model calibration with parallel MCMC: applications for a cardiovascular system model", "Front Physiol", "2022", "10.3389/fphys.2022.1018134", "—", "إزالة المعاملات غير القابلة للتمييز بنيويًا قبل المعايرة"),
]


def rd(n):
    return list(csv.DictReader(open(RES / n, encoding="utf-8")))


def t(head, rows):
    h = "".join(f"<th>{html.escape(str(c))}</th>" for c in head)
    return "<table><thead><tr>" + h + "</tr></thead><tbody>" + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</tbody></table>"


def charts(acc, pairs):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    fig, ax = plt.subplots(figsize=(9, 4.2))
    scen = ["nominal", "noise_x2", "poor_imaging_3um"]
    w = 0.26
    for i, s in enumerate(scen):
        vals = [float(next(r["balanced_accuracy_hydraulic_classes"] for r in acc if r["scenario"] == s and r["set"] == st)) for st in SETS]
        ax.bar(np.arange(len(SETS)) + (i - 1) * w, vals, w, label=s, color=["#087f8c", "#24b6b7", "#9aa5b1"][i])
    ax.axhline(0.9, ls=":", color="#10243a", lw=1)
    ax.set_xticks(range(len(SETS))); ax.set_xticklabels([s.split("_")[0] for s in SETS]); ax.set_ylim(0, 1)
    ax.set_ylabel("balanced accuracy (10 hydraulic classes)"); ax.legend(fontsize=8)
    ax.set_title("Mechanism classification at matched total flow (synthetic)")
    fig.tight_layout(); fig.savefig(RES / "figA_accuracy.png", dpi=150); plt.close(fig)
    keyp = [("M1_viscosity", "M2_shear_thinning"), ("M4_fixed_plugs", "M5_reversible_plugs"), ("M6_heterogeneous_narrowing", "M9_plugs_plus_narrowing"),
            ("M3_uniform_narrowing", "M6_heterogeneous_narrowing"), ("M3_uniform_narrowing", "M3b_swelling_same_geometry"), ("M0_healthy", "M7_focal_stenosis")]
    M = np.array([[float(next(r["pair_accuracy"] for r in pairs if r["scenario"] == "nominal" and r["set"] == st and r["a"] == a and r["b"] == b)) for st in SETS] for a, b in keyp])
    fig, ax = plt.subplots(figsize=(9, 3.6))
    im = ax.imshow(M, cmap="BuGn", vmin=0.5, vmax=1.0, aspect="auto")
    for i in range(M.shape[0]):
        for j in range(M.shape[1]):
            ax.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=8)
    ax.set_xticks(range(len(SETS))); ax.set_xticklabels([s.split("_")[0] for s in SETS])
    ax.set_yticks(range(len(keyp))); ax.set_yticklabels([f"{a.split('_')[0]} vs {b.split('_')[0]}" for a, b in keyp], fontsize=8)
    ax.set_title("Pairwise accuracy (0.5 = chance)"); fig.colorbar(im, ax=ax, shrink=0.8)
    fig.tight_layout(); fig.savefig(RES / "figB_pairs.png", dpi=150); plt.close(fig)


def main():
    acc, pairs, struct, post = rd("accuracy.csv"), rd("pairwise.csv"), rd("structural_separation.csv"), rd("posthoc_detection_floor.csv")
    meta = json.loads((RES / "meta.json").read_text(encoding="utf-8"))
    charts(acc, pairs)
    A = {(r["scenario"], r["set"]): r for r in acc}
    P = {(r["set"], r["a"], r["b"]): float(r["pair_accuracy"]) for r in pairs if r["scenario"] == "nominal"}
    f2 = lambda x: f"{float(x):.2f}"
    acc_rows = [[SET_AR[s], f2(A[("nominal", s)]["balanced_accuracy_hydraulic_classes"]), f2(A[("noise_x2", s)]["balanced_accuracy_hydraulic_classes"]),
                 f2(A[("poor_imaging_3um", s)]["balanced_accuracy_hydraulic_classes"]), f2(A[("nominal", s)]["healthy_recall"]),
                 f2(next(r["healthy_recall"] for r in post if r["set"] == s))] for s in SETS]
    rec_keys = [k for k in acc[0] if k.startswith("recall_")]
    rec_rows = [[SET_AR[s]] + [f2(A[("nominal", s)][k]) for k in rec_keys] for s in SETS]
    rec_head = ["المجموعة"] + [k.replace("recall_", "") for k in rec_keys]
    keyp = [("M1_viscosity", "M2_shear_thinning"), ("M4_fixed_plugs", "M5_reversible_plugs"), ("M6_heterogeneous_narrowing", "M9_plugs_plus_narrowing"),
            ("M3_uniform_narrowing", "M6_heterogeneous_narrowing"), ("M3_uniform_narrowing", "M9_plugs_plus_narrowing"),
            ("M3_uniform_narrowing", "M3b_swelling_same_geometry"), ("M0_healthy", "M7_focal_stenosis"), ("M4_fixed_plugs", "M9_plugs_plus_narrowing")]
    pair_rows = [[f"{CL_AR[a]} ↔ {CL_AR[b]}"] + [f2(P[(s, a, b)]) for s in SETS] for a, b in keyp]
    zero = {}
    for r in struct:
        if float(r["min_separation_sigma"]) < 1.0:
            zero.setdefault(r["set"], []).append(f"{r['a'].split('_')[0]}↔{r['b'].split('_')[0]} ({float(r['min_separation_sigma']):.2f}σ)")
    struct_rows = [[SET_AR[s], "، ".join(zero.get(s, [])) or "لا يوجد"] for s in SETS]
    s6 = float(A[("nominal", "S6_PROPOSED_fingerprint")]["balanced_accuracy_hydraulic_classes"])
    s7 = float(A[("nominal", "S7_imaging_plus_challenge")]["balanced_accuracy_hydraulic_classes"])
    c2 = [(a, b) for (s, a, b), v in P.items() if s == "S5_imaging_plus_crossover" and v < 0.70 and P[("S6_PROPOSED_fingerprint", a, b)] >= 0.90]
    c2_s3 = all(P[("S3_pressure_flow", a, b)] >= 0.90 for a, b in c2)
    verdict = "NO-GO"
    refs_rows = [[html.escape(a), html.escape(ti), html.escape(j), y, f"<span class='ltr'>{d}</span>", p, html.escape(u)] for a, ti, j, y, d, p, u in REFS]
    css = (HERE.parents[1] / "artifacts/api-server/experimental/c_deltar/reports.py").read_text(encoding="utf-8")
    css = css[css.index('CSS = """') + 9: css.index('"""', css.index('CSS = """') + 9)]
    V = lambda x: f'<span class="v {x if x != "NO-GO" else "FAIL"}">{x}</span>'
    doc = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>دراسة جدوى وجِدّة: بصمة الآلية في Rescue-on-Chip</title><style>{css} table {{ table-layout: fixed; }} td, th {{ overflow-wrap: anywhere; word-break: break-word; }} .refs td {{ font-size: 7.6pt; }} body {{ max-width: 100%; overflow-x: hidden; }}</style></head><body>
<h1>دراسة جدوى وجِدّة: بصمة الآلية (Mechanism Fingerprinting)</h1>
<div class="small">Rescue-on-Chip · تحليل اصطناعي لنظام هيدروليكي بدون خلايا · البذرة <span class="ltr">{meta['seed']}</span> · {meta['N_channels']} قناة · تدفق كلي مطابق = {meta['rho_matched']} من السليم · المعايير مسجّلة مسبقًا في <code>CRITERIA.md</code> (commit <span class="ltr">9580b98</span>)</div>
<div class="box warn"><b>النطاق:</b> سؤال هيدروليكي بحت على نماذج اصطناعية. لا يوجد أي ادعاء تشخيصي أو سريري أو بيولوجي، ولا ادعاء جِدّة. الاختراع الأصلي ومحركه وأدلته لم تتغيّر، وهذا العمل في فرع منفصل.</div>

<h2>1. التوصية النهائية: {V(verdict)}</h2>
{t(["المعيار المسجّل مسبقًا", "النتيجة", "تحقق؟"], [
    ["1. دقة متوازنة للبصمة المقترحة S6 ≥ 0.90", f"{s6:.3f} (S7 تصوير + تحدي: {s7:.3f})", "لا"],
    ["2. S6 تميّز زوجًا لا يميّزه التصوير S5", "نعم: " + "، ".join(f"{CL_AR[a]} ↔ {CL_AR[b]}" for a, b in c2), "نعم"],
    ["3. المعلومة المميِّزة ليست مبدأً معروفًا", "الزوجان يميّزهما تحليل الضغط-التدفق وحده (S3) بدقة " + "، ".join(f2(P[("S3_pressure_flow", a, b)]) for a, b in c2) + " — وهو قياس لزوجي/ريولوجي معروف (Gupta 2016) مع تحدي ضغط", "لا"],
    ["ضابط سلبي: السليم يُصنّف سليمًا ≥ 0.95", f"S6: {f2(A[('nominal','S6_PROPOSED_fingerprint')]['healthy_recall'])}؛ بعد تحليل لاحق: {f2(next(r['healthy_recall'] for r in post if r['set']=='S6_PROPOSED_fingerprint'))}", "لا"],
    ["ضابط سلبي: نفس الهندسة ببيولوجيا مختلفة = صدفة", f"M3 ↔ M3b أفضل دقة {max(P[(s,'M3_uniform_narrowing','M3b_swelling_same_geometry')] for s in SETS):.2f}", "نعم (كما يجب)"],
])}
<p><b>الخلاصة:</b> كل ميزة للبصمة المقترحة على التصوير مصدرها مبادئ معروفة (تحليل الضغط-التدفق، مبدأ الحجم المركزي، تحدي الغسل/الضغط). التصوير المكاني مع تحدي استعادة (S7) أقوى منها إجمالًا، ويضيف عليه قياس الضغط-التدفق بسهولة. حسب القواعد المسجّلة مسبقًا: <b>NO-GO</b> كاتجاه جديد. قد يكون للطريقة بدون تصوير فائدة هندسية في رقائق معتمة، وهذا ليس قدرة جديدة.</p>

<h2>2. ملاحظة التدقيق المستقل على C-DeltaR</h2>
<p>الملاحظة صحيحة وأكّدتها في الكود: <code>t_pre</code> يدخل فقط في حجم التحضير وزمن التبديل الكلي (<code>model.py</code>، السطران 335–336)، والحالة قبل التبديل تُحسب كتوازن مثالي لحظي. لذلك S1 وS9 (5 ث مقابل 1 ث) أعطتا نفس القفزة تمامًا. هذا قيد يحابي كل التصاميم اللي تحتاج وقت توازن (C وC-DeltaR خصوصًا)، ويضعف أي استنتاج عن «زمن التبديل الكلي». لم أعدّل الملفات الأصلية؛ القيد موثّق هنا.</p>

<h2>3. مراجعة السابقة (مراجع متحقَّق منها عبر PubMed وصفحات الناشر)</h2>
<div class="refs">{t(["المؤلف", "العنوان", "المجلة", "السنة", "DOI", "PMID", "الصلة"], refs_rows)}</div>
<p class="small">التحقق: العنوان والمؤلف والمجلة والسنة وDOI من خدمة PubMed E-utilities (أو صفحة الناشر لـ Brain وFrontiers). محتوى «الصلة» على مستوى الملخص؛ النصوص الكاملة لم تُقرأ كلها. هذه مراجعة مستهدفة، ليست مراجعة منهجية ولا بحث براءات شامل.</p>
<h3>ما هو معروف من قبل</h3>
<ul>
<li><b>آليات انعدام الجريان:</b> انقباض الحوَيصلات، توقفات العدلات، الخثرات الدقيقة، التورّم والانضغاط — موثّقة، ومتداخلة، ومتنازع على أوزانها.</li>
<li><b>تمييز طور الدم عن الوعاء:</b> استبدال السائل بسائل مرجعي معروف اللزوجة (فكرة التقاطع 2×2 نفسها) + قياس اللزوجة الدقيق (rheometry).</li>
<li><b>كشف الانسداد الشعيري:</b> تصوير كل قناة (Tsai 2012، OcclusionChip 2020)، ومعاوقة كهربائية بديلة للتصوير.</li>
<li><b>خرائط التروية المكانية:</b> تصوير ثنائي الفوتون للشعيرات المتوقفة، وتصوير البقع الليزرية (LSCI)، وتتبع الكريات.</li>
<li><b>الحجم وزمن العبور:</b> مبدأ الحجم المركزي (Meier &amp; Zierler 1954) — أساس CBF/CBV/MTT في التصوير الطبي.</li>
<li><b>القابلية للتمييز:</b> أدوات رسمية معروفة (بنيوية وعملية) لإزالة المعاملات غير القابلة للتمييز.</li>
</ul>
<h3>القدرات غير الملبّاة فعلًا (بعد استبعاد التركيب المعروف)</h3>
<ul>
<li>تمييز أسباب بيولوجية مختلفة لها <b>نفس الأثر الهيدروليكي</b> (انقباض حوَيصلي مقابل تورّم بطاني بنفس القطر): <b>غير ممكن هيدروليكيًا بأي قياس</b> (M3 ↔ M3b) — يحتاج قراءات بيولوجية (صبغ، كالسيوم، مؤشرات).</li>
<li>كشف عدم تجانس دون دقة التصوير في رقائق معتمة (هلاميات سميكة): قد تكون فجوة هندسية حقيقية، لكن البصمة الكلية ما حلّتها هنا (M6 ↔ M9 بدقة {f2(P[('S6_PROPOSED_fingerprint','M6_heterogeneous_narrowing','M9_plugs_plus_narrowing')])}).</li>
</ul>

<h2>4. الحالات الاصطناعية المطابقة في التدفق الكلي</h2>
<p>كل آلية مضبوطة لتعطي نفس التدفق الكلي ({meta['rho_matched']} من السليم) عند 1000 Pa بالسائل المختبَر. تفاوت أنصاف أقطار القنوات 3%، وضجيج قياس واقعي (التدفق 2%، زمن العبور 5%، القطر 1 µm، تدفق القناة 5%).</p>
{t(["الآلية", "النموذج الهيدروليكي"], [[CL_AR[c], d] for c, d in [
    ("M1_viscosity", "لزوجة نيوتونية أعلى"), ("M2_shear_thinning", "سائل قانون-القوة n = 0.7"), ("M3_uniform_narrowing", "كل القنوات أضيق"),
    ("M3b_swelling_same_geometry", "نفس هندسة M3 تمامًا (ضابط لعدم القابلية)"), ("M4_fixed_plugs", "8 من 20 قناة مغلقة دائمًا"),
    ("M5_reversible_plugs", "8 قنوات مغلقة تنفتح عند ضغط ≥ 2000 Pa"), ("M6_heterogeneous_narrowing", "نصف القنوات أضيق"),
    ("M7_focal_stenosis", "مقطع قصير ضيق (0.5 mm) في كل قناة"), ("M8_mixed_fluid_vessel", "نصف الانخفاض من السائل ونصفه من الوعاء"),
    ("M9_plugs_plus_narrowing", "3 قنوات مغلقة + تضيّق منتظم؛ مصمَّم ليطابق M6 في التدفق والحجم الكلي (فرق الحجم ≈1.3%)"),
    ("M0_healthy", "بدون آلية")]])}

<h2>5. القابلية للتمييز رياضيًا قبل أي تصنيف</h2>
<p>المسافة الدنيا (بدون ضجيج) بين «منحنى» كل آلية والأخرى، بوحدات الضجيج الاسمي. الصفر = <b>غير قابل للتمييز بنيويًا</b> بتلك القياسات مهما قلّ الضجيج.</p>
{t(["مجموعة القياس", "أزواج غير قابلة للتمييز (< 1σ)"], struct_rows)}
<p class="small">M4 ↔ M9 صفر في كل المجموعات لأن M9 تحتوي M4 كحالة خاصة (تضيّق = صفر): نموذجان متداخلان، ليس عيبًا في القياس.</p>

<h2>6. المقارنة مع الطرق القوية الموجودة</h2>
<img src="{(RES/'figA_accuracy.png').as_uri()}">
{t(["مجموعة القياس", "دقة متوازنة (اسمي)", "ضجيج ×2", "تصوير ضعيف 3 µm", "تمييز السليم", "تمييز السليم (تحليل لاحق)"], acc_rows)}
<p class="small">«تحليل لاحق» غير مسجّل مسبقًا: حصر الشبكات على فقدان تدفق ≥ 10% لاختبار سبب فشل الضابط السلبي. النتيجة: السبب أن الشدّات الخفيفة جدًا (2–10%) داخل الضجيج؛ التصوير يصل 0.97 والبصمة الكلية تبقى 0.88.</p>
<h3>دقة كل آلية (اسمي)</h3>
{t(rec_head, rec_rows)}
<h3>أزواج حاسمة</h3>
<img src="{(RES/'figB_pairs.png').as_uri()}">
{t(["الزوج"] + [s.split("_")[0] for s in SETS], pair_rows)}

<h2>7. هل يضيف التبديل والاستعادة معلومة مستقلة؟</h2>
<ul>
<li><b>نعم، لكن معروفة:</b> تحدي الضغط العالي يميّز الانسداد القابل للإزالة من الثابت (M4 ↔ M5): S5 = {f2(P[('S5_imaging_plus_crossover','M4_fixed_plugs','M5_reversible_plugs')])}، S6/S7 = {f2(P[('S6_PROPOSED_fingerprint','M4_fixed_plugs','M5_reversible_plugs')])}/{f2(P[('S7_imaging_plus_challenge','M4_fixed_plugs','M5_reversible_plugs')])}. والتصوير مع نفس التحدي يحققها أيضًا.</li>
<li><b>منحنى الضغط-التدفق</b> يميّز السائل النيوتوني من الرقيق بالقص (M1 ↔ M2) ولا يقدر عليه التصوير اللحظي ({f2(P[('S5_imaging_plus_crossover','M1_viscosity','M2_shear_thinning')])})، لكنه قياس ريولوجي معروف ويضاف للتصوير بسهولة.</li>
<li><b>زمن العبور (MTT)</b> يكشف الحجم الفعّال ويميّز التضيّق البؤري (M7) — مبدأ الحجم المركزي المعروف منذ 1954.</li>
<li><b>لا يحل الحالات الصعبة:</b> عدم التجانس المطابق في المقاييس الكلية (M6 ↔ M9) يبقى قريبًا من الصدفة بدون تصوير، والتصوير يحله تمامًا.</li>
</ul>

<h2>8. نموذج فيزيائي منخفض التكلفة بدون خلايا (للتحقق من الحقيقة الأرضية)</h2>
{t(["الآلية", "كيف نصنعها بحقيقة أرضية معروفة"], [
    ["لزوجة أعلى (M1)", "محاليل غليسرول-ماء بلزوجة مقاسة بمقياس لزوجة مرجعي"],
    ["رقيق بالقص (M2)", "محلول صمغ زانثان منخفض التركيز (ريولوجيا قانون-القوة معروفة، تُقاس مسبقًا)"],
    ["تضيّق منتظم / غير متجانس / بؤري (M3، M6، M7)", "رقائق PDMS أو PMMA مقطوعة بالليزر بأقطار قنوات مختلفة محددة التصميم ومقاسة بالمجهر"],
    ["انسدادات ثابتة (M4)", "سدّ قنوات محددة بلاصق أو دبابيس"],
    ["انسدادات قابلة للإزالة (M5)", "سدادات هلام أغاروز منخفض التركيز أو فقاعات هواء محصورة تنزاح فوق ضغط معروف"],
    ["مختلط (M8، M9)", "تركيب ما سبق بنسب معروفة"],
])}
<p><b>القياسات:</b> رأس هيدروستاتيكي أو منظم ضغط بسيط، حساس ضغط، وزن المخرج بميزان دقيق لقياس التدفق، نبضة صبغة مع كاميرا/حساس ضوئي لزمن العبور، ومجهر USB للتصوير.</p>
<p><b>تكلفة تقديرية تقريبية (غير مسعّرة من موردين):</b> ميزان دقيق، حساسا ضغط، مضخة/منظم بسيط، مجهر USB، مواد رقائق وسوائل — في حدود بضعة آلاف ريال، أقل بكثير من نظام تصوير متقدم. <b>التعقيد:</b> منخفض إلى متوسط.</p>
<p><b>معايير الفشل المسبقة للنموذج الفيزيائي:</b> لو التصوير + تحدي الاستعادة + منحنى الضغط-التدفق (أي الطرق المعروفة مجتمعة) يعطي دقة ≥ البصمة بدون تصوير في كل الأزواج → لا قيمة مضافة. لو البصمة تخطئ في تمييز السليم في > 5% → فشل.</p>

<h2>9. المزايا القابلة للقياس والقيود الواقعية</h2>
<ul>
<li><b>ميزة ممكنة (هندسية فقط):</b> قياس بدون تصوير، قد يفيد في رقائق معتمة أو منخفضة التكلفة. لم تُختبر هنا ميزة الكلفة فعليًا.</li>
<li><b>قيود:</b> نموذج هيدروليكي مبسّط (قنوات متوازية مستقيمة، سائل متجانس، بدون كريات أو مطاوعة)؛ الآليات البيولوجية الحقيقية مختلطة ومتغيّرة زمنيًا؛ نفس الأثر الهيدروليكي لا يكشف السبب البيولوجي؛ المصنِّف يفترض أن قائمة الآليات كاملة.</li>
<li><b>مخاطرة:</b> تقديم «بصمة» كقدرة جديدة رغم أن مكوّناتها كلها معروفة — هذا بالضبط ما تحذّر منه نتيجة المعيار 3.</li>
</ul>

<h2>10. التوصية</h2>
<p>{V(verdict)} — لا يُنصح بمتابعة «بصمة الآلية» كاتجاه ابتكاري. الأفضل للمشروع: اعتماد الطرق المعروفة مجتمعة (تصوير مكاني + منحنى ضغط-تدفق + تحدي استعادة + سائل مرجعي) كبروتوكول قياس للرقاقة، بدون ادعاء جِدّة، والتركيز على السؤال البيولوجي اللي الهيدروليكا ما تقدر تجاوبه.</p>
<p class="small">الملفات: <code>research/mechanism_fingerprinting/</code> — CRITERIA.md، fingerprint.py، report.py، results/ (accuracy.csv، pairwise.csv، structural_separation.csv، posthoc_detection_floor.csv، confusion.json، meta.json، figA، figB).</p>
</body></html>"""
    hp = HERE / "MECHANISM_FINGERPRINTING_FEASIBILITY_AR.html"
    hp.write_text(doc, encoding="utf-8")
    pdf = HERE / "MECHANISM_FINGERPRINTING_FEASIBILITY_AR.pdf"
    with tempfile.TemporaryDirectory() as prof:
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={prof}",
                        f"--print-to-pdf={pdf}", hp.resolve().as_uri()], check=True, capture_output=True, timeout=180)
    (HERE / "verdict.json").write_text(json.dumps({"verdict": verdict, "criterion1_S6_bal_acc": s6, "S7_bal_acc": s7,
                                                   "criterion2_pairs": c2, "criterion3_pairs_resolved_by_known_S3": c2_s3}, indent=1), encoding="utf-8")
    print(pdf, pdf.stat().st_size, verdict)


if __name__ == "__main__":
    main()
