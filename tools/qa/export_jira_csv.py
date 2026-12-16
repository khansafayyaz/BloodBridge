"""Export docs/qa/DEFECT_REGISTER.csv to a Jira-compatible CSV for Jira's "External System Import > CSV".

Usage: python tools/qa/export_jira_csv.py
Output: docs/project-management/BloodBridge_Jira_Defects_Import.csv

Mapping (choose these in Jira's field-mapping step):
  Summary -> Summary, Issue Type -> Issue Type (Bug), Priority -> Priority, Status -> Status,
  Resolution -> Resolution, Labels (repeated) -> Labels, Description -> Description, Component -> Component/s,
  External ID -> a text custom field or labels. No issue keys, assignees or dates are invented.
"""
import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "docs" / "qa" / "DEFECT_REGISTER.csv"
TARGET = ROOT / "docs" / "project-management" / "BloodBridge_Jira_Defects_Import.csv"

PRIORITY = {"P1": "High", "P2": "Medium", "P3": "Low", "P4": "Lowest"}


def status_of(resolution):
    if resolution.startswith("Resolved"):
        return "Done", "Done"
    if resolution.startswith("In progress"):
        return "In Progress", ""
    return "To Do", ""


def description(row):
    parts = [
        f"*Defect ID:* {row['ID']}" + (f" (legacy: {row['Legacy ID']})" if row["Legacy ID"] not in ("", "—") else ""),
        f"*Severity:* {row['Severity']}    *Verification:* {row['Verification Status']}",
        "", "h3. Description", row["Description"],
        "", "h3. Location", "{{" + row["Code Location"] + "}}",
        "", "h3. Steps to reproduce", row["Reproduction Steps"],
        "", "h3. Expected result", row["Expected Result"],
        "", "h3. Actual result", row["Actual Result"],
        "", "h3. Evidence", row["Evidence"],
        "", "h3. Correction", row["Proposed Correction"],
        "", "h3. Regression test", "{{" + row["Regression Test"] + "}}",
        "", f"*Resolution status in repository:* {row['Resolution Status']}",
    ]
    return "\n".join(parts)


def main():
    with SOURCE.open(encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))
    header = ["Summary", "Issue Type", "Priority", "Status", "Resolution", "Component", "Labels", "Labels", "Labels",
              "External ID", "Description"]
    with TARGET.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(header)
        for row in rows:
            status, resolution = status_of(row["Resolution Status"])
            labels = ["bloodbridge", f"severity-{row['Severity'].lower()}",
                      "needs-decision" if row["Resolution Status"].startswith("Deferred") else
                      row["Verification Status"].lower().replace(" ", "-").split("-(")[0]]
            writer.writerow([f"[{row['ID']}] {row['Title']}", "Bug", PRIORITY.get(row["Priority"], "Medium"), status,
                             resolution, row["Module"].split(" / ")[0], *labels, row["ID"], description(row)])
    print(f"Wrote {TARGET.relative_to(ROOT)} ({len(rows)} issues)")


if __name__ == "__main__":
    main()
