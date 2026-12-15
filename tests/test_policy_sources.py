import pytest

from technical_review.policy import QueryPolicy, SourcePolicy, read_import_file, resolve_import_path
from technical_review.research import ResearchError
from technical_review.research.transport import validate_url, verify_public_address


@pytest.mark.parametrize("address", ["127.0.0.1", "10.0.0.1", "172.16.0.1", "192.168.1.3", "169.254.169.254", "100.64.0.1", "0.0.0.0", "224.0.0.1", "::1", "fe80::1", "fc00::1", "::ffff:8.8.8.8", "2002:0808:0808::1"])
def test_nonpublic_destinations_are_rejected(address):
    with pytest.raises(ResearchError, match="blocked"):
        verify_public_address(address)


@pytest.mark.parametrize("url", ["file:///etc/passwd", "http://user:password@example.com/", "http://example.com:22/", "http://example.com/\r\nX-Test:1", "http://127.0.0.1%2f@example.com/", "http://example.com\\@evil.invalid/"])
def test_url_policy_rejects_credential_protocol_and_header_tricks(url):
    with pytest.raises(ResearchError):
        validate_url(url, SourcePolicy())


def test_names_are_minimized_before_query_encoding():
    policy = QueryPolicy({"Customer-Z7": "industrial customer", "Project-Quartz": "document search"})
    result = policy.minimize("Customer-Z7 Project-Quartz regression")
    assert result.query == "industrial customer document search regression"
    assert result.changed
    assert "Customer-Z7" not in repr(result)
    assert "Project-Quartz" not in repr(policy)


@pytest.mark.parametrize("query, kind", [
    ("pdf parser API_KEY=private-secret-value regression", "key, token or password assignment"),
    ("pdf parser ghp_" + "a" * 24 + " regression", "GitHub token"),
    ("pdf parser AKIA" + "A" * 16, "AWS access key"),
    ("검색sk-" + "x" * 20 + "로 확인", "API secret key"),
    ("검색ghp_" + "a" * 24 + "으로", "GitHub token"),
    ("키AKIA" + "A" * 16 + "가", "AWS access key"),
])
def test_query_with_a_secret_is_blocked_not_redacted(query, kind):
    with pytest.raises(ResearchError) as failure:
        QueryPolicy().minimize(query)
    assert failure.value.code == "policy_blocked"
    assert kind in str(failure.value)
    assert "private-secret-value" not in str(failure.value) and "aaaa" not in str(failure.value)


def test_recognized_secret_only_input_is_not_sent_as_a_query():
    with pytest.raises(ResearchError) as failure:
        QueryPolicy().minimize("SYNTHETIC_SECRET_CANARY_001")
    assert failure.value.code == "policy_blocked"
    assert "CANARY_001" not in str(failure.value)


def test_synthetic_key_is_checked_before_public_replacement_and_after_url_decoding():
    marker = "sk-" + "q" * 18
    with pytest.raises(ResearchError, match="secret"):
        QueryPolicy({"q" * 18: "demo"}).minimize(f"검색{marker}로")
    with pytest.raises(ResearchError):
        QueryPolicy().check_public_url("https://example.com/?q=sk%252D" + "q" * 18 + "로")
    assert QueryPolicy().minimize("한국어 task-runner 문서").query == "한국어 task-runner 문서"


def test_unmapped_protected_term_is_blocked_without_echoing_it():
    with pytest.raises(ResearchError) as failure:
        QueryPolicy(protected_terms=("private-customer",)).minimize("private-customer system")
    assert failure.value.code == "policy_blocked"
    assert "private-customer" not in str(failure.value)


def test_secret_in_nested_encoded_url_is_blocked():
    policy = SourcePolicy(protected_terms=("customer-sensitive",))
    with pytest.raises(ResearchError):
        validate_url("https://example.com/customer%252Dsensitive", policy)


def test_local_import_requires_explicit_root_and_handles_unicode(tmp_path):
    root = tmp_path / "검토 자료"
    root.mkdir()
    file = root / "실험.csv"
    file.write_bytes(b"value\n3\n")
    with pytest.raises(ResearchError):
        read_import_file(file, [], 100)
    observed, content = read_import_file(file, [root], 100)
    assert observed == file.resolve()
    assert content == b"value\n3\n"


def test_symlink_outside_root_and_parent_traversal_are_blocked(tmp_path):
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    outside = tmp_path / "private.txt"
    outside.write_text("private source")
    link = allowed / "escape.txt"
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("This OS/account cannot create symlinks")
    for target in (link, allowed / ".." / "private.txt"):
        with pytest.raises(ResearchError) as failure:
            resolve_import_path(target, [allowed])
        assert failure.value.code == "policy_blocked"


def test_registered_exact_file_does_not_allow_sibling(tmp_path):
    accepted = tmp_path / "accepted.txt"
    accepted.write_text("ok")
    other = tmp_path / "other.txt"
    other.write_text("outside")
    assert read_import_file(accepted, [accepted], 10)[1] == b"ok"
    with pytest.raises(ResearchError):
        read_import_file(other, [accepted], 10)


def test_size_limit_applies_before_read(tmp_path):
    file = tmp_path / "large.txt"
    file.write_bytes(b"x" * 101)
    with pytest.raises(ResearchError) as failure:
        read_import_file(file, [tmp_path], 100)
    assert failure.value.code == "source_too_large"
