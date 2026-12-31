"""The CDP connection against a local fake browser endpoint. No browser."""

import json
import threading
from unittest.mock import Mock

import pytest
from websockets.exceptions import InvalidStatus
from websockets.sync.server import serve

from jev_ultrafast import browser, cdp


@pytest.fixture
def endpoint(monkeypatch):
    """A browser that answers Browser.getVersion; `statuses` are its replies to /json/version."""
    monkeypatch.delenv("CDP_TOKEN", raising=False)
    seen = Mock(statuses=[404], sockets=[], token=None)

    def gate(connection, request):
        if request.path == "/json/version":
            return connection.respond(seen.statuses.pop(0), "")
        seen.sockets.append((request.path, request.headers.get("Authorization")))
        if seen.token and request.headers.get("Authorization") != f"Bearer {seen.token}":
            return connection.respond(401, "")

    def answer(ws):
        for raw in ws:
            ws.send(json.dumps({"id": json.loads(raw)["id"], "result": {"userAgent": "Fake/1"}}))

    with serve(answer, "127.0.0.1", 0, process_request=gate) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        seen.address = "127.0.0.1:%d" % server.socket.getsockname()[1]
        yield seen
        server.shutdown()


def test_a_websocket_url_is_used_as_given_with_the_token(endpoint, monkeypatch):
    monkeypatch.setenv("CDP_TOKEN", "t0ken")
    connection = cdp.Connection(f"ws://{endpoint.address}/relay?profile=work")
    connection.close()
    assert endpoint.sockets == [("/relay?profile=work", "Bearer t0ken")]
    assert connection.user_agent == "Fake/1"


def test_no_token_sends_no_authorization_header(endpoint):
    cdp.Connection(f"ws://{endpoint.address}/relay").close()
    assert endpoint.sockets == [("/relay", None)]


def test_a_404_probe_falls_back_and_other_errors_are_retried(endpoint):
    endpoint.statuses = [503, 404]
    connection = cdp.Connection(f"http://{endpoint.address}")
    connection.close()
    assert endpoint.statuses == []
    assert endpoint.sockets == [("/devtools/browser", None)]
    assert connection.user_agent == "Fake/1"


def test_a_refused_token_closes_the_ssh_tunnel(monkeypatch):
    tunnel = Mock()
    monkeypatch.setattr(cdp.subprocess, "Popen", lambda *args, **kwargs: tunnel)
    monkeypatch.setattr(cdp, "connect", Mock(side_effect=InvalidStatus(Mock(status_code=401))))
    with pytest.raises(InvalidStatus):
        cdp.Connection("ws://127.0.0.1:9222/relay", ssh="someone@host")
    tunnel.terminate.assert_called_once()


@pytest.mark.parametrize("value, enabled", [(None, True), ("1", True), ("0", False)])
def test_focus_emulation_can_be_switched_off(monkeypatch, value, enabled):
    monkeypatch.delenv("JEV_FOCUS_EMULATION", raising=False)
    if value is not None:
        monkeypatch.setenv("JEV_FOCUS_EMULATION", value)
    calls = []
    monkeypatch.setattr(browser, "cdp", lambda method, **params: {"targetId": "t", "sessionId": "s"})
    monkeypatch.setattr(browser, "connection", Mock())
    monkeypatch.setattr(browser.Browser, "call", lambda self, method, **params: calls.append(method))
    monkeypatch.setattr(browser.Browser, "goto", lambda self, *args, **kwargs: None)
    browser.Browser()
    assert ("Emulation.setFocusEmulationEnabled" in calls) is enabled
