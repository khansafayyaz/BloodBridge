import uuid

import pytest

from tests.support.api_backend import select_backend


@pytest.fixture(scope="session")
def _api_backend(request):
    return select_backend(request)


@pytest.fixture
def api(_api_backend, request):
    """Clean backend for one API test; reports which backend kind produced the evidence."""
    _api_backend.reset()
    request.node.user_properties.append(("backend", _api_backend.kind))
    return _api_backend


@pytest.fixture
def unique_email():
    def make(prefix="user"):
        return f"{prefix}.{uuid.uuid4().hex[:8]}@example.test"
    return make
