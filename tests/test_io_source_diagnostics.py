"""Synthetic regressions for machine output and truthful acquisition status.

The sources and responses below are test fixtures, not captured public pages.
Subprocess tests inspect raw stdout bytes; they do not assume a UTF-8 parent.
"""

import io
import json
import os
import subprocess
import sys

import pytest

from technical_review.application.service import ReviewEngine
from technical_review.interfaces import cli
from technical_review.research import HTTPResult, ResearchError, SourceService
from technical_review.research.errors import source_diagnostics


class SyntheticTransport:
    def __init__(self, body, *, status=200):
        self.body = body.encode("utf-8")
        self.status = status
        self.urls = []

    def get(self, url, **kwargs):
        self.urls.append(url)
        return HTTPResult(url, url, self.status, {"content-type": "text/html; charset=utf-8"}, self.body)


def test_cli_raw_utf8_roundtrip_under_legacy_stream_encoding(tmp_path):
    text = "합계와 원본 행 — 한글 🔎 𐐷"
    environment = {**os.environ, "PYTHONUTF8": "0", "PYTHONIOENCODING": "cp949:strict"}
    encoding = subprocess.run([sys.executable, "-c", "import sys; sys.stdout.buffer.write(sys.stdout.encoding.encode('ascii'))"],
                              env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True)
    assert encoding.stdout.lower() == b"cp949"

    def call(name, arguments):
        request = tmp_path / "request.json"
        request.write_text(json.dumps(arguments, ensure_ascii=False), encoding="utf-8")
        process = subprocess.run([sys.executable, "-m", "technical_review.interfaces.cli", "call", name,
                                  "--input", str(request), "--workspace", str(tmp_path / "workspace")],
                                 env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=False)
        assert process.returncode == 0, process.stderr.decode("utf-8", errors="replace")
        assert not process.stdout.startswith(b"\xef\xbb\xbf")
        decoded = process.stdout.decode("utf-8", errors="strict")
        assert "\ufffd" not in decoded
        return json.loads(decoded)

    created = call("tr_case_create", {"idea": text, "research_mode": "supplied_sources", "idempotency_key": "synthetic-utf8"})
    assert created["data"]["case"]["idea"] == text
    readback = call("tr_case_get", {"case_id": created["data"]["case"]["case_id"]})
    assert readback["data"]["case"]["idea"] == text


def test_cli_embedded_text_stream_preserves_unicode(monkeypatch):
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    cli._json({"synthetic": "한글 🔎"})
    assert json.loads(stream.getvalue()) == {"synthetic": "한글 🔎"}


@pytest.mark.parametrize(("body", "expected_state", "expected_status", "expected_text"), [
    ("<html><body><p>OK</p></body></html>", "text_extracted", "acquired", "OK"),
    ("<html><head><meta http-equiv='refresh' content='0; URL=https://example.com/raw'></head><body>Redirecting</body></html>",
     "html_redirect", "partial", "Redirecting"),
    ("<html><head><meta http-equiv='refresh' content='0; URL=http://127.0.0.1/private'></head></html>",
     "html_redirect", "partial", ""),
    ("<html><div id='root'></div><script src='/app.js'></script><noscript>Enable JavaScript</noscript></html>",
     "client_rendered_shell", "partial", ""),
    ("<html><form id='challenge-form'>Verify access</form><script src='/cdn-cgi/challenge-platform/test.js'></script></html>",
     "html_interstitial", "partial", "Verify access"),
    ("<html><title>Just a moment</title><p>A short document about JavaScript.</p><script src='/analytics.js'></script></html>",
     "text_extracted", "acquired", "A short document about JavaScript."),
])
def test_html_content_state_is_observed_without_following_page_instructions(body, expected_state, expected_status, expected_text):
    transport = SyntheticTransport(body)
    source = SourceService(transport=transport).acquire("https://example.com/synthetic")
    assert source.status == expected_status
    assert source.normalized_text == expected_text
    assert source.raw_bytes == body.encode("utf-8")
    assert transport.urls == ["https://example.com/synthetic"]
    receipt = source.to_receipt(case_id="unused", id="unused", origin_input_revision=1, content_artifact_id="unused")
    assert receipt["diagnostics"] == {"http_status": 200, "redirect_count": 0,
                                       "acquisition_stage": "extraction", "content_status": expected_state}
    assert "127.0.0.1" not in json.dumps(receipt["diagnostics"])
    if expected_status == "partial":
        assert any("detected" in limitation for limitation in source.limitations)


def test_empty_unmarked_html_is_an_explicit_extraction_failure():
    with pytest.raises(ResearchError) as caught:
        SourceService(transport=SyntheticTransport("<html><title>Synthetic title</title></html>")).acquire("https://example.com/synthetic")
    assert caught.value.code == "parse_failed"
    assert caught.value.details == {"http_status": 200, "redirect_count": 0,
                                    "acquisition_stage": "extraction", "content_status": "no_extractable_text"}


def test_diagnostic_allowlist_rejects_headers_urls_and_wrong_types():
    values = {"http_status": 429, "redirect_count": 2, "acquisition_stage": "http_response",
              "headers": {"authorization": "synthetic-secret"}, "url": "https://example.com/?token=synthetic-secret",
              "readiness": {"ready": True}, "content_status": ["invalid"], "retry_after_ms": True}
    assert source_diagnostics(values) == {"http_status": 429, "redirect_count": 2, "acquisition_stage": "http_response"}
    assert source_diagnostics({"http_status": True, "acquisition_stage": {}, "content_status": []}) == {}


def test_failure_diagnostics_survive_error_receipt_and_idempotent_retry(tmp_path):
    class FailureTransport:
        calls = 0

        def get(self, url, **kwargs):
            self.calls += 1
            raise ResearchError("rate_limited", "Synthetic source rate limit.", retryable=True, retry_after_seconds=1.5,
                                details={"http_status": 429, "headers": {"authorization": "synthetic-secret"},
                                         "url": "https://example.com/?token=synthetic-secret"})

    transport = FailureTransport()
    with ReviewEngine(tmp_path / "state") as engine:
        engine.source_service = SourceService(transport=transport)
        created = engine.call("tr_case_create", {"idea": "Synthetic diagnostics fixture", "idempotency_key": "synthetic-diagnostics"})
        case_id = created["data"]["case"]["case_id"]
        args = {"case_id": case_id, "mode": "url", "url": "https://example.com/synthetic", "idempotency_key": "failed-source"}
        first = engine.call("tr_source_acquire", args)
        second = engine.call("tr_source_acquire", args)
        assert first["status"] == second["status"] == "error"
        expected = {"http_status": 429, "acquisition_stage": "http_response", "retry_after_ms": 1500}
        assert first["error"]["details"]["diagnostics"] == expected
        assert second["error"] == first["error"]
        assert first["error"]["retry_after_ms"] == 1500
        assert transport.calls == 1
        saved = engine.call("tr_case_get", {"case_id": case_id, "sections": ["SourceReceipt"]})
        receipts = saved["data"]["entities"]
        assert len(receipts) == 1
        assert receipts[0]["payload"]["diagnostics"] == expected
        assert receipts[0]["payload"]["acquisition_status"] == "unavailable"
        assert "synthetic-secret" not in json.dumps([first, second, saved])


def test_empty_html_shell_is_saved_as_partial_without_fabricated_source_text(tmp_path):
    with ReviewEngine(tmp_path / "state") as engine:
        engine.source_service = SourceService(transport=SyntheticTransport("<html><div id='app'></div><script src='/app.js'></script></html>"))
        created = engine.call("tr_case_create", {"idea": "Synthetic shell fixture", "idempotency_key": "synthetic-shell"})
        case_id = created["data"]["case"]["case_id"]
        acquired = engine.call("tr_source_acquire", {"case_id": case_id, "mode": "url", "url": "https://example.com/synthetic", "idempotency_key": "shell"})
        assert acquired["status"] == "partial", acquired
        assert acquired["data"]["characters"] == 0
        receipt = acquired["data"]["receipt"]
        assert receipt["diagnostics"]["content_status"] == "client_rendered_shell"
        read = engine.call("tr_source_read", {"case_id": case_id, "receipt_id": receipt["id"]})
        assert read["error"]["code"] == "source_content_limited"
        assert read["error"]["details"]["diagnostics"] == receipt["diagnostics"]
        assert "anchor" not in read["data"]


def test_http_redirect_transport_remains_distinct_from_html_refresh():
    from test_research_transport import Response, transport

    client, connections, destinations = transport([
        Response(302, headers={"location": "https://other.example/raw"}),
        Response(200, body=b"Synthetic source body", headers={"content-type": "text/plain"}),
    ])
    source = SourceService(transport=client).acquire("https://example.com/start")
    assert len(destinations) == 2
    assert all(connection.closed for connection in connections)
    assert source.status == "acquired"
    assert source.metadata["redirect_count"] == 1
    assert source.metadata["http_status"] == 200
    assert source.normalized_text == "Synthetic source body"


def test_http_failure_preserves_status_and_redirect_count():
    from test_research_transport import Response, transport

    client, _, _ = transport([Response(302, headers={"location": "https://other.example/raw"}), Response(404)])
    with pytest.raises(ResearchError) as caught:
        client.get("https://example.com/start")
    assert caught.value.details == {"http_status": 404, "redirect_count": 1, "acquisition_stage": "http_response"}
