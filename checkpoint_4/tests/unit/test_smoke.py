from email.message import Message
from http.client import IncompleteRead, RemoteDisconnected
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import pytest

from scripts import smoke


@pytest.mark.parametrize(
    "first",
    [
        ConnectionResetError(104, "Connection reset by peer"),
        RemoteDisconnected("early disconnect"),
        TimeoutError(),
        IncompleteRead(b""),
        URLError("connection refused"),
        HTTPError("/health", 503, "Unavailable", Message(), None),
        {"status": "unhealthy"},
    ],
)
def test_wait_for_health_retries(first: Exception | dict[str, str]) -> None:
    with (
        patch.object(smoke, "call", side_effect=[first, {"status": "healthy"}]) as request,
        patch("scripts.smoke.time.sleep") as sleep,
    ):
        smoke.wait_for_health()
    assert [call.args for call in request.call_args_list] == [("/health",), ("/health",)]
    sleep.assert_called_once()


def test_wait_for_health_timeout() -> None:
    with (
        patch.object(smoke, "call", side_effect=ConnectionResetError("reset")) as request,
        patch.object(smoke, "time") as clock,
    ):
        clock.monotonic.side_effect = [0, 0, 0.9, 1]
        with pytest.raises(RuntimeError, match="reset"):
            smoke.wait_for_health(timeout=1)
    request.assert_called_once_with("/health", timeout=1)
    clock.sleep.assert_called_once_with(pytest.approx(0.1))


def test_wait_for_health_unexpected_status() -> None:
    error = HTTPError("/health", 404, "Not found", Message(), None)
    with patch.object(smoke, "call", side_effect=error) as request, pytest.raises(HTTPError):
        smoke.wait_for_health()
    request.assert_called_once()
