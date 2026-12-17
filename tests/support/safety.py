"""Safeguards that keep automated tests away from the production Supabase project."""
import os
import re
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
WEB_DIR = ROOT / "web"
PRODUCTION_CONFIG = WEB_DIR / "js" / "config.js"
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


class UnsafeBackendError(RuntimeError):
    """Raised when a test configuration could reach a non-isolated backend."""


def production_project_hosts():
    """Supabase hosts referenced by the committed browser config (treated as production)."""
    if not PRODUCTION_CONFIG.exists():
        return set()
    text = PRODUCTION_CONFIG.read_text(encoding="utf-8")
    return {m.lower() for m in re.findall(r"https?://([a-z0-9-]+\.supabase\.co)", text)}


def assert_safe_backend_url(url):
    """Allow local backends, or an explicitly configured hosted *test* project that is not production."""
    host = (urlparse(url).hostname or "").lower()
    if host in LOCAL_HOSTS:
        return url
    explicit = os.environ.get("BLOODBRIDGE_TEST_SUPABASE_URL", "")
    if not explicit or (urlparse(explicit).hostname or "").lower() != host:
        raise UnsafeBackendError(
            f"Refusing non-local backend {host!r}: set BLOODBRIDGE_TEST_SUPABASE_URL to a dedicated test project."
        )
    if host in production_project_hosts():
        raise UnsafeBackendError(f"Refusing {host!r}: it is the production project referenced in web/js/config.js.")
    return url
