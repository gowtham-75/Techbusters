"""HTTP API tests through FastAPI TestClient."""

from __future__ import annotations


def _thread(client, message_id="MSG001", language="en"):
    res = client.post("/api/v1/conversations", json={"message_id": message_id, "language": language})
    assert res.status_code == 201, res.text
    return res.json()["thread_id"]


def test_health_capabilities_and_request_id(client):
    res = client.get("/api/v1/health", headers={"X-Request-ID": "test-request-0001"})
    assert res.status_code == 200 and res.json()["messages_seeded"] == 5
    assert res.headers["x-request-id"] == "test-request-0001"
    caps = client.get("/api/v1/config/capabilities").json()
    assert caps["providers"]["llm"]["mock"] is True and len(caps["languages"]) == 8
    assert {t["name"] for t in caps["tools"]} >= {"simulated_send", "reminder_creation", "url_reputation"}


def test_messages_list_and_get(client):
    messages = client.get("/api/v1/messages").json()
    assert [m["id"] for m in messages] == ["MSG001", "MSG002", "MSG003", "MSG004", "MSG005"]
    assert client.get("/api/v1/messages/MSG003").json()["sender"]
    res = client.get("/api/v1/messages/NOPE")
    assert res.status_code == 404 and res.json()["error"]["code"] == "MESSAGE_NOT_FOUND" and res.json()["request_id"]


def test_analyze_creates_thread_and_events_are_retrievable(client):
    res = client.post("/api/v1/messages/MSG001/analyze", json={"language": "ta"})
    body = res.json()
    assert res.status_code == 200 and body["status"] == "COMPLETED" and body["language"] == "ta"
    assert body["analysis"]["security"]["category"] == "NO_OBVIOUS_THREAT"
    assert body["assistant"]["text"] == body["explanation"]["text"]
    assert "பாதுகாப்பு மதிப்பீடு" in body["explanation"]["text"]
    execution = client.get(f"/api/v1/executions/{body['execution_id']}").json()
    assert execution["status"] == "COMPLETED" and execution["tool_runs"]
    events = client.get(f"/api/v1/executions/{body['execution_id']}/events").json()
    assert events[0]["event_type"] == "WORKFLOW_STARTED" and events[-1]["event_type"] == "WORKFLOW_COMPLETED"
    thread_events = client.get(f"/api/v1/conversations/{body['thread_id']}/events").json()
    assert len(thread_events) == len(events)


def test_conversation_turns_and_language(client):
    thread = _thread(client)
    client.post("/api/v1/messages/MSG001/analyze", json={"thread_id": thread})
    lang = client.post(f"/api/v1/conversations/{thread}/language", json={"language": "hi"}).json()
    assert lang["language"] == "hi"
    turn = client.post(f"/api/v1/conversations/{thread}/turns", json={"text": "when is it due?", "input_channel": "voice_transcript"})
    assert turn.status_code == 200 and turn.json()["assistant"]["text"]
    conv = client.get(f"/api/v1/conversations/{thread}").json()
    assert conv["language"] == "hi" and any(t["content"] == "when is it due?" for t in conv["turns"])


def test_reply_draft_edit_and_approval(client):
    thread = _thread(client, "MSG002")
    draft = client.post(f"/api/v1/conversations/{thread}/replies/draft", json={"tone": "polite"}).json()["reply_draft"]
    edited = client.patch(f"/api/v1/conversations/{thread}/replies/{draft['id']}", json={"instruction": "make it more professional"}).json()
    assert edited["reply_draft"]["version"] == 2
    manual = client.patch(f"/api/v1/conversations/{thread}/replies/{draft['id']}", json={"text": "I will submit it by Thursday."}).json()
    assert manual["reply_draft"]["text"] == "I will submit it by Thursday."
    send = client.post(f"/api/v1/conversations/{thread}/replies/{draft['id']}/send").json()
    assert send["status"] == "AWAITING_APPROVAL"
    ap = send["approval"]
    assert client.get(f"/api/v1/approvals/{ap['id']}").json()["status"] == "PENDING"
    bad = client.post(f"/api/v1/approvals/{ap['id']}/decision", json={"decision": "approve", "thread_id": thread, "payload_hash": "0" * 64})
    assert bad.status_code == 409
    ok = client.post(f"/api/v1/approvals/{ap['id']}/decision", json={"decision": "approve", "thread_id": thread, "payload_hash": ap["payload_hash"]})
    assert ok.status_code == 200 and ok.json()["result"]["simulated"] is True
    replay = client.post(f"/api/v1/approvals/{ap['id']}/decision", json={"decision": "approve", "thread_id": thread, "payload_hash": ap["payload_hash"]})
    assert replay.status_code == 409


def test_reminder_draft_and_approval_with_user_edits(client):
    thread = _thread(client)
    draft = client.post(f"/api/v1/conversations/{thread}/reminders/draft").json()["reminder_draft"]
    assert draft["date"] == "2025-12-14"
    res = client.post(f"/api/v1/conversations/{thread}/reminders", json={"date": "2025-12-13", "time": "18:30"}).json()
    ap = res["approval"]
    assert ap["payload"]["date"] == "2025-12-13" and ap["payload"]["time"] == "18:30"
    out = client.post(f"/api/v1/approvals/{ap['id']}/decision", json={"decision": "approve", "thread_id": thread, "payload_hash": ap["payload_hash"]})
    assert out.status_code == 200
    reminders = client.get("/api/v1/reminders").json()
    assert len(reminders) == 1 and reminders[0]["time"] == "18:30"
    past = client.post(f"/api/v1/conversations/{thread}/reminders", json={"date": "2025-01-01", "time": "09:00"})
    assert past.status_code == 422


def test_forward_draft_and_approval(client):
    thread = _thread(client, "MSG005")
    draft = client.post(f"/api/v1/conversations/{thread}/forwards/draft", json={}).json()["forward_draft"]
    assert draft["available_contacts"]
    rid = draft["available_contacts"][0]["id"]
    res = client.post(f"/api/v1/conversations/{thread}/forwards", json={"recipient_id": rid}).json()
    ap = res["approval"]
    out = client.post(f"/api/v1/approvals/{ap['id']}/decision", json={"decision": "reject", "thread_id": thread, "payload_hash": ap["payload_hash"]})
    assert out.json()["status"] == "CANCELLED"
    unknown = client.post(f"/api/v1/conversations/{thread}/forwards", json={"recipient_id": "stranger"})
    assert unknown.status_code in (404, 422)


def test_url_safety_endpoints(client):
    res = client.post("/api/v1/messages/MSG003/url-safety-check", json={}).json()
    assessment = res["url_safety"][0]
    assert assessment["status"] == "UNVERIFIED"
    fetched = client.get(f"/api/v1/url-safety/{assessment['id']}").json()
    assert fetched["status"] == "UNVERIFIED" and fetched["limitations"]
    assert client.get("/api/v1/url-safety/urlcheck-missing").status_code == 404


def test_actions_endpoint(client):
    thread = _thread(client)
    res = client.post(f"/api/v1/conversations/{thread}/actions", json={"text": "3"}).json()
    assert res["next_screen"] == "reminder" and res["selected_action"] == "SET_REMINDER"
    empty = client.post(f"/api/v1/conversations/{thread}/actions", json={})
    assert empty.status_code == 422


def test_invalid_input_and_errors(client):
    assert client.post("/api/v1/conversations", json={"message_id": "MSG001", "language": "fr"}).status_code == 422
    assert client.post("/api/v1/conversations", json={"message_id": "MSG001", "admin": True}).status_code == 422
    assert client.post("/api/v1/conversations", json={"message_id": "MSG999"}).status_code == 404
    assert client.post("/api/v1/conversations/thread-missing/turns", json={"text": "hi"}).status_code == 404
    thread = _thread(client)
    assert client.post(f"/api/v1/conversations/{thread}/turns", json={"text": ""}).status_code == 422
    big = client.post(f"/api/v1/conversations/{thread}/turns", content=b'{"text":"' + b"a" * 40_000 + b'"}',
                      headers={"Content-Type": "application/json"})
    assert big.status_code == 413 and big.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"
    bad = client.post("/api/v1/approvals/approval-missing/decision",
                      json={"decision": "approve", "thread_id": thread, "payload_hash": "0" * 64})
    assert bad.status_code == 404
    assert client.get("/api/v1/executions/exec-missing").status_code == 404
    assert client.get("/api/v1/nothing-here").status_code == 404


def test_privacy_clear(client):
    thread = _thread(client)
    client.post("/api/v1/messages/MSG001/analyze", json={"thread_id": thread})
    res = client.post("/api/v1/privacy/clear").json()
    assert res["cleared"]["conversations"] >= 1
    assert client.get(f"/api/v1/conversations/{thread}").status_code == 404
    assert len(client.get("/api/v1/messages").json()) == 5
