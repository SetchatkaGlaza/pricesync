import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="pricesync_test_")
os.environ.update({
    "PRICESYNC_DATA_DIR": _tmp, "SYNC_JOBS": "1", "SCHEDULER_ENABLED": "0", "SEED_HISTORY": "0", "MOCK_LATENCY_MS": "0",
    "INTERNAL_BASE_URL": "http://testserver", "ADMIN_LOGIN": "admin", "ADMIN_PASSWORD": "admin123",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.connectors import woocommerce  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app, base_url="http://testserver") as c:
        woocommerce.HTTP_CLIENT_FACTORY = lambda base: c
        yield c
        woocommerce.HTTP_CLIENT_FACTORY = None


@pytest.fixture(scope="session")
def auth(client):
    token = client.post("/api/auth/login", json={"login": "admin", "password": "admin123"}).json()["token"]
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture()
def fresh_demo(client, auth):
    client.post("/api/demo/reset", headers=auth)
    yield
