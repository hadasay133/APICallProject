from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class CreateCallPayload:
    external_id: Optional[str]
    customer_id: Optional[str]

    def to_dict(self) -> dict[str, object]:
        data: dict[str, object] = {}
        if self.external_id is not None:
            data["externalId"] = self.external_id
        if self.customer_id is not None:
            data["customerId"] = self.customer_id
        return data


@dataclass(frozen=True)
class CallEventPayload:
    event_id: str
    event_type: str
    duration_sec: int

    def to_dict(self) -> dict[str, object]:
        return {
            "eventId": self.event_id,
            "type": self.event_type,
            "durationSec": self.duration_sec,
        }