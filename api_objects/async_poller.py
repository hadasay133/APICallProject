import time
from typing import Callable, TypeVar
import requests

T = TypeVar("T")


class PollingTimeoutError(AssertionError):

class CallStatusPoller:

    def __init__(self, timeout_sec: float = 3.0, poll_interval_sec: float = 0.2) -> None:
        self.timeout_sec = timeout_sec
        self.poll_interval_sec = poll_interval_sec

    def wait_until(
        self,
        fetch_fn: Callable[[], T],
        predicate: Callable[[T], bool],
        failure_context: str = "Condition not met",
    ) -> T:
        deadline = time.monotonic() + self.timeout_sec
        last_observation: str = "no attempts completed"

        while time.monotonic() < deadline:
            try:
                value = fetch_fn()
                if predicate(value):
                    return value
                last_observation = f"latest value: {value}"
            except (requests.RequestException, AssertionError, ValueError) as exc:
                last_observation = f"transient error: {exc}"

            time.sleep(self.poll_interval_sec)

        raise PollingTimeoutError(
            f"{failure_context} within {self.timeout_sec}s ({last_observation})"
        )