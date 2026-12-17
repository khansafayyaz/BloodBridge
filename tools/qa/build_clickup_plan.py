"""Build an updated ClickUp import CSV from the original plan plus the work recorded in Git.

The original docs/project-management/BloodBridge_ClickUp_Import.csv is left unchanged (historical record). The
updated plan keeps every original task, updates statuses only where the repository provides evidence, and adds the
SQE improvement milestones with completion dates taken from the referenced commits (no invented activity).

Usage: python tools/qa/build_clickup_plan.py
Output: docs/project-management/BloodBridge_ClickUp_Import_Updated.csv
"""
import csv
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = ROOT / "docs" / "project-management" / "BloodBridge_ClickUp_Import.csv"
UPDATED = ROOT / "docs" / "project-management" / "BloodBridge_ClickUp_Import_Updated.csv"


def commit_date(ref):
    out = subprocess.run(["git", "log", "-1", "--format=%ad", "--date=format:%m/%d/%Y", ref], cwd=ROOT,
                         capture_output=True, text=True)
    return out.stdout.strip()


def find_commit(subject_fragment):
    out = subprocess.run(["git", "log", "--format=%h %s", "-i", f"--grep={subject_fragment}", "-F"], cwd=ROOT,
                         capture_output=True, text=True)
    lines = out.stdout.strip().splitlines()
    return lines[-1].split(" ", 1)[0] if lines else ""


# Updates to original tasks: (status, evidence). Date Completed is filled only from a referenced commit.
ORIGINAL_UPDATES = {
    "Create donor and requester dashboards": ("COMPLETED", "Implemented in the application (web/js/features/dashboard.js); completion date not recorded", None),
    "Create blood request interface": ("COMPLETED", "Create/track/close request UI present; covered by tests/e2e/test_functional_journeys.py", None),
    "Implement donor registration": ("COMPLETED", "Signup + handle_new_user trigger; tests TC07 (tests/api) and signup E2E tests", None),
    "Implement blood request operations": ("COMPLETED", "Create/read/update via RLS; status transitions enforced (DEF-06)", "enforce request status transitions"),
    "Implement donor search": ("COMPLETED", "get_donor_directory RPC + filters; TC12 tests", None),
    "Implement notifications": ("COMPLETED", "Database triggers for matching requests, responses and status changes (present in schema.sql)", None),
    "Create blood requests table": ("COMPLETED", "public.blood_requests in supabase/schema.sql", None),
    "Configure database relationships": ("COMPLETED", "Foreign keys in supabase/schema.sql", None),
    "Configure Row Level Security (RLS)": ("COMPLETED", "RLS on all tables (schema.sql); verified by tests/db/test_rls.py", "add API, database and defect reproduction tests"),
    "Test APIs using Postman": ("IN PROGRESS", "Collection TC07-TC13 created and executed locally with Newman against the mocked backend (31/31 assertions); run against a hosted test project pending", "Postman collection"),
    "Investigate and fix login error handling": ("COMPLETED", "Root cause: start-up race (DEF-01), not error handling", "preserve active authentication view"),
    "Retest invalid-login scenario": ("COMPLETED", "Deterministic delayed-backend regression tests pass", "preserve active authentication view"),
    "Verify application functionality": ("IN PROGRESS", "Automated system tests done; manual end-to-end check on a hosted demo pending", None),
    "Prepare final project documentation": ("IN PROGRESS", "Repository documentation complete (docs/qa); final report document update pending", None),
    "Collect screenshots and testing evidence": ("IN PROGRESS", "UI before/after screenshots and test reports produced; Jira/ClickUp screenshots are manual", None),
}

NEW_TASKS = [
    # (name, list, status, priority, depends_on, description, commit subject fragment)
    ("M0 Repository audit and quality baseline", "Software Quality Engineering", "COMPLETED", "High", "",
     "Baseline assessment (docs/qa/BASELINE_ASSESSMENT.md); 5 passed / 1 failed reproduced", "establish initial software quality baseline"),
    ("M1 Repository restructuring and hygiene", "Software Quality Engineering", "COMPLETED", "High", "M0 Repository audit and quality baseline",
     "web/ supabase/ tests/ docs/ layout; tracked content 19.27 MB -> 1.35 MB; deploy only web/", "document repository restructuring"),
    ("M2 Defect analysis and requirements traceability", "Software Quality Engineering", "COMPLETED", "High", "M1 Repository restructuring and hygiene",
     "Gap analysis, defect register, RTM, test strategy", "document confirmed defects and test strategy"),
    ("M3 Isolated Python testing infrastructure", "Software Testing", "COMPLETED", "High", "M2 Defect analysis and requirements traceability",
     "Local PostgreSQL + Supabase-compatible test gateway; pytest-html/JUnit reports; production safeguards", "establish isolated Python testing infrastructure"),
    ("M4 Functional defect remediation", "Bug Fixes", "COMPLETED", "Urgent", "M3 Isolated Python testing infrastructure",
     "DEF-01..03, 05..11, 16, 20, 21 fixed with failing tests first", "keep sidebar sign-out reachable"),
    ("Implement proposal requirements FR-04/07/15/16/17", "Backend Development", "COMPLETED", "High", "M4 Functional defect remediation",
     "Donation interval, duplicate donor phone, consent, deactivation (migration 20261216110000)", "expose donation interval, deactivation and consent"),
    ("Administrator account diagnosis and recovery procedure", "Bug Fixes", "COMPLETED", "High", "M3 Isolated Python testing infrastructure",
     "docs/ADMIN_ACCOUNT_RECOVERY.md and supabase/admin/set-user-password.mjs; admin login tests", "administrator diagnosis and secure password recovery"),
    ("M5 Security and database integrity", "Software Quality Engineering", "COMPLETED", "High", "M4 Functional defect remediation",
     "CSV injection, self-hosted supabase-js, CSP/HSTS headers; SECURITY_ASSESSMENT.md", "add content security policy"),
    ("M6 JavaScript modularisation", "Frontend Development", "COMPLETED", "Normal", "M5 Security and database integrity",
     "app.js split into ES modules; ESLint 0 problems; max complexity 20 -> 14", "split app.js into domain modules"),
    ("M7 UI/UX and accessibility improvements", "Frontend Development", "COMPLETED", "Normal", "M6 JavaScript modularisation",
     "WCAG AA contrast, labels, focus, mobile login, header; UI audit 37 -> 0 unlabelled controls", "improve accessibility, navigation and feedback"),
    ("M8 Comprehensive SQE test suite", "Software Testing", "COMPLETED", "High", "M7 UI/UX and accessibility improvements",
     "Functional, regression, EP/BVA, decision table, state transition, security, compatibility, performance tests", "expand functional and design-technique coverage"),
    ("Postman collection and environment template (TC07-TC13)", "Software Testing", "COMPLETED", "High", "M3 Isolated Python testing infrastructure",
     "postman/ collection, template and local Newman runner", "Postman collection"),
    ("Jira defect import CSV", "Bug Fixes", "COMPLETED", "Normal", "M2 Defect analysis and requirements traceability",
     "docs/project-management/BloodBridge_Jira_Defects_Import.csv generated from the defect register", "Jira"),
    ("M9 GitHub Actions quality pipeline", "Deployment", "COMPLETED", "Normal", "M8 Comprehensive SQE test suite",
     ".github/workflows/quality.yml", "configure automated software quality checks"),
    ("M10 Final quality assessment and documentation", "Deployment", "COMPLETED", "High", "M9 GitHub Actions quality pipeline",
     "FINAL_QUALITY_ASSESSMENT.md, README, demonstration guide", "publish final software quality assessment"),
    ("Import defects into Jira", "Bug Fixes", "TO DO", "Normal", "Jira defect import CSV",
     "Manual: Jira > System > External system import > CSV with BloodBridge_Jira_Defects_Import.csv", ""),
    ("Run Postman collection against a dedicated Supabase test project", "Software Testing", "TO DO", "High",
     "Postman collection and environment template (TC07-TC13)", "Manual; see postman/README.md option 2", ""),
    ("Reset administrator password (owner)", "Backend Development", "TO DO", "Urgent",
     "Administrator account diagnosis and recovery procedure", "Owner runs the read-only diagnosis, then a supported recovery option", ""),
    ("Apply database migrations to the shared project (owner approval)", "Database Integration", "TO DO", "High",
     "M5 Security and database integrity", "Back up, run pre-checks, apply supabase/migrations in order (SECURITY_ASSESSMENT.md section 4)", ""),
    ("Instructor decision: technology change and blood-stock requirements FR-08/09/11", "Software Quality Engineering", "TO DO", "High",
     "M2 Defect analysis and requirements traceability", "Stack change (Flask/MySQL -> Supabase) and stock module scope need approval", ""),
    ("Review and merge feature pull request (owner approval)", "Deployment", "TO DO", "High", "M10 Final quality assessment and documentation",
     "feat/bloodbridge-sqe-finalization -> main", ""),
    ("Usability study with first-time users (NFR-02)", "Software Testing", "TO DO", "Low", "M7 UI/UX and accessibility improvements",
     "Manual study with 5 participants; not automatable", ""),
]


def main():
    with ORIGINAL.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    fields = list(rows[0].keys()) + ["Depends On", "Evidence"]
    out = []
    for row in rows:
        row = dict(row)
        row["Depends On"] = ""
        row["Evidence"] = ""
        if row["Task Name"] in ORIGINAL_UPDATES:
            status, evidence, fragment = ORIGINAL_UPDATES[row["Task Name"]]
            commit = find_commit(fragment) if fragment else ""
            if row["Status"] != status:
                row["Status"] = status
                row["Date Completed"] = commit_date(commit) if (commit and status == "COMPLETED") else row["Date Completed"]
            row["Evidence"] = evidence + (f" (commit {commit})" if commit else "")
        if row["Task Name"] == "Retest invalid-login scenario":
            row["Depends On"] = "Investigate and fix login error handling"
        out.append(row)
    for name, lst, status, priority, depends, desc, fragment in NEW_TASKS:
        commit = find_commit(fragment) if fragment else ""
        done = commit_date(commit) if (commit and status == "COMPLETED") else ""
        out.append({"Task Name": name, "List": lst, "Status": status if (status != "COMPLETED" or commit) else "IN PROGRESS",
                    "Priority": priority, "Start Date": "12/16/2026" if status != "TO DO" else "", "Due Date": "",
                    "Date Completed": done, "Task Description": desc, "Depends On": depends,
                    "Evidence": f"commit {commit}" if commit else ""})
    with UPDATED.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(out)
    print(f"Wrote {UPDATED.relative_to(ROOT)}: {len(out)} tasks")


if __name__ == "__main__":
    main()
