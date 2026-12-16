"""Render docs/qa/DEFECT_REGISTER.md from docs/qa/DEFECT_REGISTER.csv (the single source of truth).

Usage: python tools/qa/render_defect_register.py
"""
import csv
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = ROOT / "docs" / "qa" / "DEFECT_REGISTER.csv"
MD_PATH = ROOT / "docs" / "qa" / "DEFECT_REGISTER.md"
SEVERITY_ORDER = ["Critical", "High", "Medium", "Low"]


def cell(text):
    return (text or "").replace("|", r"\|").replace("\n", " ")


def main():
    with CSV_PATH.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    sev = Counter(r["Severity"] for r in rows)
    status = Counter(r["Resolution Status"].split(" (")[0] for r in rows)
    verif = Counter(r["Verification Status"].split(" (")[0] for r in rows)

    out = [
        "# BloodBridge — Defect Register",
        "",
        "> Generated from `docs/qa/DEFECT_REGISTER.csv` by `tools/qa/render_defect_register.py`. "
        "Edit the CSV, then re-run the script.",
        "",
        "Verification status: **Runtime-reproduced** (observed by executing the application or tests), "
        "**Code-confirmed** (deterministic from code/schema reading), **Suspected** (plausible, needs reproduction "
        "or a decision), **Blocked** (cannot be investigated with available environments).",
        "",
        "## Summary",
        "",
        "| Severity | Count |",
        "|---|---|",
        *[f"| {s} | {sev.get(s, 0)} |" for s in SEVERITY_ORDER],
        f"| **Total** | **{len(rows)}** |",
        "",
        "| Resolution status | Count |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in sorted(status.items())],
        "",
        "| Verification status | Count |",
        "|---|---|",
        *[f"| {k} | {v} |" for k, v in sorted(verif.items())],
        "",
        "## Register",
        "",
        "| ID | Legacy | Module | Title | Severity | Priority | Verification | Status |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        out.append(
            f"| [{r['ID']}](#{r['ID'].lower()}) | {cell(r['Legacy ID'])} | {cell(r['Module'])} | {cell(r['Title'])} | "
            f"{r['Severity']} | {r['Priority']} | {cell(r['Verification Status'])} | {cell(r['Resolution Status'])} |"
        )
    out.append("")
    out.append("## Details")
    for r in rows:
        out += [
            "",
            f"### {r['ID']}",
            "",
            f"**{r['Title']}**",
            "",
            "| Field | Value |",
            "|---|---|",
        ]
        for key in ["Legacy ID", "Module", "Description", "Code Location", "Reproduction Steps", "Expected Result",
                    "Actual Result", "Severity", "Priority", "Evidence", "Verification Status",
                    "Proposed Correction", "Regression Test", "Resolution Status"]:
            out.append(f"| {key} | {cell(r[key])} |")
    MD_PATH.write_text("\n".join(out) + "\n", encoding="utf-8")
    print(f"Wrote {MD_PATH.relative_to(ROOT)} ({len(rows)} defects)")


if __name__ == "__main__":
    main()
