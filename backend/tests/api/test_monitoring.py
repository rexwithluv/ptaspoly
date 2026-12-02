"""Monitoring: request ids, JSON logs and the worker's dead man's switch."""

import json
import logging

import httpx

from ptaspoly_api import worker as worker_module
from ptaspoly_api.logs import JsonFormatter, request_id

from .conftest import API


def test_every_response_has_a_request_id(client):
    r = client.get(f"{API}/help/rules")
    assert len(r.headers["x-request-id"]) == 16
    # a valid id from the client (e.g. Traefik) is kept, a strange one is replaced
    assert client.get(f"{API}/help/rules", headers={"X-Request-ID": "abc-123-def"}).headers["x-request-id"] == "abc-123-def"
    assert client.get(f"{API}/help/rules", headers={"X-Request-ID": "<script>"}).headers["x-request-id"] != "<script>"


def test_access_log_line(client, caplog):
    with caplog.at_level(logging.INFO, logger="ptaspoly.access"):
        client.get(f"{API}/help/rules")
        client.get("/healthz")
    lines = [r for r in caplog.records if r.name == "ptaspoly.access"]
    assert len(lines) == 1  # probes are not logged
    assert lines[0].status == 200 and lines[0].path.endswith("/help/rules") and lines[0].ms >= 0


def test_json_formatter_includes_request_id_and_extras():
    token = request_id.set("req-12345678")
    try:
        record = logging.LogRecord("ptaspoly.access", logging.INFO, __file__, 1, "GET %s", ("/x",), None)
        record.request_id = request_id.get()
        record.status = 200
        data = json.loads(JsonFormatter().format(record))
    finally:
        request_id.reset(token)
    assert data["message"] == "GET /x" and data["request_id"] == "req-12345678"
    assert data["status"] == 200 and data["level"] == "info"


def test_worker_pings_and_reports_failures(monkeypatch):
    calls = []
    monkeypatch.setattr(worker_module.httpx, "get", lambda url, timeout: calls.append(url))
    # a machine that booted a minute ago: the first ping must not wait for the interval
    monkeypatch.setattr(worker_module.time, "monotonic", lambda: 60.0)
    w = worker_module.Worker()
    w.settings = w.settings.model_copy(update={"healthcheck_worker_url": "https://hc.example/abc"})
    w.ping()
    w.ping()  # not again until PING_EVERY_SECONDS
    w.ping(failed=True)  # a failure is reported at once
    w.ping()  # and so is the recovery
    assert calls == ["https://hc.example/abc", "https://hc.example/abc/fail", "https://hc.example/abc"]


def test_worker_ping_never_breaks_the_worker(monkeypatch):
    def boom(url, timeout):
        raise httpx.ConnectError("down")

    monkeypatch.setattr(worker_module.httpx, "get", boom)
    w = worker_module.Worker()
    w.settings = w.settings.model_copy(update={"healthcheck_worker_url": "https://hc.example/abc"})
    w.ping()  # logs a warning, does not raise


def test_health_reports_the_running_version(client):
    assert client.get("/healthz").json() == {"status": "ok", "version": "dev"}
    assert client.get("/readyz").json()["version"] == "dev"
