"""Compute the quality metrics quoted in docs/qa/FINAL_QUALITY_ASSESSMENT.md from repository artifacts.

Sources: docs/qa/DEFECT_REGISTER.csv, docs/qa/REQUIREMENTS_TRACEABILITY_MATRIX.csv, a pytest JUnit XML file and Git.
Usage: python tools/qa/quality_metrics.py [--junit reports/junit.xml]
Prints JSON. Definitions:
  defect resolution rate = resolved / confirmed (confirmed = runtime-reproduced + code-confirmed)
  test pass rate          = passed / (passed + failed + errors)   (skipped and xfailed reported separately)
  requirements coverage   = requirements with >= 1 automated test / all requirements in the RTM
"""
import argparse
import csv
import json
import subprocess
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def read_csv(path):
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def tracked_bytes(ref):
    out = subprocess.run(["git", "ls-tree", "-r", "-l", ref], cwd=ROOT, capture_output=True, text=True).stdout
    sizes = [int(line.split()[3]) for line in out.splitlines() if line.split()[3].isdigit()]
    return {"files": len(sizes), "bytes": sum(sizes)}


def junit(path):
    counts = Counter()
    if not path.exists():
        return {}
    for case in ET.parse(path).getroot().iter("testcase"):
        if case.find("failure") is not None:
            counts["failed"] += 1
        elif case.find("error") is not None:
            counts["errors"] += 1
        elif case.find("skipped") is not None:
            kind = "xfailed" if "xfail" in (case.find("skipped").get("type", "") + case.find("skipped").get("message", "")).lower() else "skipped"
            counts[kind] += 1
        else:
            counts["passed"] += 1
    executed = counts["passed"] + counts["failed"] + counts["errors"]
    return {**counts, "total": sum(counts.values()),
            "pass_rate": round(counts["passed"] / executed * 100, 2) if executed else None}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--junit", default=str(ROOT / "reports" / "junit.xml"))
    args = parser.parse_args()
    defects = read_csv(ROOT / "docs" / "qa" / "DEFECT_REGISTER.csv")
    rtm = read_csv(ROOT / "docs" / "qa" / "REQUIREMENTS_TRACEABILITY_MATRIX.csv")
    confirmed = [d for d in defects if d["Verification Status"] in ("Runtime-reproduced", "Code-confirmed")]
    resolved = [d for d in confirmed if d["Resolution Status"].startswith("Resolved")]
    metrics = {
        "defects": {
            "registered": len(defects),
            "by_verification": Counter(d["Verification Status"] for d in defects),
            "confirmed": len(confirmed),
            "resolved_confirmed": len(resolved),
            "remaining_confirmed": len(confirmed) - len(resolved),
            "resolution_rate_pct": round(len(resolved) / len(confirmed) * 100, 2) if confirmed else None,
            "severity_all": Counter(d["Severity"] for d in defects),
            "severity_remaining": Counter(d["Severity"] for d in defects if not d["Resolution Status"].startswith("Resolved")),
            "status": Counter(d["Resolution Status"].split(" (")[0] for d in defects),
        },
        "requirements": {
            "total": len(rtm),
            "with_automated_tests": sum(1 for r in rtm if r.get("Automated Tests")),
            "implementation_status": Counter(r["Implementation Status"] for r in rtm),
        },
        "tests": junit(Path(args.junit)),
        "repository": {"baseline_53bbb07": tracked_bytes("53bbb07"), "head": tracked_bytes("HEAD")},
    }
    req = metrics["requirements"]
    req["coverage_pct"] = round(req["with_automated_tests"] / req["total"] * 100, 2)
    print(json.dumps(metrics, indent=1, default=dict))


if __name__ == "__main__":
    main()
