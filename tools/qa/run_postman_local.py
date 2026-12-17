"""Run the Postman collection with Newman against the isolated local stack (never production).

Starts a throw-away PostgreSQL database with the BloodBridge schema and migrations, the Supabase-compatible test
gateway (Auth emulated, PostgREST subset over real SQL/RLS), seeds a synthetic requester and reviewed donor, writes a
temporary environment file and runs Newman.

Usage:  python tools/qa/run_postman_local.py        (requires Node.js; Newman is fetched by npx)
Reports: reports/postman/newman-junit.xml and reports/postman/newman-summary.json
"""
import json
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tests.support.db import TestDatabase, create_user  # noqa: E402
from tests.support.gateway import Gateway  # noqa: E402

COLLECTION = ROOT / "postman" / "BloodBridge.postman_collection.json"
TEMPLATE = ROOT / "postman" / "BloodBridge.postman_environment.template.json"
OUT = ROOT / "reports" / "postman"
NEWMAN = "newman@6.2.1"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    password = "Pm!" + secrets.token_urlsafe(9)
    db = TestDatabase().start()
    try:
        db.apply_all()
        with db.connect(autocommit=True) as conn:
            create_user(conn, "requester@example.test", password, "requester", full_name="Postman Requester",
                        city="Lahore", phone="+92 300 8000001")
            create_user(conn, "donor.postman@example.test", password, "donor", full_name="Postman Donor",
                        blood_group="O+", city="Lahore", verified=True, availability=True, phone="+92 300 8000002")
        gateway = Gateway(db.url).start()
        try:
            env = json.loads(TEMPLATE.read_text(encoding="utf-8"))
            values = {"supabase_url": gateway.url, "anon_key": gateway.anon_key, "requester_email": "requester@example.test",
                      "requester_password": password, "test_password": "Pm!" + secrets.token_urlsafe(9)}
            for item in env["values"]:
                if item["key"] in values:
                    item["value"] = values[item["key"]]
            env_path = OUT / "local-environment.json"  # contains throw-away secrets for this run only (git-ignored)
            env_path.write_text(json.dumps(env, indent=2), encoding="utf-8")
            command = ["npx", "--yes", NEWMAN, "run", str(COLLECTION), "-e", str(env_path),
                       "--reporters", "cli,junit,json",
                       "--reporter-junit-export", str(OUT / "newman-junit.xml"),
                       "--reporter-json-export", str(OUT / "newman-summary.json")]
            result = subprocess.run(command, cwd=ROOT, shell=sys.platform == "win32")
            env_path.unlink(missing_ok=True)
            return result.returncode
        finally:
            gateway.stop()
    finally:
        db.stop()


if __name__ == "__main__":
    sys.exit(main())
