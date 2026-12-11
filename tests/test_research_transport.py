import gzip
import io
import socket
from datetime import datetime, timezone

import pytest

from technical_review.policy import SourcePolicy
from technical_review.research import PublicHTTPTransport, ResearchError
from technical_review.research.transport import _PinnedHTTPSConnection, _connect_address, retry_after, validate_url


@pytest.fixture(autouse=True)
def clear_process_provider_cooldowns():
    from technical_review.research.transport import _BACKOFF_UNTIL, _NEXT_REQUEST
    _BACKOFF_UNTIL.clear()
    _NEXT_REQUEST.clear()
    yield
    _BACKOFF_UNTIL.clear()
    _NEXT_REQUEST.clear()


class Response:
    def __init__(self, status=200, body=b"source body", headers=None):
        self.status = status
        self.stream = io.BytesIO(body)
        self.headers = headers or {}

    def getheaders(self):
        return list(self.headers.items())

    def read(self, count):
        return self.stream.read(count)


class Connection:
    def __init__(self, response):
        self.response = response
        self.sock = None
        self.requests = []
        self.closed = False

    def request(self, method, path, headers):
        self.requests.append((method, path, headers))

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


def transport(responses, *, policy=None, resolver=None):
    connections, destinations = [], []

    def factory(target, address, timeout):
        destinations.append((target.hostname, address, timeout))
        connection = Connection(responses[len(connections)])
        connections.append(connection)
        return connection

    instance = PublicHTTPTransport(policy, resolver=resolver or (lambda host, port, timeout: ["93.184.216.34"]), connection_factory=factory)
    return instance, connections, destinations


def test_transport_connects_to_the_exact_verified_ip_without_reresolving(monkeypatch):
    resolutions = []

    def resolver(host, port, timeout):
        resolutions.append(host)
        return ["93.184.216.34"] if len(resolutions) == 1 else ["127.0.0.1"]

    client, connections, destinations = transport([Response()], resolver=resolver)
    monkeypatch.setenv("HTTPS_PROXY", "http://127.0.0.1:8888")
    result = client.get("https://example.com/source")
    assert resolutions == ["example.com"]
    assert destinations[0][:2] == ("example.com", "93.184.216.34")
    assert result.body == b"source body"
    assert connections[0].closed
    assert "Authorization" not in connections[0].requests[0][2]


def test_each_redirect_has_a_new_public_destination_check():
    client, connections, destinations = transport(
        [Response(302, headers={"Location": "https://other.example/resource"})],
        resolver=lambda host, port, timeout: ["93.184.216.34"] if host == "example.com" else ["169.254.169.254"],
    )
    with pytest.raises(ResearchError) as failure:
        client.get("https://example.com/")
    assert failure.value.code == "policy_blocked"
    assert len(destinations) == 1
    assert connections[0].closed


def test_mixed_private_and_public_dns_answers_are_blocked():
    client, _, destinations = transport([], resolver=lambda host, port, timeout: ["93.184.216.34", "127.0.0.1"])
    with pytest.raises(ResearchError):
        client.get("https://example.com/")
    assert not destinations


def test_tls_uses_original_hostname_with_the_pinned_socket(monkeypatch):
    captured = {}

    class FakeSocket:
        def close(self):
            captured["closed"] = True

    raw = FakeSocket()

    class Context:
        verify_mode = 2
        check_hostname = True

        def wrap_socket(self, supplied, *, server_hostname):
            captured.update(socket=supplied, server_hostname=server_hostname)
            return supplied

    monkeypatch.setattr("technical_review.research.transport.ssl.create_default_context", lambda: Context())
    monkeypatch.setattr("technical_review.research.transport._connect_address", lambda address, port, timeout: raw)
    connection = _PinnedHTTPSConnection(validate_url("https://example.com/", SourcePolicy()), "93.184.216.34", 2)
    connection.connect()
    assert captured["socket"] is raw
    assert captured["server_hostname"] == "example.com"


def test_socket_peer_must_match_verified_address(monkeypatch):
    class FakeSocket:
        closed = False

        def settimeout(self, timeout):
            pass

        def connect(self, destination):
            assert destination == ("93.184.216.34", 443)

        def getpeername(self):
            return ("127.0.0.1", 443)

        def close(self):
            self.closed = True

    sock = FakeSocket()
    monkeypatch.setattr(socket, "socket", lambda *args: sock)
    with pytest.raises(ResearchError):
        _connect_address("93.184.216.34", 443, 1)
    assert sock.closed


def test_compressed_bomb_does_not_bypass_decoded_size_limit():
    body = gzip.compress(b"x" * 10000)
    client, _, _ = transport([Response(body=body, headers={"Content-Encoding": "gzip"})], policy=SourcePolicy(maximum_bytes=200))
    with pytest.raises(ResearchError) as failure:
        client.get("https://example.com/")
    assert failure.value.code == "source_too_large"


def test_incomplete_compressed_stream_is_not_reported_as_success():
    body = gzip.compress(b"source body")[:-4]
    client, _, _ = transport([Response(body=body, headers={"Content-Encoding": "gzip"})])
    with pytest.raises(ResearchError) as failure:
        client.get("https://example.com/")
    assert failure.value.code == "parse_failed"


@pytest.mark.parametrize("status,headers,code", [(403, {}, "access_denied"), (429, {"Retry-After": "12"}, "rate_limited"), (403, {"X-RateLimit-Remaining": "0", "Retry-After": "12"}, "rate_limited"), (404, {}, "source_unavailable")])
def test_access_rate_limit_and_no_source_are_distinct(status, headers, code):
    client, _, _ = transport([Response(status, body=b"secret echoed by server", headers=headers)])
    with pytest.raises(ResearchError) as failure:
        client.get("https://example.com/")
    assert failure.value.code == code
    assert "secret echoed" not in str(failure.value)
    if code == "rate_limited":
        assert failure.value.retry_after_seconds == 12


def test_redirect_credentials_and_https_downgrade_are_blocked():
    for location in ["https://user:password@example.com/", "http://example.com/plain"]:
        client, _, _ = transport([Response(302, headers={"Location": location})])
        with pytest.raises(ResearchError) as failure:
            client.get("https://example.com/")
        assert failure.value.code == "policy_blocked"


def test_redirect_limit_and_loop_are_bounded():
    client, _, _ = transport([Response(302, headers={"Location": "/again"}), Response(302, headers={"Location": "/third"})], policy=SourcePolicy(maximum_redirects=1))
    with pytest.raises(ResearchError) as failure:
        client.get("https://example.com/")
    assert failure.value.code == "redirect_limit"
    client, _, _ = transport([Response(302, headers={"Location": "/"})])
    with pytest.raises(ResearchError) as failure:
        client.get("https://example.com/")
    assert failure.value.code == "redirect_loop"


def test_retry_after_http_date_is_interpreted_in_utc():
    assert retry_after({"retry-after": "Fri, 11 Dec 2026 02:00:10 GMT"}, datetime(2026, 12, 11, 2, 0, tzinfo=timezone.utc)) == 10


def test_retry_after_prevents_an_immediate_second_request():
    client, connections, _ = transport([Response(429, headers={"Retry-After": "10"})])
    for _ in range(2):
        with pytest.raises(ResearchError) as failure:
            client.get("https://example.com/")
        assert failure.value.code == "rate_limited"
    assert len(connections) == 1


def test_arxiv_requests_are_spaced_without_parallel_bursts(monkeypatch):
    current = [100.0]
    sleeps = []
    monkeypatch.setattr("technical_review.research.transport.time.monotonic", lambda: current[0])

    def advance(seconds):
        sleeps.append(seconds)
        current[0] += seconds

    monkeypatch.setattr("technical_review.research.transport.time.sleep", advance)
    client, connections, _ = transport([Response(), Response()])
    client.get("https://export.arxiv.org/api/query?search_query=all:public")
    client.get("https://export.arxiv.org/api/query?search_query=all:second")
    assert sleeps == [3.0]
    assert len(connections) == 2
