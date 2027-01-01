import os
import sys
import tempfile
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")
_tmp = tempfile.mkdtemp(prefix="dp-test-")
os.environ.setdefault("DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ["UPLOAD_DIR"] = f"{_tmp}/uploads"
os.environ.pop("FI_API_KEY", None)
os.environ["LLM_PROVIDER"] = "none"
os.environ["DEMO_SIGN_IN"] = "true"  # the test client is not a loopback address
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "apps" / "api"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.api import app  # noqa: E402
from app.orchestrator import DocInput, run  # noqa: E402
from evidence_engine.readers import read_document  # noqa: E402


def text_doc(supplier: str, text: str, name: str | None = None, version: int = 1, doc_id: str | None = None, context=None):
    name = name or f"{supplier.replace(' ', '_')}_v{version}.txt"
    rr = read_document(name, text.encode())
    return DocInput(doc_id or f"{supplier}-{version}-{abs(hash(text)) % 10**6}", name, supplier, version, rr.spans,
                    context_categories=list(context or []))


def demo_docs():
    from app.seed import demo_set

    out = []
    for supplier, files in demo_set().items():
        for i, (name, data) in enumerate(files):
            rr = read_document(name, data)
            out.append(DocInput(f"{supplier}-{i}", name, supplier, 1, rr.spans))
    return out


SUPPLIERS = ["Supplier A", "Supplier B", "Supplier C", "Supplier D"]


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="session")
def users(client):
    return {u["name"]: u for u in client.get("/api/auth/users").json()}


def login(client, user_id):
    return {"Authorization": "Bearer " + client.post("/api/auth/login", json={"user_id": user_id}).json()["token"]}


@pytest.fixture(scope="session")
def h(client, users):
    by_role = {}
    for u in users.values():
        key = u["supplier"] or u["role"]
        by_role[key] = login(client, u["id"])
    return by_role


@pytest.fixture()
def demo_event(client, h):
    ev = client.post("/api/demo/reset", headers=h["buyer"]).json()["event_id"]
    assert client.post(f"/api/events/{ev}/criteria/approve", headers=h["buyer"]).status_code == 200
    assert client.post(f"/api/events/{ev}/rfq/approve", headers=h["buyer"], json={}).status_code == 200
    r = client.post(f"/api/demo/{ev}/load-responses", headers=h["buyer"])
    assert r.status_code == 200, r.text
    return ev
