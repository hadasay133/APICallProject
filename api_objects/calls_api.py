# api_objects/calls_api.py
from api_objects.models import CallEventPayload, CreateCallPayload
from api_objects.transport import HttpResponse, HttpTransport


class CallsApiObject:

    BASE_PATH = "/api/v1/calls"

    def __init__(self, transport: HttpTransport) -> None:
        self._transport = transport

    def create_call(self, payload: CreateCallPayload) -> HttpResponse:
        return self._transport.post(self.BASE_PATH, payload.to_dict())

    def get_call_by_id(self, call_id: str) -> HttpResponse:
        return self._transport.get(f"{self.BASE_PATH}/{call_id}")

    def send_event(self, call_id: str, event: CallEventPayload) -> HttpResponse:
        return self._transport.post(f"{self.BASE_PATH}/{call_id}/events", event.to_dict())