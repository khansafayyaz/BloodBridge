"""TEST-ONLY Supabase-compatible API gateway.

Implements the subset of the Supabase HTTP API that web/js/app.js and the tests use:

* ``/auth/v1/*``: an emulation of Supabase Auth (GoTrue) for e-mail/password users stored in ``auth.users``.
* ``/rest/v1/*``: a PostgREST-compatible subset (select/filters/order/limit, insert, update, delete, RPC).

Every data request runs inside PostgreSQL as the role carried by the JWT (``anon``, ``authenticated`` or
``service_role``) with ``request.jwt.claims`` set, exactly like PostgREST. Row Level Security, grants, triggers,
constraints and SECURITY DEFINER functions therefore execute for real. What is emulated is the HTTP translation
layer and Auth; tests that depend on Supabase's own services must also run against the official stack (CI).

Test-only control endpoints under ``/__test__/`` allow deterministic fault injection (latency, errors) and inspection
of received requests. The server binds to 127.0.0.1 only.
"""
import datetime as dt
import decimal
import json
import queue
import re
import secrets
import socket
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qsl, urlparse

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from . import jwt as jwt_tools
from .db import hash_password, verify_password

IDENT = re.compile(r"^[a-z_][a-z0-9_]*$")
FILTER_OPS = {"eq": "=", "neq": "<>", "gt": ">", "gte": ">=", "lt": "<", "lte": "<=", "like": "like", "ilike": "ilike"}
RESERVED_PARAMS = {"select", "order", "limit", "offset", "on_conflict", "columns"}
SQLSTATE_HTTP = {"23505": 409, "23503": 409, "42501": 403, "PGRST116": 406, "42883": 404, "42P01": 404}
ACCESS_TTL = 3600


def _json_default(value):
    if isinstance(value, (dt.datetime, dt.date, dt.time)):
        return value.isoformat()
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, decimal.Decimal):
        return float(value)
    raise TypeError(f"not JSON serialisable: {type(value)}")


def dumps(value):
    return json.dumps(value, default=_json_default)


class _QuietServer(ThreadingHTTPServer):
    """Ignore clients that disconnect abruptly (browsers closing at the end of a test).

    The default listen backlog (5) overflows on Windows when a browser requests many ES modules at once.
    """

    request_queue_size = 128

    def handle_error(self, request, client_address):
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionError, socket.timeout)):
            return
        super().handle_error(request, client_address)


class ApiError(Exception):
    def __init__(self, status, body):
        super().__init__(body)
        self.status = status
        self.body = body


def pg_error(exc: psycopg.Error, role: str) -> ApiError:
    state = getattr(exc, "sqlstate", None) or "XX000"
    diag = getattr(exc, "diag", None)
    status = SQLSTATE_HTTP.get(state, 400)
    if state == "42501" and role == "anon":
        status = 401
    if state.startswith("08") or state.startswith("57"):
        status = 503
    return ApiError(status, {
        "code": state,
        "message": (diag.message_primary if diag and diag.message_primary else str(exc)).strip(),
        "details": diag.message_detail if diag else None,
        "hint": diag.message_hint if diag else None,
    })


class Pool:
    def __init__(self, url, size=6):
        self._q = queue.Queue()
        for _ in range(size):
            self._q.put(psycopg.connect(url, row_factory=dict_row))

    def get(self):
        return self._q.get(timeout=30)

    def put(self, conn):
        if conn.closed:
            return
        if conn.info.transaction_status != psycopg.pq.TransactionStatus.IDLE:
            conn.rollback()
        self._q.put(conn)

    def close(self):
        while not self._q.empty():
            self._q.get_nowait().close()


class GatewayState:
    """Mutable, thread-safe state shared by request handlers (faults, request log, refresh tokens)."""

    def __init__(self):
        self.lock = threading.Lock()
        self.faults = []
        self.log = []
        self.refresh_tokens = {}

    def match_fault(self, method, path):
        with self.lock:
            for rule in self.faults:
                if rule.get("times", 1) == 0:
                    continue
                if path.startswith(rule["path_prefix"]) and rule.get("method", method) == method:
                    if "times" in rule:
                        rule["times"] -= 1
                    return dict(rule)
        return None


class Gateway:
    def __init__(self, db_url, jwt_secret=None, host="127.0.0.1", port=0):
        self.jwt_secret = jwt_secret or secrets.token_urlsafe(32)
        self.pool = Pool(db_url)
        self.state = GatewayState()
        now = int(time.time())
        self.anon_key = jwt_tools.encode({"role": "anon", "iss": "bloodbridge-test", "iat": now,
                                          "exp": now + 10 * 365 * 86400}, self.jwt_secret)
        self.service_key = jwt_tools.encode({"role": "service_role", "iss": "bloodbridge-test", "iat": now,
                                             "exp": now + 10 * 365 * 86400}, self.jwt_secret)
        gateway = self

        class Handler(_Handler):
            gw = gateway

        self.httpd = _QuietServer((host, port), Handler)
        self.httpd.daemon_threads = True
        self.url = f"http://{host}:{self.httpd.server_address[1]}"
        self._thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def start(self):
        self._thread.start()
        return self

    def stop(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.pool.close()

    # ---- auth helpers ---------------------------------------------------------------------------------------
    def user_json(self, row):
        return {
            "id": str(row["id"]), "aud": "authenticated", "role": "authenticated", "email": row["email"],
            "email_confirmed_at": _json_default(row["email_confirmed_at"]) if row["email_confirmed_at"] else None,
            "confirmed_at": _json_default(row["email_confirmed_at"]) if row["email_confirmed_at"] else None,
            "phone": "", "app_metadata": row["raw_app_meta_data"], "user_metadata": row["raw_user_meta_data"],
            "identities": [], "is_anonymous": False,
            "created_at": _json_default(row["created_at"]), "updated_at": _json_default(row["updated_at"]),
            "last_sign_in_at": _json_default(row["last_sign_in_at"]) if row["last_sign_in_at"] else None,
        }

    def session_json(self, row):
        now = int(time.time())
        access = jwt_tools.encode({
            "sub": str(row["id"]), "role": "authenticated", "aud": "authenticated", "email": row["email"],
            "iat": now, "exp": now + ACCESS_TTL, "session_id": str(uuid.uuid4()),
        }, self.jwt_secret)
        refresh = secrets.token_urlsafe(24)
        with self.state.lock:
            self.state.refresh_tokens[refresh] = str(row["id"])
        return {"access_token": access, "token_type": "bearer", "expires_in": ACCESS_TTL,
                "expires_at": now + ACCESS_TTL, "refresh_token": refresh, "user": self.user_json(row)}

    def claims_from(self, headers):
        auth = headers.get("Authorization", "")
        token = auth[7:] if auth.lower().startswith("bearer ") else headers.get("apikey", "")
        if not token:
            raise ApiError(401, {"code": "PGRST302", "message": "Anonymous access is disabled", "details": None, "hint": None})
        try:
            claims = jwt_tools.decode(token, self.jwt_secret)
        except ValueError as exc:
            raise ApiError(401, {"code": "PGRST301", "message": f"JWT invalid: {exc}", "details": None,
                                 "hint": None}) from exc
        if claims.get("role") not in ("anon", "authenticated", "service_role"):
            raise ApiError(401, {"code": "PGRST301", "message": "Unknown role", "details": None, "hint": None})
        return claims


class _Handler(BaseHTTPRequestHandler):
    gw: Gateway = None
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):  # keep pytest output clean
        pass

    # ---- plumbing ---------------------------------------------------------------------------------------------
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", self.headers.get("Origin") or "*")
        self.send_header("Access-Control-Allow-Credentials", "true")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, PUT, DELETE, OPTIONS")
        self.send_header("Access-Control-Allow-Headers",
                         self.headers.get("Access-Control-Request-Headers") or "authorization, apikey, content-type")
        self.send_header("Access-Control-Expose-Headers", "Content-Range, X-Supabase-Api-Version")
        self.send_header("Vary", "Origin")

    def _send(self, status, body=None, extra_headers=None):
        payload = b"" if body is None else (body if isinstance(body, bytes) else dumps(body).encode())
        self.send_response(status)
        self._cors()
        if body is not None:
            self.send_header("Content-Type", "application/json; charset=utf-8")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        if payload:
            self.wfile.write(payload)

    def _body(self):
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if not raw:
            return None
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            raise ApiError(400, {"code": "PGRST102", "message": "Invalid JSON body", "details": None, "hint": None}) from None

    def do_OPTIONS(self):
        self._send(204)

    def do_GET(self):
        self._dispatch("GET")

    def do_POST(self):
        self._dispatch("POST")

    def do_PATCH(self):
        self._dispatch("PATCH")

    def do_PUT(self):
        self._dispatch("PUT")

    def do_DELETE(self):
        self._dispatch("DELETE")

    def _dispatch(self, method):
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qsl(parsed.query, keep_blank_values=True)
        started = time.time()
        status = 500
        try:
            if path.startswith("/__test__/"):
                status, body = self._control(method, path)
                self._send(status, body)
                return
            fault = self.gw.state.match_fault(method, path)
            if fault and fault.get("delay_ms"):
                time.sleep(fault["delay_ms"] / 1000)
            if fault and fault.get("status"):
                status = fault["status"]
                self._send(status, fault.get("body") or {"code": "TEST", "message": "Injected test failure",
                                                         "details": None, "hint": None})
                return
            body = self._body()
            if path.startswith("/auth/v1/"):
                status, payload, headers = self._auth(method, path[len("/auth/v1/"):], dict(params), body)
            elif path.startswith("/rest/v1/"):
                status, payload, headers = self._rest(method, path[len("/rest/v1/"):], params, body)
            else:
                status, payload, headers = 404, {"message": "not found"}, {}
            self._send(status, payload, headers)
        except ApiError as exc:
            status = exc.status
            self._send(exc.status, exc.body)
        except Exception as exc:  # pragma: no cover - surfaced to the test as HTTP 500
            status = 500
            self._send(500, {"code": "XX000", "message": f"gateway error: {exc}", "details": None, "hint": None})
        finally:
            with self.gw.state.lock:
                self.gw.state.log.append({"method": method, "path": path, "query": parsed.query, "status": status,
                                          "ms": round((time.time() - started) * 1000, 1), "at": time.time()})

    # ---- test control ----------------------------------------------------------------------------------------
    def _control(self, method, path):
        state = self.gw.state
        if path == "/__test__/faults" and method == "POST":
            rules = self._body() or []
            with state.lock:
                state.faults = list(rules)
            return 200, {"faults": len(rules)}
        if path == "/__test__/reset" and method == "POST":
            with state.lock:
                state.faults, state.log = [], []
            return 200, {"reset": True}
        if path == "/__test__/requests" and method == "GET":
            with state.lock:
                return 200, list(state.log)
        return 404, {"message": "unknown control endpoint"}

    # ---- auth ------------------------------------------------------------------------------------------------
    def _auth_error(self, status, code, msg):
        return ApiError(status, {"code": status, "error_code": code, "msg": msg})

    def _fetch_user(self, conn, where, value):
        return conn.execute(sql.SQL("select * from auth.users where {} = %s").format(sql.Identifier(where)),
                            (value,)).fetchone()

    def _auth(self, method, route, params, body):
        body = body or {}
        conn = self.gw.pool.get()
        try:
            with conn.transaction():
                if route == "signup" and method == "POST":
                    email = (body.get("email") or "").strip().lower()
                    password = body.get("password") or ""
                    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                        raise self._auth_error(400, "validation_failed", "Unable to validate email address: invalid format")
                    if len(password) < 6:
                        raise self._auth_error(422, "weak_password", "Password should be at least 6 characters.")
                    if self._fetch_user(conn, "email", email):
                        raise self._auth_error(422, "user_already_exists", "User already registered")
                    try:
                        with conn.transaction():
                            row = conn.execute(
                                "insert into auth.users (email, encrypted_password, email_confirmed_at,"
                                " raw_user_meta_data, last_sign_in_at) values (%s, %s, now(), %s::jsonb, now()) returning *",
                                (email, hash_password(password), json.dumps(body.get("data") or {})),
                            ).fetchone()
                    except psycopg.Error:
                        # Supabase Auth reports trigger/constraint failures during signup this way.
                        raise self._auth_error(500, "unexpected_failure", "Database error saving new user") from None
                    return 200, self.gw.session_json(row), {}
                if route == "token" and method == "POST":
                    grant = params.get("grant_type")
                    if grant == "password":
                        email = (body.get("email") or "").strip().lower()
                        row = self._fetch_user(conn, "email", email)
                        if not row or not verify_password(body.get("password") or "", row["encrypted_password"]):
                            raise self._auth_error(400, "invalid_credentials", "Invalid login credentials")
                        row = conn.execute("update auth.users set last_sign_in_at = now() where id = %s returning *",
                                           (row["id"],)).fetchone()
                        return 200, self.gw.session_json(row), {}
                    if grant == "refresh_token":
                        with self.gw.state.lock:
                            user_id = self.gw.state.refresh_tokens.pop(body.get("refresh_token"), None)
                        row = self._fetch_user(conn, "id", user_id) if user_id else None
                        if not row:
                            raise self._auth_error(400, "refresh_token_not_found", "Invalid Refresh Token: Refresh Token Not Found")
                        return 200, self.gw.session_json(row), {}
                    raise self._auth_error(400, "unsupported_grant_type", "unsupported grant type")
                if route == "recover" and method == "POST":
                    return 200, {}, {}
                if route == "logout" and method == "POST":
                    return 204, None, {}
                if route == "user":
                    claims = self.gw.claims_from(self.headers)
                    if claims.get("role") != "authenticated":
                        raise self._auth_error(401, "no_authorization", "This endpoint requires a valid user JWT")
                    row = self._fetch_user(conn, "id", claims["sub"])
                    if not row:
                        raise self._auth_error(404, "user_not_found", "User not found")
                    if method == "PUT":
                        if body.get("password"):
                            if len(body["password"]) < 6:
                                raise self._auth_error(422, "weak_password", "Password should be at least 6 characters.")
                            row = conn.execute(
                                "update auth.users set encrypted_password = %s, updated_at = now() where id = %s returning *",
                                (hash_password(body["password"]), row["id"]),
                            ).fetchone()
                    return 200, self.gw.user_json(row), {}
                if route == "settings":
                    return 200, {"external": {"email": True}, "mailer_autoconfirm": True}, {}
                raise self._auth_error(404, "not_found", f"Unsupported auth route {route}")
        finally:
            self.gw.pool.put(conn)

    # ---- rest ------------------------------------------------------------------------------------------------
    def _begin_as(self, conn, claims):
        role = claims["role"]
        conn.execute(sql.SQL("set local role {}").format(sql.Identifier(role)))
        conn.execute("select set_config('request.jwt.claims', %s, true)", (json.dumps(claims),))
        conn.execute("select set_config('request.jwt.claim.sub', %s, true)", (claims.get("sub", ""),))
        conn.execute("select set_config('request.jwt.claim.role', %s, true)", (role,))
        conn.execute("set local statement_timeout = '10s'")

    def _where(self, params):
        clauses, values = [], []
        for key, raw in params:
            if key in RESERVED_PARAMS:
                continue
            if not IDENT.match(key):
                raise ApiError(400, {"code": "PGRST100", "message": f"bad column {key}", "details": None, "hint": None})
            negate = raw.startswith("not.")
            expr = raw[4:] if negate else raw
            op, _, value = expr.partition(".")
            col = sql.Identifier(key)
            if op in FILTER_OPS:
                clause = sql.SQL("{} {} %s").format(col, sql.SQL(FILTER_OPS[op]))
                values.append(value)
            elif op == "in":
                items = [v.strip().strip('"') for v in value.strip("()").split(",") if v.strip()]
                clause = sql.SQL("{}::text = any(%s::text[])").format(col)
                values.append(items)
            elif op == "is":
                lit = {"null": "null", "true": "true", "false": "false"}.get(value)
                if not lit:
                    raise ApiError(400, {"code": "PGRST100", "message": "bad is. value", "details": None, "hint": None})
                clause = sql.SQL("{} is " + lit).format(col)
            else:
                raise ApiError(400, {"code": "PGRST100", "message": f"unsupported operator {op}", "details": None,
                                     "hint": None})
            clauses.append(sql.SQL("not ({})").format(clause) if negate else clause)
        if not clauses:
            return sql.SQL(""), values
        return sql.SQL(" where ") + sql.SQL(" and ").join(clauses), values

    def _select_list(self, params):
        select = dict(params).get("select", "*") or "*"
        if select.strip() == "*":
            return sql.SQL("*")
        cols = [c.strip() for c in select.split(",")]
        if not all(IDENT.match(c) for c in cols):
            raise ApiError(400, {"code": "PGRST100", "message": "unsupported select", "details": None, "hint": None})
        return sql.SQL(", ").join(sql.Identifier(c) for c in cols)

    def _order(self, params):
        order = dict(params).get("order")
        if not order:
            return sql.SQL("")
        parts = []
        for item in order.split(","):
            bits = item.split(".")
            if not IDENT.match(bits[0]):
                raise ApiError(400, {"code": "PGRST100", "message": "bad order", "details": None, "hint": None})
            direction = sql.SQL(" desc") if "desc" in bits[1:] else sql.SQL(" asc")
            parts.append(sql.Identifier(bits[0]) + direction)
        return sql.SQL(" order by ") + sql.SQL(", ").join(parts)

    def _json_columns(self, conn, table):
        rows = conn.execute("select column_name from information_schema.columns where table_schema = 'public' "
                            "and table_name = %s and data_type in ('json', 'jsonb')", (table,)).fetchall()
        return {r["column_name"] for r in rows}

    @staticmethod
    def _value_sql(column, json_columns):
        return sql.SQL("%s::jsonb") if column in json_columns else sql.Placeholder()

    @staticmethod
    def _value(column, value, json_columns):
        return json.dumps(value) if column in json_columns else value

    def _shape(self, rows, accept):
        if "vnd.pgrst.object" in (accept or ""):
            if len(rows) != 1:
                raise ApiError(406, {"code": "PGRST116", "message": "JSON object requested, multiple (or no) rows returned",
                                     "details": f"The result contains {len(rows)} rows", "hint": None})
            return rows[0]
        return rows

    def _rest(self, method, route, params, body):
        claims = self.gw.claims_from(self.headers)
        prefer = self.headers.get("Prefer", "")
        accept = self.headers.get("Accept", "")
        conn = self.gw.pool.get()
        try:
            with conn.transaction():
                self._begin_as(conn, claims)
                if route.startswith("rpc/"):
                    return self._rpc(conn, route[4:], body or {}, accept)
                table = route.strip("/")
                if not IDENT.match(table):
                    raise ApiError(404, {"code": "42P01", "message": "relation not found", "details": None, "hint": None})
                target = sql.Identifier("public", table)
                where, values = self._where(params)
                if method == "GET":
                    limit = dict(params).get("limit")
                    query = sql.SQL("select {} from {}").format(self._select_list(params), target) + where + \
                        self._order(params) + (sql.SQL(" limit {}").format(sql.Literal(int(limit))) if limit else sql.SQL(""))
                    rows = conn.execute(query, values).fetchall()
                    return 200, self._shape(rows, accept), {"Content-Range": f"0-{max(len(rows) - 1, 0)}/*"}
                returning = "return=representation" in prefer
                if method == "POST":
                    records = body if isinstance(body, list) else [body or {}]
                    columns = sorted({k for r in records for k in r})
                    if not all(IDENT.match(c) for c in columns):
                        raise ApiError(400, {"code": "PGRST204", "message": "bad column", "details": None, "hint": None})
                    json_cols = self._json_columns(conn, table)
                    rows_sql = sql.SQL(", ").join(
                        sql.SQL("(") + sql.SQL(", ").join(sql.SQL("DEFAULT") if c not in r
                                                          else self._value_sql(c, json_cols)
                                                          for c in columns) + sql.SQL(")")
                        for r in records)
                    args = [self._value(c, r[c], json_cols) for r in records for c in columns if c in r]
                    query = sql.SQL("insert into {} ({}) values ").format(
                        target, sql.SQL(", ").join(sql.Identifier(c) for c in columns)) + rows_sql
                    if returning:
                        query += sql.SQL(" returning ") + self._select_list(params)
                        rows = conn.execute(query, args).fetchall()
                        return 201, self._shape(rows, accept), {}
                    conn.execute(query, args)
                    return 201, None, {}
                if method == "PATCH":
                    if not body:
                        raise ApiError(400, {"code": "PGRST102", "message": "Empty body", "details": None, "hint": None})
                    if not all(IDENT.match(c) for c in body):
                        raise ApiError(400, {"code": "PGRST204", "message": "bad column", "details": None, "hint": None})
                    json_cols = self._json_columns(conn, table)
                    sets = sql.SQL(", ").join(sql.SQL("{} = ").format(sql.Identifier(c)) + self._value_sql(c, json_cols)
                                              for c in body)
                    query = sql.SQL("update {} set ").format(target) + sets + where
                    args = [self._value(c, v, json_cols) for c, v in body.items()] + values
                    if returning:
                        rows = conn.execute(query + sql.SQL(" returning ") + self._select_list(params), args).fetchall()
                        return 200, self._shape(rows, accept), {}
                    conn.execute(query, args)
                    return 204, None, {}
                if method == "DELETE":
                    query = sql.SQL("delete from {}").format(target) + where
                    if returning:
                        rows = conn.execute(query + sql.SQL(" returning *"), values).fetchall()
                        return 200, rows, {}
                    conn.execute(query, values)
                    return 204, None, {}
                raise ApiError(405, {"code": "PGRST117", "message": "Unsupported method", "details": None, "hint": None})
        except psycopg.Error as exc:
            raise pg_error(exc, claims["role"]) from exc
        finally:
            self.gw.pool.put(conn)

    def _rpc(self, conn, name, args, accept):
        if not IDENT.match(name) or not all(IDENT.match(k) for k in args):
            raise ApiError(404, {"code": "PGRST202", "message": "function not found", "details": None, "hint": None})
        meta = conn.execute(
            "select p.proretset, t.typtype from pg_proc p join pg_namespace n on n.oid = p.pronamespace "
            "join pg_type t on t.oid = p.prorettype where n.nspname = 'public' and p.proname = %s", (name,)
        ).fetchone()
        if not meta:
            raise ApiError(404, {"code": "PGRST202", "message": f"Could not find the function public.{name}",
                                 "details": None, "hint": None})
        call = sql.SQL("{}({})").format(
            sql.Identifier("public", name),
            sql.SQL(", ").join(sql.SQL("{} => %s").format(sql.Identifier(k)) for k in args))
        if meta["proretset"] or meta["typtype"] == "c":
            rows = conn.execute(sql.SQL("select * from ") + call, list(args.values())).fetchall()
            return 200, self._shape(rows, accept), {}
        value = conn.execute(sql.SQL("select ") + call + sql.SQL(" as value"), list(args.values())).fetchone()["value"]
        return 200, value, {}
