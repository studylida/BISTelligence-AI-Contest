"""HTTP(S) transport pinned to a verified public address, including TLS SNI.

No proxy environment, cookies, authentication, or host credential files are read.
Every redirect is validated and resolved anew. Only the selected numeric address
is used for the socket; TLS still verifies the original DNS hostname.
"""

from __future__ import annotations

import http.client
import ipaddress
import math
import queue
import socket
import ssl
import threading
import time
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable, Mapping
from urllib.parse import quote, urljoin, urlsplit, urlunsplit

from technical_review.policy.sources import SourcePolicy
from technical_review.research.errors import ResearchError, source_diagnostics


_DNS_SLOTS = threading.BoundedSemaphore(4)
_RATE_LOCK = threading.Lock()
_NEXT_REQUEST: dict[str, float] = {}
_BACKOFF_UNTIL: dict[str, float] = {}


def _respect_rate_policy(hostname: str, deadline: float) -> None:
    # arXiv's public API manual asks for three seconds between consecutive
    # requests. Server Retry-After is authoritative and is never bypassed.
    interval = 3.0 if hostname in {"export.arxiv.org", "arxiv.org"} else 0.0
    with _RATE_LOCK:
        now = time.monotonic()
        backoff = _BACKOFF_UNTIL.get(hostname, 0.0) - now
        if backoff > 0:
            raise ResearchError("rate_limited", "The public source retry interval has not elapsed.", retryable=True, retry_after_seconds=backoff)
        slot = max(now, _NEXT_REQUEST.get(hostname, 0.0))
        wait = slot - now
        if wait >= deadline - now:
            raise ResearchError("rate_limited", "Provider pacing exceeds this request's remaining time budget.", retryable=True, retry_after_seconds=wait)
        if interval:
            _NEXT_REQUEST[hostname] = slot + interval
    if wait > 0:
        time.sleep(wait)


def _remember_backoff(hostname: str, delay: float | None) -> None:
    if delay is not None and delay > 0:
        with _RATE_LOCK:
            _BACKOFF_UNTIL[hostname] = max(_BACKOFF_UNTIL.get(hostname, 0.0), time.monotonic() + delay)


@dataclass(frozen=True)
class ValidatedURL:
    url: str
    scheme: str
    hostname: str
    port: int
    target: str


@dataclass(frozen=True)
class HTTPResult:
    request_url: str
    final_url: str
    status_code: int
    headers: Mapping[str, str]
    body: bytes
    redirect_count: int = 0


def validate_url(url: str, policy: SourcePolicy) -> ValidatedURL:
    if not isinstance(url, str) or not url or len(url) > 16000 or any(ord(c) < 33 for c in url):
        raise ResearchError("invalid_input", "Provide an HTTP(S) URL without whitespace or control characters.")
    policy.query_policy.check_public_url(url)
    try:
        split = urlsplit(url)
        if split.scheme not in {"http", "https"} or not split.hostname or split.username is not None or split.password is not None:
            raise ValueError
        if "\\" in split.netloc or "%" in split.hostname:
            raise ValueError
        host = split.hostname.rstrip(".").encode("idna").decode("ascii").lower()
        if not host or len(host) > 253:
            raise ValueError
        port = split.port or (443 if split.scheme == "https" else 80)
        if port not in policy.allowed_ports:
            raise ResearchError("policy_blocked", "The public source uses a port outside the configured allowlist.")
        bracketed = f"[{host}]" if ":" in host else host
        netloc = bracketed + (f":{port}" if split.port else "")
        path = quote(split.path or "/", safe="/%:@!$&'()*+,;=-._~")
        query = quote(split.query, safe="%/:@!$&'()*+,;=?-._~")
        normalized = urlunsplit((split.scheme, netloc, path, query, ""))
        return ValidatedURL(normalized, split.scheme, host, port, path + ("?" + query if query else ""))
    except ResearchError:
        raise
    except (ValueError, UnicodeError):
        raise ResearchError("policy_blocked", "Only public HTTP(S) URLs without embedded credentials are allowed.") from None


def verify_public_address(address: str) -> str:
    try:
        parsed = ipaddress.ip_address(address)
    except ValueError:
        raise ResearchError("policy_blocked", "The source resolved to an invalid network address.") from None
    if (not parsed.is_global or parsed.is_private or parsed.is_loopback or parsed.is_link_local
            or parsed.is_multicast or parsed.is_reserved or parsed.is_unspecified
            or getattr(parsed, "ipv4_mapped", None) is not None
            or getattr(parsed, "teredo", None) is not None
            or getattr(parsed, "sixtofour", None) is not None):
        raise ResearchError("policy_blocked", "Private, local, metadata, and special-use network destinations are blocked.")
    return str(parsed)


def _remaining(deadline: float) -> float:
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise ResearchError("timeout", "Public-source acquisition exceeded its time limit.", retryable=True)
    return remaining


def _system_resolve(hostname: str, port: int, timeout: float) -> list[str]:
    deadline = time.monotonic() + timeout
    try:
        return [verify_public_address(hostname)]
    except ResearchError:
        try:
            ipaddress.ip_address(hostname)
        except ValueError:
            pass
        else:
            raise
    if not _DNS_SLOTS.acquire(timeout=timeout):
        raise ResearchError("timeout", "DNS resolution is busy; retry later.", retryable=True)
    result: queue.Queue = queue.Queue(maxsize=1)

    def resolve() -> None:
        try:
            result.put((True, socket.getaddrinfo(hostname, port, type=socket.SOCK_STREAM)))
        except BaseException as error:
            result.put((False, error))
        finally:
            _DNS_SLOTS.release()

    # Daemon threads allow a bounded request to return even if the OS resolver
    # is stuck. The semaphore caps outstanding resolver calls at four.
    threading.Thread(target=resolve, daemon=True, name="technical-review-dns").start()
    try:
        success, data = result.get(timeout=_remaining(deadline))
    except queue.Empty:
        raise ResearchError("timeout", "DNS resolution exceeded the request time limit.", retryable=True) from None
    if not success:
        raise ResearchError("source_unavailable", "The public source hostname could not be resolved.", retryable=True)
    addresses = list(dict.fromkeys(record[4][0] for record in data))
    if not addresses:
        raise ResearchError("source_unavailable", "The public source hostname returned no address.", retryable=True)
    return addresses


def _connect_address(address: str, port: int, timeout: float) -> socket.socket:
    parsed = ipaddress.ip_address(address)
    connection = socket.socket(socket.AF_INET6 if parsed.version == 6 else socket.AF_INET, socket.SOCK_STREAM)
    connection.settimeout(timeout)
    try:
        # A numeric sockaddr avoids a second DNS lookup and rebinding.
        destination = (address, port, 0, 0) if parsed.version == 6 else (address, port)
        connection.connect(destination)
        if ipaddress.ip_address(connection.getpeername()[0]) != parsed:
            raise ResearchError("policy_blocked", "The connected peer differs from the verified destination.")
        return connection
    except BaseException:
        connection.close()
        raise


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, target: ValidatedURL, address: str, timeout: float):
        super().__init__(target.hostname, target.port, timeout=timeout)
        self.address = address

    def connect(self) -> None:
        self.sock = _connect_address(self.address, self.port, self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, target: ValidatedURL, address: str, timeout: float):
        super().__init__(target.hostname, target.port, timeout=timeout, context=ssl.create_default_context())
        self.address = address

    def connect(self) -> None:
        raw = _connect_address(self.address, self.port, self.timeout)
        try:
            self.sock = self._context.wrap_socket(raw, server_hostname=self.host)
        except BaseException:
            raw.close()
            raise


def retry_after(headers: Mapping[str, str], now: datetime | None = None) -> float | None:
    now = now or datetime.now(timezone.utc)
    value = headers.get("retry-after")
    if value:
        try:
            seconds = float(value)
            return max(0.0, seconds) if math.isfinite(seconds) else None
        except ValueError:
            try:
                target = parsedate_to_datetime(value)
                if target.tzinfo is None:
                    target = target.replace(tzinfo=timezone.utc)
                return max(0.0, (target - now).total_seconds())
            except (ValueError, TypeError, OverflowError):
                pass
    reset = headers.get("x-ratelimit-reset")
    if reset:
        try:
            seconds = float(reset) - now.timestamp()
            return max(0.0, seconds) if math.isfinite(seconds) else None
        except (ValueError, OverflowError):
            pass
    return None


class PublicHTTPTransport:
    def __init__(self, policy: SourcePolicy | None = None, *, resolver: Callable | None = None, connection_factory: Callable | None = None):
        self.policy = policy or SourcePolicy()
        self._resolver = resolver or _system_resolve
        self._connection_factory = connection_factory or self._connection

    @staticmethod
    def _connection(target: ValidatedURL, address: str, timeout: float):
        connection_type = _PinnedHTTPSConnection if target.scheme == "https" else _PinnedHTTPConnection
        return connection_type(target, address, timeout)

    def get(self, url: str, *, accept: str = "*/*") -> HTTPResult:
        if "\r" in accept or "\n" in accept:
            raise ResearchError("invalid_input", "Invalid Accept header.")
        deadline = time.monotonic() + self.policy.timeout_seconds
        initial = validate_url(url, self.policy).url
        current = initial
        visited: set[str] = set()
        for redirects in range(self.policy.maximum_redirects + 1):
            target = validate_url(current, self.policy)
            if target.url in visited:
                raise ResearchError("redirect_loop", "The public source redirects in a loop.")
            visited.add(target.url)
            _respect_rate_policy(target.hostname, deadline)
            addresses = self._resolver(target.hostname, target.port, _remaining(deadline))
            if not addresses:
                raise ResearchError("source_unavailable", "The public source has no address.", retryable=True)
            # Reject mixed public/private answers instead of choosing the public
            # member and hiding a destination-policy violation.
            verified = [verify_public_address(address) for address in addresses]
            connection = self._connection_factory(target, verified[0], _remaining(deadline))
            diagnostics = {"acquisition_stage": "transport", "redirect_count": redirects}
            try:
                connection.request("GET", target.target, headers={
                    "User-Agent": self.policy.user_agent,
                    "Accept": accept,
                    "Accept-Encoding": "identity",
                    "Connection": "close",
                })
                if connection.sock is not None:
                    connection.sock.settimeout(_remaining(deadline))
                response = connection.getresponse()
                diagnostics.update(http_status=response.status, acquisition_stage="http_response")
                headers = {key.lower(): value for key, value in response.getheaders()}
                if response.status in {301, 302, 303, 307, 308}:
                    if redirects >= self.policy.maximum_redirects:
                        raise ResearchError("redirect_limit", "The source exceeded the redirect limit.")
                    location = headers.get("location")
                    if not location:
                        raise ResearchError("source_unavailable", "The source returned a redirect without a location.")
                    current = validate_url(urljoin(target.url, location), self.policy).url
                    if target.scheme == "https" and urlsplit(current).scheme != "https":
                        raise ResearchError("policy_blocked", "HTTPS to HTTP source redirects are blocked.")
                    continue
                if response.status == 429 or (response.status == 403 and headers.get("x-ratelimit-remaining") == "0"):
                    delay = retry_after(headers)
                    _remember_backoff(target.hostname, delay)
                    raise ResearchError("rate_limited", "The public source rate limit was reached.", retryable=True,
                                        retry_after_seconds=delay, details={"http_status": response.status})
                if response.status in {401, 403}:
                    raise ResearchError("access_denied", "The public source requires unavailable access.", details={"http_status": response.status})
                if response.status < 200 or response.status >= 300:
                    raise ResearchError("source_unavailable", "The public source returned an unsuccessful HTTP status.",
                                        retryable=response.status >= 500, details={"http_status": response.status})
                body = self._read_body(response, connection, headers, deadline)
                if headers.get("x-ratelimit-remaining") == "0":
                    _remember_backoff(target.hostname, retry_after(headers))
                return HTTPResult(initial, target.url, response.status, headers, body, redirects)
            except ResearchError as exc:
                exc.details = {**diagnostics, **source_diagnostics(exc.details)}
                raise
            except (TimeoutError, socket.timeout):
                raise ResearchError("timeout", "The public source did not complete within the request time limit.",
                                    retryable=True, details=diagnostics) from None
            except ssl.SSLError:
                raise ResearchError("tls_failed", "The source TLS certificate or handshake could not be verified.", details=diagnostics) from None
            except (OSError, http.client.HTTPException, UnicodeError, ValueError):
                raise ResearchError("source_unavailable", "The public source connection failed.", retryable=True, details=diagnostics) from None
            finally:
                connection.close()
        raise ResearchError("redirect_limit", "The source exceeded the redirect limit.")

    def _read_body(self, response, connection, headers: Mapping[str, str], deadline: float) -> bytes:
        maximum = self.policy.maximum_bytes
        length = headers.get("content-length")
        if length:
            try:
                if int(length) > maximum:
                    raise ResearchError("source_too_large", "The source exceeds the configured transfer size limit.")
            except ValueError:
                raise ResearchError("parse_failed", "The source returned an invalid content length.") from None
        encoding = headers.get("content-encoding", "identity").lower().strip()
        if encoding not in {"identity", "", "gzip", "deflate"}:
            raise ResearchError("unsupported_format", "The source uses an unsupported content encoding.")
        decoder = zlib.decompressobj(16 + zlib.MAX_WBITS if encoding == "gzip" else zlib.MAX_WBITS) if encoding in {"gzip", "deflate"} else None
        output = bytearray()
        transferred = 0
        while True:
            if connection.sock is not None:
                connection.sock.settimeout(_remaining(deadline))
            _remaining(deadline)
            chunk = response.read(min(65536, maximum - transferred + 1))
            if not chunk:
                break
            transferred += len(chunk)
            if transferred > maximum:
                raise ResearchError("source_too_large", "The source exceeds the configured transfer size limit.")
            try:
                decoded = decoder.decompress(chunk, maximum - len(output) + 1) if decoder else chunk
            except zlib.error:
                raise ResearchError("parse_failed", "The source compression stream is invalid.") from None
            output.extend(decoded)
            if len(output) > maximum or (decoder and decoder.unconsumed_tail):
                raise ResearchError("source_too_large", "The decompressed source exceeds the configured size limit.")
            if decoder and decoder.unused_data:
                raise ResearchError("unsupported_format", "Concatenated compression streams are not supported.")
        if decoder and not decoder.eof:
            raise ResearchError("parse_failed", "The compressed source ended before completion.")
        return bytes(output)
