from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
import threading
import time
import uuid
import pytest
import requests

from api_objects.async_poller import CallStatusPoller
from api_objects.calls_api import CallsApiObject
from api_objects.models import CallEventPayload, CreateCallPayload
from api_objects.mock_server import LocalMockServer
from api_objects.transport import RequestsHttpTransport


@pytest.fixture(scope="module")
def base_url():
    env_url = os.getenv("BASE_URL")
    if env_url:
        yield env_url
        return

    server = LocalMockServer()
    server.start()
    try:
        yield server.base_url
    finally:
        server.stop()


@pytest.fixture
def calls_api(base_url: str):
    transport = RequestsHttpTransport(base_url=base_url, timeout_sec=3.0)
    try:
        yield CallsApiObject(transport=transport)
    finally:
        transport.close()


@pytest.fixture
def poller() -> CallStatusPoller:
    return CallStatusPoller(timeout_sec=3.0, poll_interval_sec=0.2)


def test_e2e_create_call_complete_event_and_async_status(
    calls_api: CallsApiObject,
    poller: CallStatusPoller,
):
    create_resp = calls_api.create_call(
        CreateCallPayload(external_id=f"ext-{uuid.uuid4()}", customer_id="customer-10")
    )
    assert create_resp.status_code == 201, f"Expected 201, got {create_resp.status_code}: {create_resp.raw_text}"

    call_id = create_resp.body.get("id")
    assert isinstance(call_id, str) and call_id.strip()
    assert create_resp.body.get("status") == "CREATED"

    event_resp = calls_api.send_event(
        call_id=call_id,
        event=CallEventPayload(event_id=f"event-{uuid.uuid4()}", event_type="CALL_COMPLETED", duration_sec=65),
    )
    assert event_resp.status_code == 202, f"Expected 202, got {event_resp.status_code}: {event_resp.raw_text}"

    completed = poller.wait_until(
        fetch_fn=lambda: calls_api.get_call_by_id(call_id),
        predicate=lambda r: r.status_code == 200 and r.body.get("id") == call_id and r.body.get("status") == "COMPLETED",
        failure_context=f"Call '{call_id}' did not reach COMPLETED",
    )
    assert completed.body["status"] == "COMPLETED"


def test_duplicate_external_id_returns_409(calls_api: CallsApiObject):
    payload = CreateCallPayload(external_id=f"ext-dup-{uuid.uuid4()}", customer_id="customer-10")
    assert calls_api.create_call(payload).status_code == 201
    assert calls_api.create_call(payload).status_code == 409


def test_invalid_duration_returns_400(calls_api: CallsApiObject):
    created = calls_api.create_call(
        CreateCallPayload(external_id=f"ext-dur-{uuid.uuid4()}", customer_id="customer-10")
    )
    assert created.status_code == 201
    call_id = created.body["id"]

    for bad_duration in (0, -3):
        resp = calls_api.send_event(
            call_id=call_id,
            event=CallEventPayload(event_id=f"event-{uuid.uuid4()}", event_type="CALL_COMPLETED", duration_sec=bad_duration),
        )
        assert resp.status_code == 400


def test_non_existent_call_returns_404(calls_api: CallsApiObject):
    resp = calls_api.get_call_by_id(f"call-missing-{uuid.uuid4()}")
    assert resp.status_code == 404


def test_duplicate_event_id_idempotency_returns_200(calls_api: CallsApiObject, poller: CallStatusPoller):
    created = calls_api.create_call(
        CreateCallPayload(external_id=f"ext-idem-{uuid.uuid4()}", customer_id="customer-10")
    )
    assert created.status_code == 201
    call_id = created.body["id"]

    event = CallEventPayload(event_id=f"event-idem-{uuid.uuid4()}", event_type="CALL_COMPLETED", duration_sec=65)
    assert calls_api.send_event(call_id, event).status_code == 202

    dup_resp = calls_api.send_event(call_id, event)
    assert dup_resp.status_code == 200
    assert dup_resp.body.get("duplicate") is True

    final_resp = poller.wait_until(
        fetch_fn=lambda: calls_api.get_call_by_id(call_id),
        predicate=lambda r: r.status_code == 200 and r.body.get("status") == "COMPLETED",
        failure_context=f"Call '{call_id}' did not complete after duplicate event",
    )
    assert final_resp.body["status"] == "COMPLETED"


def test_transport_timeout_raises_timeout():
    class SlowHandler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            return

        def do_GET(self):
            time.sleep(1.2)
            self.send_response(200)
            self.end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), SlowHandler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    transport = RequestsHttpTransport(base_url=f"http://127.0.0.1:{port}", timeout_sec=0.25)
    api = CallsApiObject(transport=transport)
    try:
        with pytest.raises(requests.Timeout):
            api.get_call_by_id("call-slow")
    finally:
        transport.close()
        server.shutdown()
        server.server_close()