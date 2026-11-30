"""One PDF with every C-DeltaR deliverable (Arabic). Reads the files written by reports.py - no numbers typed here.

Run from artifacts/api-server:   python -m experimental.c_deltar.combined
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import tempfile

from experimental.c_deltar.reports import CSS, DOCS, EDGE, RES, table


def _inline(s: str) -> str:
    s = html.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", s)


def _table(rows):
    head = "".join(f"<th>{_inline(c)}</th>" for c in rows[0])
    body = "".join("<tr>" + "".join(f"<td>{_inline(c)}</td>" for c in r) + "</tr>" for r in rows[1:])
    return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"


def md_to_html(md: str) -> str:
    """The Markdown subset these deliverables use: headings, tables, lists, quotes, bold, inline code."""
    out, lines, i = [], md.splitlines(), 0
    item = re.compile(r"^\s*(-|\d+\.)\s")
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
            continue
        if ln.startswith("#"):
            lvl = min(len(ln) - len(ln.lstrip("#")) + 1, 4)
            out.append(f"<h{lvl}>{_inline(ln.lstrip('#').strip())}</h{lvl}>")
            i += 1
            continue
        if ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= set("-: ") for c in cells):
                    rows.append(cells)
                i += 1
            out.append(_table(rows))
            continue
        if ln.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip("> ").strip())
                i += 1
            out.append(f'<div class="box">{_inline(" ".join(buf))}</div>')
            continue
        if item.match(ln):
            tag = "ol" if re.match(r"^\s*\d+\.", ln) else "ul"
            items = []
            while i < len(lines) and item.match(lines[i]):
                items.append(item.sub("", lines[i]))
                i += 1
            out.append(f"<{tag}>" + "".join(f"<li>{_inline(x)}</li>" for x in items) + f"</{tag}>")
            continue
        buf = []
        while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||>)", lines[i]) and not item.match(lines[i]):
            buf.append(lines[i].strip())
            i += 1
        out.append(f"<p>{_inline(' '.join(buf))}</p>")
    return "\n".join(out)


def build():
    report = (DOCS / "C_DELTAR_TECHNICAL_REPORT_AR.html").read_text(encoding="utf-8")
    body = report[report.index("<body>") + 6:report.index("</body>")]
    body = body.replace("<h1>", "<h2 class='part'>", 1).replace("</h1>", "</h2>", 1)
    v = json.loads((DOCS / "verdict.json").read_text(encoding="utf-8"))["verdicts"]
    meta = json.loads((RES / "results.json").read_text(encoding="utf-8"))
    md = lambda name: md_to_html((DOCS / name).read_text(encoding="utf-8"))
    parts = [
        ("ملخص الأدلة للحكام", md("JUDGE_EVIDENCE_SUMMARY.md"), False),
        ("التقرير التقني الكامل", body, True),
        ("مواصفات C-DeltaR", md("C_DELTAR_SPECIFICATION.md"), False),
        ("القياسات الفيزيائية الناقصة", md("MISSING_MEASUREMENTS.md"), False),
        ("تجربة البنش المقترحة بدون خلايا", md("BENCH_EXPERIMENT_PROTOCOL.md"), False),
        ("تدقيق المحرك المنشور", md("AUDIT_ORIGINAL_ENGINE.md"), False),
    ]
    files = [
        ["الكود", "<code>artifacts/api-server/experimental/c_deltar/</code> (model.py، benchmark.py، reports.py، combined.py، test_c_deltar.py)"],
        ["النتائج (CSV/JSON)", "<code>REAL_WORLD_VALIDATION_EVIDENCE/c_deltar/</code>: scenarios، ablation، sweeps، robustness_mc، robustness_summary، identifiability، results.json"],
        ["الرسوم البيانية", "fig1_transients، fig2_bypass_sweep، fig3_robustness، fig4_scenarios، fig5_identifiability"],
        ["إعادة الإنتاج", "من artifacts/api-server: <code>python -m experimental.c_deltar.benchmark</code> ثم <code>python -m experimental.c_deltar.reports</code> ثم <code>python -m experimental.c_deltar.combined</code>"],
        ["الاختبارات", "<code>python -m unittest experimental.c_deltar.test_c_deltar</code>: 13 اختبار، ومضافة إلى scripts/windows/test-all.ps1"],
    ]
    V = lambda x: f'<span class="v {x}">{x}</span>'
    toc = "".join(f"<li>{html.escape(t)}</li>" for t, _, _ in parts) + "<li>فهرس الملفات</li>"
    cover = f"""<section class="cover">
<div class="kick">Neuro-Reflow Rescue 3.0 · Rescue-on-Chip</div>
<h1>C-DeltaR: الملف الكامل</h1>
<p class="lead">مقارنة B مقابل C الأصلية مقابل C-DeltaR. نتائج محاكاة اصطناعية، بدون أي قياس فيزيائي أو تحقق بيولوجي.</p>
<div class="verdict">الحكم العام: {V(v['overall'])}</div>
{table(["المقارنة", "الحكم"], [["مقابل C الأصلية", V(v['C']) + " (اصطناعي)"], ["مقابل B العادل", V(v['B']) + " (اصطناعي)"],
                              ["مقابل B+FF (أقوى B)", V(v['B_FF'])], ["تحسين تقدير تأثيرات 2×2", V(v['causal'])]])}
<p class="small">نموذج <span class="ltr">{meta['model_version']}</span> · البذرة <span class="ltr">{meta['seed']}</span> · تشغيل <span class="ltr">{meta['finished_utc'][:16]} UTC</span> · التصميم C الأصلي ومعادلاته ونتائجه المنشورة لم تتغيّر.</p>
<h3>المحتويات</h3><ol>{toc}</ol></section>"""
    sections = "".join(
        f'<section class="part-sec"><div class="part-no">الجزء {k}</div>'
        + ("" if is_report else f"<h2 class='part'>{html.escape(t)}</h2>") + c + "</section>"
        for k, (t, c, is_report) in enumerate(parts, 1))
    sections = sections.replace("<h1>", "<h3>").replace("</h1>", "</h3>")
    sections += (f'<section class="part-sec"><div class="part-no">الجزء {len(parts) + 1}</div>'
                 f'<h2 class="part">فهرس الملفات</h2>{table(["البند", "المكان"], files)}</section>')
    extra = """.cover { page-break-after: always; padding-top: 28mm; } .cover h1 { font-size: 30pt; }
.kick { color:#087F8C; font-weight:600; } .lead { font-size: 13pt; color:#3B5268; } .verdict { font-size: 16pt; margin: 14px 0; }
.part-sec { page-break-before: always; } .part-no { color:#087F8C; font-size:10pt; font-weight:700; }
h2.part { font-size: 18pt; color:#10243A; border-bottom: 3px solid #087F8C; margin-top: 4px; }"""
    doc = (f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>C-DeltaR — الملف الكامل</title>'
           f"<style>{CSS}{extra}</style></head><body>{cover}{sections}</body></html>")
    hp = DOCS / "C_DELTAR_COMPLETE_AR.html"
    hp.write_text(doc, encoding="utf-8")
    pdf = DOCS / "C_DELTAR_COMPLETE_AR.pdf"
    with tempfile.TemporaryDirectory() as profile:   # isolated profile: a running Edge cannot swallow the job
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={profile}",
                        f"--print-to-pdf={pdf}", hp.resolve().as_uri()], check=True, capture_output=True, timeout=180)
    return pdf


if __name__ == "__main__":
    p = build()
    print(p, p.stat().st_size, "bytes")
