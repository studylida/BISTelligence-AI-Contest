import hashlib
import io
import json
import subprocess
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from technical_review.policy import SourcePolicy
from technical_review.research import HTTPResult, ResearchError, SourceService, extract_bytes, read_source, select_context, validate_anchor


class Transport:
    def __init__(self, body, content_type="application/json", *, status=200):
        self.body = body.encode("utf-8") if isinstance(body, str) else body
        self.content_type = content_type
        self.status = status
        self.urls = []

    def get(self, url, *, accept="*/*"):
        self.urls.append(url)
        return HTTPResult(url, url, self.status, {"content-type": self.content_type}, self.body)


def test_html_extracts_visible_structure_without_executing_instructions():
    raw = b"<html><head><title>Result</title><script>steal secrets</script></head><body><h2>Conditions</h2><p>Version 2 only.</p><p>Accuracy 95%.</p><div hidden>not visible</div><table><tr><th>A</th><th>B</th></tr><tr><td colspan='2'>Merged</td></tr></table></body></html>"
    result = extract_bytes(raw, content_type="text/html")
    assert "steal secrets" not in result.text
    assert "not visible" not in result.text
    assert "## Conditions" in result.text
    assert "Version 2 only." in result.text
    assert result.metadata["has_merged_cells"]
    assert any("Merged HTML" in item for item in result.limitations)


def test_code_preserves_indentation_and_normalizes_only_line_endings():
    raw = b"def f():\r\n    return 3  \r\n"
    result = extract_bytes(raw, content_type="text/plain", source_name="source.py")
    assert result.content_kind == "code"
    assert result.text == "def f():\n    return 3  \n"


def test_invalid_decoding_has_explicit_limitation_and_preserves_raw_bytes():
    source = SourceService(transport=Transport(b"value:\xff", "text/plain")).acquire("https://example.com/file")
    assert source.status == "partial"
    assert source.raw_bytes == b"value:\xff"
    assert "\ufffd" in source.normalized_text
    assert any("could not be decoded" in item for item in source.limitations)


def test_acquired_receipt_matches_frozen_contract_and_hashes_content():
    service = SourceService(transport=Transport("source\r\nbody", "text/plain"))
    source = service.acquire("https://example.com/source", version_scope="Version 1.2 documentation")
    receipt = source.to_receipt(case_id="case_00000000-0000-4000-8000-000000000001", id="source_00000000-0000-4000-8000-000000000002", origin_input_revision=1, content_artifact_id="blob_00000000-0000-4000-8000-000000000003")
    schema = json.loads((Path(__file__).parents[1] / "src/technical_review/contracts/domain-v1.schema.json").read_text())
    Draft202012Validator(schema, format_checker=FormatChecker()).validate({"contract_version": "1.0", "kind": "SourceReceipt", "payload": receipt})
    assert receipt["provenance"] == "core_observed"
    assert receipt["raw_sha256"] == hashlib.sha256(b"source\r\nbody").hexdigest()
    assert receipt["normalized_sha256"] == hashlib.sha256(b"source\nbody").hexdigest()
    assert receipt["raw_sha256"] != receipt["normalized_sha256"]


def test_imported_host_text_cannot_claim_core_acquisition():
    source = SourceService().import_text("Host supplied excerpt", "https://example.com/source")
    assert source.provenance == "imported_host_record"
    assert source.status == "imported"
    assert any("did not verify" in item for item in source.limitations)
    with pytest.raises(ResearchError):
        SourceService().import_text("supplied", provenance="core_observed")


def test_local_import_keeps_user_supplied_provenance(tmp_path):
    file = tmp_path / "근거.md"
    file.write_text("# 조건\n최신 공개 자료와 비교할 것.")
    source = SourceService().import_file(file, [tmp_path])
    assert source.provenance == "user_supplied"
    assert source.request_url is None
    assert source.metadata["filename"] == "근거.md"


def test_partial_http_response_never_claims_full_acquisition():
    source = SourceService(transport=Transport("Only a part", "text/plain", status=206)).acquire("https://example.com/source")
    assert source.status == "partial"
    assert any("partial HTTP" in item for item in source.limitations)


@pytest.mark.parametrize("provider", ["github", "crossref", "arxiv"])
def test_synthetic_secret_with_korean_suffix_never_reaches_transport(provider):
    transport = Transport("{}")
    service = SourceService(transport=transport)
    with pytest.raises(ResearchError) as blocked:
        service.search(provider, "docs sk-" + "x" * 20 + "로 검색")
    assert blocked.value.code == "policy_blocked"
    assert not transport.urls


def test_github_discovery_uses_sanitized_query_and_keeps_metadata_distinction():
    transport = Transport(json.dumps({"items": [{"full_name": "example/repo", "html_url": "https://github.com/example/repo", "description": "reference implementation", "stargazers_count": 100}], "incomplete_results": False}))
    service = SourceService(SourcePolicy(replacements={"SecretProject": "document retrieval"}), transport)
    with pytest.raises(ResearchError) as blocked:
        service.search("github", "SecretProject API_KEY=secret-value", limit=2)
    assert blocked.value.code == "policy_blocked" and not transport.urls
    result = service.search("github", "SecretProject parser", limit=2)
    assert "SecretProject" not in transport.urls[0]
    assert "document+retrieval" in transport.urls[0]
    assert result.status == "found"
    assert result.items[0].metadata["stargazers_count"] == 100
    assert result.acquisition.content_kind == "metadata"
    assert any("do not establish" in item for item in result.limitations)


def test_empty_catalog_result_is_distinct_from_network_failure():
    assert SourceService(transport=Transport('{"items": []}')).search("github", "public query").status == "no_results"

    class Failure:
        def get(self, *args, **kwargs):
            raise ResearchError("rate_limited", "rate limited", retryable=True, retry_after_seconds=30)

    with pytest.raises(ResearchError) as failure:
        SourceService(transport=Failure()).search("github", "public query")
    assert failure.value.code == "rate_limited"


@pytest.mark.parametrize("provider,response", [("github", '{"items": [null]}'), ("crossref", '{"message": {"items": [false]}}')])
def test_malformed_catalog_entry_is_not_converted_to_no_results(provider, response):
    with pytest.raises(ResearchError) as failure:
        SourceService(transport=Transport(response)).search(provider, "public query")
    assert failure.value.code == "parse_failed"


def test_unsuccessful_response_cannot_be_repackaged_as_an_acquisition():
    with pytest.raises(ResearchError) as failure:
        SourceService().from_response(HTTPResult("https://example.com/", "https://example.com/", 404, {}, b"not found"))
    assert failure.value.code == "source_unavailable"


def test_crossref_is_metadata_only_and_does_not_invent_paper_access():
    result = SourceService(transport=Transport(json.dumps({"message": {"items": [{"DOI": "10.1000/example", "title": ["An evaluation"], "is-referenced-by-count": 7}]}}))).search("crossref", "evaluation")
    assert result.items[0].url == "https://doi.org/10.1000/example"
    assert result.items[0].metadata["is-referenced-by-count"] == 7
    assert any("not full-paper" in item for item in result.limitations)


def test_arxiv_retains_abstract_and_rejects_entity_expansion():
    xml = '<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/1234.00001v1</id><title>Study</title><summary>Abstract.</summary><published>2026-01-01T00:00:00Z</published><author><name>A. Researcher</name></author></entry></feed>'
    result = SourceService(transport=Transport(xml, "application/atom+xml")).search("arxiv", "public research")
    assert result.items[0].description == "Abstract."
    assert result.items[0].metadata["authors"] == ["A. Researcher"]
    attack = '<!DOCTYPE feed [<!ENTITY x "unsafe">]><feed>&x;</feed>'
    with pytest.raises(ResearchError) as failure:
        SourceService(transport=Transport(attack, "application/atom+xml")).search("arxiv", "public research")
    assert failure.value.code == "parse_failed"


def test_fixed_github_files_require_commit_sha_and_no_path_traversal():
    service = SourceService(transport=Transport("print(1)", "text/plain"))
    with pytest.raises(ResearchError):
        service.github_file("owner/repository", "main", "a.py")
    with pytest.raises(ResearchError):
        service.github_file("owner/repository", "a" * 40, "../secret")
    source = service.github_file("owner/repository", "a" * 40, "src/a.py")
    assert source.content_kind == "code"
    assert "a" * 40 in source.version_scope


def test_global_code_search_is_not_an_implicit_authenticated_fallback():
    transport = Transport("{}")
    with pytest.raises(ResearchError) as failure:
        SourceService(transport=transport).search("github_code", "function name")
    assert failure.value.code == "capability_unavailable"
    assert not transport.urls


def test_line_reads_return_exact_character_anchors_and_continuation_cursor():
    text = "제목\n첫 번째 값\n두 번째 값\n"
    result = read_source(text, 2, 3, max_characters=5)
    assert result["excerpt"] == text[result["start"]:result["end"]]
    assert result["start_line"] == 2
    assert result["truncated"]
    resumed = read_source(text, result["next_start"], unit=result["next_unit"])
    assert result["excerpt"] + resumed["excerpt"] == text[len("제목\n"):]


def test_anchor_fabrication_and_out_of_bounds_are_rejected():
    for start, end, excerpt in [(0, 5, "other"), (-1, 3, None), (2, 10, None)]:
        with pytest.raises(ResearchError):
            validate_anchor("abcde", start, end, excerpt)


def test_context_keeps_metrics_conditions_and_heading_together():
    text = "# Benchmark\n\nAccuracy is 95 percent.\n\nConditions: synthetic English dataset, 100 records.\n\n# Other\n\nUnrelated material.\n"
    result = select_context(text, "accuracy", max_characters=3000)
    assert result["snippets"]
    excerpts = "\n".join(item["excerpt"] for item in result["snippets"])
    assert "# Benchmark" in excerpts
    assert "synthetic English dataset" in excerpts
    for item in result["snippets"]:
        assert text[item["start"]:item["end"]] == item["excerpt"]
    assert result["serialized_characters"] <= 3000


def test_required_context_missing_or_over_budget_does_not_emit_orphan_claim():
    text = "# Heading\n\nAccuracy 95 percent.\n"
    low = text.index("Accuracy")
    result = select_context(text, "accuracy", required_ranges={low: [(100, 110)]})
    assert not result["snippets"]
    assert result["omitted"][0]["reason"] == "required_context_missing"
    result = select_context(text, "accuracy", max_characters=50)
    assert not result["snippets"]
    assert result["omitted"][0]["reason"] == "context_budget"


def _pdf_with_text(pages=1):
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject
    writer = PdfWriter()
    for index in range(pages):
        page = writer.add_blank_page(width=300, height=300)
        font = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
        page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})})
        stream = DecodedStreamObject()
        stream.set_data(f"BT /F1 12 Tf 10 100 Td (Page {index + 1} sample text) Tj ET".encode())
        page[NameObject("/Contents")] = stream
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def test_pdf_extraction_records_page_ranges_and_partial_page_limit():
    result = extract_bytes(_pdf_with_text(2), content_type="application/pdf", maximum_pdf_pages=1)
    assert result.content_kind == "pdf"
    assert result.truncated
    assert result.metadata["page_count"] == 2
    assert result.metadata["page_ranges"][0]["page"] == 1
    assert "Page 1 sample text" in result.text
    assert "Page 2 sample text" not in result.text


def test_nontext_pdf_and_binary_content_do_not_claim_success():
    from pypdf import PdfWriter
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    output = io.BytesIO()
    writer.write(output)
    with pytest.raises(ResearchError):
        extract_bytes(output.getvalue(), content_type="application/pdf")
    with pytest.raises(ResearchError):
        extract_bytes(b"\x00\x01\xff", content_type="application/octet-stream")


def test_pdf_worker_timeout_does_not_leak_environment_or_claim_extraction(monkeypatch):
    monkeypatch.setenv("PROVIDER_SECRET_KEY", "synthetic-private-token")

    def timeout(command, **kwargs):
        assert "PROVIDER_SECRET_KEY" not in kwargs["env"]
        assert kwargs["timeout"] == 20
        raise subprocess.TimeoutExpired(command, 20)

    monkeypatch.setattr("technical_review.research.extraction.subprocess.run", timeout)
    with pytest.raises(ResearchError) as failure:
        extract_bytes(b"%PDF-synthetic", content_type="application/pdf")
    assert failure.value.code == "timeout"
