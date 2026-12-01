"""Category B (independent empirical validation), derived from REAL_WORLD_VALIDATION_EVIDENCE/.

Nothing here is hard-coded: every number, tolerance and verdict is read from the evidence output files
written by the pre-registered study scripts (`REAL_WORLD_VALIDATION_EVIDENCE/runs/run_S*.py`). The
verdict each file states is also re-derived from its own numbers and its pre-registered rule, and the
files are checked against `outputs/SHA256SUMS.txt`. Any disagreement is reported, never smoothed over.

Rule for the category status (the same rule the suite uses for A and S): PASS only if every
pre-registered study passes, otherwise FAIL, with the pass count shown. Post-hoc analyses (not
pre-registered, files named *_posthoc_results.json) are listed beside their study and never change
the study or category verdict.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[3] / "REAL_WORLD_VALIDATION_EVIDENCE"
OUTPUTS = EVIDENCE / "outputs"
SOURCES = EVIDENCE / "sources" / "extracted"
CIRCLE_FRE = 64.0  # Poiseuille number of a circular tube (f·Re, Darcy friction factor): exact, by definition of the law
STATEMENT_NONE = "Independent empirical validation is not currently possible with the available data."


def _read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _csv_header_citation(path: Path) -> str:
    """First comment block of an extracted-data CSV, up to its first blank-indented line: the citation."""
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.startswith("#"):
            break
        text = line.lstrip("#").strip()
        if out and not line.startswith("#   "):
            break
        out.append(text)
    text = re.sub(r"\s+", " ", " ".join(out)).strip()
    return _strip_doi(text)


def _strip_doi(text: str) -> str:
    """Citation text without its DOI (the DOI is returned and linked separately)."""
    return re.sub(r"[,;.]?\s*doi:\S+?(?=[\s)]|$).*$", "", text).rstrip(" ,;.") + "."


def _integrity(names: list[str]) -> dict:
    sums_path = OUTPUTS / "SHA256SUMS.txt"
    listed = {}
    for line in sums_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            digest, name = line.split(maxsplit=1)
            listed[name.lstrip("*").replace("\\", "/")] = digest
    checked, mismatched, unlisted = [], [], []
    for rel in names:
        key = f"outputs/{rel}"
        if key not in listed:
            unlisted.append(key)
            continue
        actual = hashlib.sha256((OUTPUTS / rel).read_bytes()).hexdigest()
        (checked if actual == listed[key] else mismatched).append(key)
    return {"file": "outputs/SHA256SUMS.txt", "checked": len(checked) + len(mismatched),
            "ok": not mismatched and not unlisted, "mismatched": mismatched, "unlisted": unlisted}


def _s1() -> dict:
    r = _read_json(OUTPUTS / "S1_poiseuille1846" / "S1_results.json")
    laws = _read_json(SOURCES / "S1_poiseuille1846_summary_laws.json")
    u = r["U_k2"]
    a, b, c = r["S1a_tubeA"], r["S1b_K10"], r["S1c_K_of_T"]
    a_err = [p["rel_error"] for p in a["points"]]
    a_ok = all(abs(e) <= u for e in a_err) and abs(a["stats"]["bias"]) <= u
    temps = [row["T_C"] for row in c["rows"]]
    tests = [
        {"id": "S1-a", "compared": "raw_points", "n": len(a_err), "pressure_mmHg": [p["pressure_mmHg"] for p in a["points"]],
         "temperature_C": r["inputs"]["T_C"], "tolerance_rel": u, "rule": "every |e| ≤ U and |bias| ≤ U",
         "errors_rel": a_err, "bias_rel": a["stats"]["bias"], "bias_ci95": a["stats"].get("bias_ci95"),
         "verdict": a["verdict"], "verdict_rederived": "PASS" if a_ok else "FAIL"},
        {"id": "S1-b", "compared": "K_at_10C", "n": 1, "temperature_C": r["inputs"]["T_C"], "measured": b["K2_measured"], "model": b["K2_engine"],
         "tolerance_rel": u, "rule": "|e| ≤ U", "errors_rel": [b["rel_error"]],
         "verdict": b["verdict"], "verdict_rederived": "PASS" if abs(b["rel_error"]) <= u else "FAIL",
         "blind": False},
        {"id": "S1-c", "compared": "K_of_T", "n": c["stats"]["n"], "temperature_range_C": [min(temps), max(temps)],
         "tolerance_rel": u, "rule": "max |e| ≤ U", "errors_rel": [row["rel_error"] for row in c["rows"]],
         "max_abs_rel": c["stats"]["max_abs"], "bias_rel": c["stats"]["bias"],
         "verdict": c["verdict"], "verdict_rederived": "PASS" if c["stats"]["max_abs"] <= u else "FAIL"},
    ]
    return {
        "id": "S1", "name": "Poiseuille (1846) glass capillary, water",
        "citation": _strip_doi(f"{laws['source_primary']}; transcribed from {laws['source_transcribed_from']}"),
        "doi": re.search(r"doi:(\S+)", laws["source_transcribed_from"]).group(1),
        "protocol": "REAL_WORLD_VALIDATION_EVIDENCE/" + r["protocol"], "preregistered": True,
        "engine_path": "simulation.engine.flow_ul_min (cross-checked with vascular.solver)",
        "calibrated_parameters": r["inputs"]["calibrated_parameters"],
        "inputs": {"diameter_um": r["inputs"]["d_mean_mm"] * 1e3, "length_mm": r["inputs"]["length_mm"],
                   "temperature_C": r["inputs"]["T_C"]},
        "tolerance_basis": "U = 2·u_c from the pre-registered input error budget (k = 2)",
        "tests": tests, "provenance": r["provenance"],
    }


def _s2(fre_square: float | None) -> dict:
    r = _read_json(OUTPUTS / "S2_buker2026" / "S2_results.json")
    budget = _read_json(SOURCES / "S2_buker2026_error_budget.json")
    systems = list(r["systems"])
    tests = []
    for mid in r["systems"][systems[0]]["mappings"]:
        per = {s: r["systems"][s]["mappings"][mid] for s in systems}
        tests.append({
            "id": "S2-" + mid.split("_", 1)[0], "compared": mid, "radius_um": per[systems[0]]["radius_um"],
            "tolerance_En": 1.0, "rule": "En ≤ 1 for every measuring system",
            "systems": {s: {"R_model_mbar_h_per_mL": per[s]["R_model_mbar_h_per_mL"],
                            "R_measured_mbar_h_per_mL": r["systems"][s]["R_measured_mbar_h_per_mL"],
                            "U_meas_rel": r["systems"][s]["U_meas"], "rel_error": per[s]["rel_error"],
                            "En": per[s]["En"]} for s in systems},
            "errors_rel": [per[s]["rel_error"] for s in systems],
            "verdict": r[f"verdict_{mid}"],
            "verdict_rederived": "PASS" if all(per[s]["En"] <= 1 for s in systems) else "FAIL",
        })
    return {
        "id": "S2", "name": "Büker et al. (2026) rigid square TOPAS microchannel, water",
        "citation": _csv_header_citation(SOURCES / "S2_buker2026_channel2.csv"),
        "doi": re.search(r"doi:(\S+?)\)?$", budget["source"]).group(1),
        "protocol": "REAL_WORLD_VALIDATION_EVIDENCE/" + r["protocol"], "preregistered": True,
        "engine_path": "simulation.engine.flow_ul_min and vascular.solver (circular radius input)",
        "calibrated_parameters": r["inputs"]["calibrated_parameters"],
        "inputs": {"width_um": r["inputs"]["w_um"], "height_um": r["inputs"]["h_um"], "length_mm": r["inputs"]["L_mm"]},
        "tolerance_basis": "En = |R_model − R_meas| / √(U_meas² + U_model²), U_model = "
                           f"{budget['theory_geometry_viscosity_expanded_k2_relative']['w_h_uncorrelated']} (k = 2)",
        "tests": tests,
        "failure_cause": {
            "kind": "model_form_limitation", "numerical_bug": False,
            "fRe_square_duct": fre_square, "fRe_circle": CIRCLE_FRE,
            "reference_rectangular_series": {  # independent reference, NOT an engine result
                "R_mbar_h_per_mL": r["reference_rectangular_series_mbar_h_per_mL"],
                "systems": {s: {"rel_error": r["systems"][s]["reference_rect_vs_measured_rel"],
                                "En": r["systems"][s]["reference_rect_En"]} for s in systems},
                "verdict": r["verdict_reference_rectangular_series_not_engine"],
            },
        },
        "provenance": r["provenance"],
    }


def _verification() -> tuple[dict, float | None]:
    v = _read_json(OUTPUTS / "V_verification" / "V_series_parallel_results.json")
    checks = v["checks"]
    square = next((c for c in checks if c["check"].startswith("rect series, square duct")), None)
    fre = 2 * square["value"] if square else None  # check stores R·a⁴/(μL) = fRe/2
    return ({"kind": "verification", "counts_toward_B": False, "passed": sum(c["pass"] for c in checks),
             "total": len(checks), "worst_rel_error": max(c["rel_error"] for c in checks),
             "all_pass": bool(v["all_pass"]), "file": "REAL_WORLD_VALIDATION_EVIDENCE/outputs/V_verification/V_series_parallel_results.json"},
            fre)


def _posthoc_paths() -> list[Path]:
    return sorted(OUTPUTS.glob("*/*_posthoc_results.json"))


def _posthoc() -> list[dict]:
    """Analyses run after the pre-registered ones: listed beside their study, never counted toward the B verdict."""
    out = []
    for path in _posthoc_paths():
        doc = _read_json(path)
        doc["file"] = "REAL_WORLD_VALIDATION_EVIDENCE/" + path.relative_to(EVIDENCE).as_posix()
        doc["counts_toward_B"] = False
        doc["verdict_rederived"] = "PASS" if all(v["En"] <= doc.get("tolerance_En", 1.0) for v in doc["systems"].values()) else "FAIL"
        out.append(doc)
    return out


def empirical_validation() -> dict:
    if not (OUTPUTS / "SHA256SUMS.txt").exists():
        return {"status": "EVIDENCE_MISSING", "statement": "The evidence folder REAL_WORLD_VALIDATION_EVIDENCE/outputs is not available on this server.",
                "studies": []}
    verification, fre = _verification()
    studies = [_s1(), _s2(fre)]
    for st in studies:
        st["verdict"] = "PASS" if all(t["verdict"] == "PASS" for t in st["tests"]) else "FAIL"
        st["consistent"] = all(t["verdict"] == t["verdict_rederived"] for t in st["tests"])
    posthoc = _posthoc()
    integrity = _integrity(["S1_poiseuille1846/S1_results.json", "S2_buker2026/S2_results.json",
                            "V_verification/V_series_parallel_results.json"]
                           + [p.relative_to(OUTPUTS).as_posix() for p in _posthoc_paths()])
    passed = sum(s["verdict"] == "PASS" for s in studies)
    consistent = all(s["consistent"] for s in studies)
    status = "PASS" if passed == len(studies) and consistent and integrity["ok"] else "FAIL"
    return {
        "status": status, "passed": passed, "total": len(studies),
        "statement": f"{passed} of {len(studies)} pre-registered comparisons with independent published measurements pass.",
        "scope": "single straight channel flow law only",
        "not_validated": ["multi_branch_network_flow", "dead_volume_washout", "permeability_tracer", "pressure_transients"],
        "studies": studies, "posthoc": posthoc, "supporting_verification": verification,
        "integrity": integrity, "verdicts_consistent_with_numbers": consistent,
        "source": "REAL_WORLD_VALIDATION_EVIDENCE/README.md",
    }
