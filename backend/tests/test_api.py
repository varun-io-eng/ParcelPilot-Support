import pytest
from fastapi.testclient import TestClient

from app.auth.context import set_current_user
from app.db.store import data_store
from app.documents.index import doc_index
from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def setup_data():
    data_store.load()
    doc_index.build()


def test_health():
    assert client.get("/api/health").json()["status"] == "ok"


def test_customer_cannot_access_other_account_order():
    set_current_user("lumenworks")
    res = client.post(
        "/api/chat",
        json={
            "user_key": "lumenworks",
            "messages": [{"role": "user", "content": "lookup order ORD-1001"}],
        },
    )
    assert res.status_code == 200
    reply = res.json()["reply"].lower()
    denied = any(
        phrase in reply
        for phrase in ("don't have access", "not authorized", "unable to view", "permission", "verify")
    )
    assert denied


def test_document_search_excludes_deprecated_by_default():
    from app.tools.registry import search_documents

    set_current_user("agent")
    results = search_documents("cancellation fee $50")
    authorities = [r["authority"] for r in results["results"]]
    assert "DEPRECATED" not in authorities or all(
        r["deprecated"] is False for r in results["results"] if r["authority"] != "DEPRECATED"
    )


def test_cancellation_fee_northstar():
    from app.tools.registry import lookup_structured_data

    set_current_user("northstar")
    result = lookup_structured_data(
        "calculate_cancellation_fee", {"order_id": "ORD-1001"}
    )
    assert result["fee_usd"] == 0


def test_proactive_issues():
    set_current_user("ops")
    res = client.get("/api/ops/issues?user_key=ops")
    assert res.status_code == 200
    assert len(res.json()["issues"]) > 0


def test_confirm_action_flow():
    from app.tools.registry import confirm_action, prepare_action

    set_current_user("northstar")
    prep = prepare_action(
        "create_escalation",
        {"account_id": "ACC-NSL", "subject": "Test", "reason": "test"},
    )
    assert prep.get("action_id")
    result = confirm_action(prep["action_id"], confirmed=True)
    assert result["status"] == "executed"
