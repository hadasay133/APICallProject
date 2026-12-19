from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import threading
import time
import uuid
from typing import Any
from urllib.parse import urlparse


class MockCallsStore:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.calls: dict[str, dict[str, Any]] = {}
        self.external_to_id: dict[str, str] = {}
        self.events_by_call: dict[str, dict[str, dict[str, Any]]] = {}


def make_handler(store: MockCallsStore):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _json_reply(self, code: int, payload: dict[str, Any] | None = None) -> None:
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            if payload is not None:
                self.wfile.write(json.dumps(payload).encode("utf-8"))

        def _parse_body(self) -> tuple[bool, dict[str, Any]]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                obj = json.loads(raw.decode("utf-8"))
                return isinstance(obj, dict), obj if isinstance(obj, dict) else {}
            except (UnicodeDecodeError, json.JSONDecodeError):
                return False, {}

        def do_POST(self) -> None:
            ok, data = self._parse_body()
            if not ok:
                self._json_reply(400, {"error": "Invalid JSON"})
                return

            path = urlparse(self.path).path
            if path == "/api/v1/calls":
                self._create_call(data)
                return

            parts = path.strip("/").split("/")
            if len(parts) == 5 and parts[:3] == ["api", "v1", "calls"] and parts[4] == "events":
                self._add_event(parts[3], data)
                return

            self._json_reply(404, {"error": "Not found"})

        def do_GET(self) -> None:
            path = urlparse(self.path).path
            parts = path.strip("/").split("/")
            if len(parts) == 4 and parts[:3] == ["api", "v1", "calls"]:
                self._get_call(parts[3])
                return

            self._json_reply(404, {"error": "Not found"})

        def _create_call(self, data: dict[str, Any]) -> None:
            ext_id = data.get("externalId")
            cust_id = data.get("customerId")
            if not ext_id or not cust_id:
                self._json_reply(400, {"error": "Missing required fields"})
                return

            with store.lock:
                if ext_id in store.external_to_id:
                    self._json_reply(409, {"error": "Duplicate externalId"})
                    return

                call_id = f"call-{uuid.uuid4().hex[:8]}"
                store.calls[call_id] = {
                    "id": call_id,
                    "externalId": ext_id,
                    "customerId": cust_id,
                    "status": "CREATED",
                    "complete_at": None,
                }
                store.external_to_id[ext_id] = call_id
                store.events_by_call[call_id] = {}

            self._json_reply(201, {"id": call_id, "status": "CREATED"})

        def _get_call(self, call_id: str) -> None:
            with store.lock:
                call = store.calls.get(call_id)
                if not call:
                    self._json_reply(404, {"error": "Call not found"})
                    return

                if call["complete_at"] is not None and time.monotonic() >= call["complete_at"]:
                    call["status"] = "COMPLETED"

                self._json_reply(200, {"id": call["id"], "status": call["status"]})

        def _add_event(self, call_id: str, data: dict[str, Any]) -> None:
            event_id = data.get("eventId")
            event_type = data.get("type")
            duration_sec = data.get("durationSec")

            if not event_id or not event_type:
                self._json_reply(400, {"error": "Missing event fields"})
                return

            if not isinstance(duration_sec, int) or isinstance(duration_sec, bool) or duration_sec <= 0:
                self._json_reply(400, {"error": "durationSec must be positive"})
                return

            with store.lock:
                call = store.calls.get(call_id)
                if not call:
                    self._json_reply(404, {"error": "Call not found"})
                    return

                events = store.events_by_call[call_id]
                if event_id in events:
                    self._json_reply(200, {"duplicate": True})
                    return

                events[event_id] = data
                if event_type == "CALL_COMPLETED" and call["complete_at"] is None:
                    call["complete_at"] = time.monotonic() + 0.5

            self._json_reply(202, {})

    return Handler


class LocalMockServer:
    def __init__(self) -> None:
        self.store = MockCallsStore()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.store))
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self) -> None:
        self._thread.start()

    def stop(self) -> None:
        self.server.shutdown()
        self.server.server_close()