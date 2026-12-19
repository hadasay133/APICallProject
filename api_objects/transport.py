from dataclasses import dataclass
from typing import Any, Protocol
import requests


@dataclass(frozen=True)
class HttpResponse:
    status_code: int
    body: dict[str, Any]
    raw_text: str


class HttpTransport(Protocol):
    def post(self, path: str, payload: dict[str, Any]) -> HttpResponse:
        ...

    def get(self, path: str) -> HttpResponse:
        ...


class RequestsHttpTransport:

    def __init__(self, base_url: str, timeout_sec: float = 5.0) -> None:
        if not base_url.strip():
            raise ValueError("base_url must not be empty")
        self.base_url = base_url.rstrip("/")
        self.timeout_sec = timeout_sec
        self._session = requests.Session()
        self._session.headers.update({
            "Content-Type": "application/json",
            "Accept": "application/json",
        })

    def _to_http_response(self, resp: requests.Response) -> HttpResponse:
        try:
            parsed = resp.json()
            body = parsed if isinstance(parsed, dict) else {}
        except ValueError:
            body = {}
        return HttpResponse(
            status_code=resp.status_code,
            body=body,
            raw_text=resp.text,
        )

    def post(self, path: str, payload: dict[str, Any]) -> HttpResponse:
        url = f"{self.base_url}/{path.lstrip('/')}"
        resp = self._session.post(url, json=payload, timeout=self.timeout_sec)
        return self._to_http_response(resp)

    def get(self, path: str) -> HttpResponse:
        url = f"{self.base_url}/{path.lstrip('/')}"
        resp = self._session.get(url, timeout=self.timeout_sec)
        return self._to_http_response(resp)

    def close(self) -> None:
        self._session.close()