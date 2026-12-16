"""Backends for HTTP API tests.

* ``LocalBackend``: the test gateway over a real PostgreSQL database (auth emulated, RLS real).
* ``SupabaseBackend``: an official Supabase stack (e.g. ``supabase start`` in CI) given by
  ``BLOODBRIDGE_API_URL`` / ``BLOODBRIDGE_API_ANON_KEY`` / ``BLOODBRIDGE_API_SERVICE_KEY``. The URL must be local
  or an explicitly configured dedicated test project (see tests/support/safety.py).
"""
import os

import requests

from .db import create_user
from .safety import assert_safe_backend_url

APP_TABLES = ["notifications", "request_responses", "donation_history", "blood_requests", "contact_messages"]


class Client:
    """Small Supabase REST/Auth client used by the tests (mirrors what supabase-js sends)."""

    def __init__(self, url, anon_key, access_token=None):
        self.url = url.rstrip("/")
        self.anon_key = anon_key
        self.access_token = access_token

    def headers(self, extra=None):
        token = self.access_token or self.anon_key
        h = {"apikey": self.anon_key, "Authorization": f"Bearer {token}", "Content-Type": "application/json"}
        h.update(extra or {})
        return h

    def rpc(self, name, args=None):
        return requests.post(f"{self.url}/rest/v1/rpc/{name}", json=args or {}, headers=self.headers(), timeout=20)

    def select(self, table, query="select=*"):
        return requests.get(f"{self.url}/rest/v1/{table}?{query}", headers=self.headers(), timeout=20)

    def insert(self, table, row, returning=True):
        prefer = {"Prefer": "return=representation"} if returning else {}
        return requests.post(f"{self.url}/rest/v1/{table}", json=row, headers=self.headers(prefer), timeout=20)

    def update(self, table, query, values, returning=True):
        prefer = {"Prefer": "return=representation"} if returning else {}
        return requests.patch(f"{self.url}/rest/v1/{table}?{query}", json=values, headers=self.headers(prefer),
                              timeout=20)

    def delete(self, table, query):
        return requests.delete(f"{self.url}/rest/v1/{table}?{query}",
                               headers=self.headers({"Prefer": "return=representation"}), timeout=20)

    def sign_up(self, email, password, data=None):
        return requests.post(f"{self.url}/auth/v1/signup", json={"email": email, "password": password,
                                                                  "data": data or {}},
                             headers=self.headers(), timeout=20)

    def sign_in(self, email, password):
        return requests.post(f"{self.url}/auth/v1/token?grant_type=password",
                             json={"email": email, "password": password}, headers=self.headers(), timeout=20)

    def as_user(self, email, password):
        response = self.sign_in(email, password)
        response.raise_for_status()
        return Client(self.url, self.anon_key, response.json()["access_token"])


class LocalBackend:
    kind = "gateway (emulated auth, real PostgreSQL/RLS)"

    def __init__(self, test_db, gateway):
        self.db = test_db
        self.url = gateway.url
        self.anon_key = gateway.anon_key
        self.service_key = gateway.service_key

    def anon(self):
        return Client(self.url, self.anon_key)

    def service(self):
        return Client(self.url, self.anon_key, self.service_key)

    def reset(self):
        self.db.truncate_all()

    def create_user(self, email, password="Test@12345", role="requester", **profile):
        with self.db.connect(autocommit=True) as conn:
            return create_user(conn, email, password, role, **profile)

    def sql(self, query, params=()):
        with self.db.connect(autocommit=True) as conn:
            cur = conn.execute(query, params)
            return cur.fetchall() if cur.description else None


class SupabaseBackend:
    kind = "official Supabase stack"

    def __init__(self):
        self.url = assert_safe_backend_url(os.environ["BLOODBRIDGE_API_URL"]).rstrip("/")
        self.anon_key = os.environ["BLOODBRIDGE_API_ANON_KEY"]
        self.service_key = os.environ["BLOODBRIDGE_API_SERVICE_KEY"]

    def _admin(self):
        return {"apikey": self.service_key, "Authorization": f"Bearer {self.service_key}",
                "Content-Type": "application/json"}

    def anon(self):
        return Client(self.url, self.anon_key)

    def service(self):
        return Client(self.url, self.service_key, self.service_key)

    def reset(self):
        svc = self.service()
        for table in APP_TABLES:
            svc.delete(table, "id=not.is.null")
        users = requests.get(f"{self.url}/auth/v1/admin/users?per_page=1000", headers=self._admin(), timeout=30)
        users.raise_for_status()
        for user in users.json().get("users", []):
            requests.delete(f"{self.url}/auth/v1/admin/users/{user['id']}", headers=self._admin(), timeout=30)

    def create_user(self, email, password="Test@12345", role="requester", *, full_name=None, verified=None,
                    availability=None, **meta):
        metadata = {"full_name": full_name or email.split("@")[0].replace(".", " ").title(),
                    "role": "donor" if role == "donor" else "requester", **meta}
        response = requests.post(f"{self.url}/auth/v1/admin/users", headers=self._admin(), timeout=30,
                                 json={"email": email, "password": password, "email_confirm": True,
                                       "user_metadata": metadata})
        response.raise_for_status()
        user_id = response.json()["id"]
        updates = {}
        if role == "admin":
            updates["role"] = "admin"
        if verified is not None:
            updates["verified"] = verified
        if availability is not None:
            updates["availability"] = availability
        if updates:
            self.service().update("profiles", f"id=eq.{user_id}", updates).raise_for_status()
        return user_id

    def sql(self, query, params=()):
        raise NotImplementedError("direct SQL is not available against the official stack")


def select_backend(request):
    if os.environ.get("BLOODBRIDGE_API_URL"):
        return SupabaseBackend()
    return LocalBackend(request.getfixturevalue("test_db"), request.getfixturevalue("gateway"))
