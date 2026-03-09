"""
Unit tests for DataFetcher  (Prompt 3 of 5).

All HTTP calls and pdfplumber are replaced by MagicMock.
Run with:  pytest tests/unit/test_data_fetcher.py -v

Key design decision tested here:
  The branching is driven exclusively by key format, not by response content.
  _is_legacy_key("24971025") → PDF path
  _is_legacy_key("76/…/UUID") → JSON path
"""

import sys
from unittest.mock import MagicMock, patch

import pytest
import requests

from assist_fetcher import ArtifactType, DataFetcher, FetchedArtifact, PdfExtractionError

# ---------------------------------------------------------------------------
# Fixtures / constants
# ---------------------------------------------------------------------------

MODERN_KEY = "76/113/to/89/Major/37adebfb-6deb-4e42-34ac-08ddb349963e"
LEGACY_KEY = "24971025"

MOCK_JSON_RESPONSE = {
    "result": {
        "name": "Computer Science B.S.",
        "type": "Major",
        "publishDate": "2025-11-17T22:53:51.8296428",
        "receivingInstitution": '{"id": 89, "name": "University of California, Davis"}',
        "sendingInstitution": '{"id": 113, "name": "De Anza College"}',
        "academicYear": '{"id": 76, "name": "2025-2026"}',
        "templateAssets": [
            {"type": "RequirementTitle", "content": "MATHEMATICS", "position": 4},
        ],
        "articulations": [
            {
                "templateCellId": "3e315422-5cef-44b4-276d-08ddb3499772",
                "articulation": {
                    "type": "Course",
                    "sendingArticulation": {
                        "items": [],
                        "courseGroupConjunctions": [],
                        "type": "SendingArticulation",
                    },
                },
            }
        ],
    }
}

# Minimal valid PDF binary
MOCK_PDF_BYTES = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
    b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]>>endobj\n"
    b"trailer<</Size 4/Root 1 0 R>>\nstartxref\n0\n%%EOF"
)
MOCK_PDF_TEXT = "Introduction to Computer Science\nTransfer credit requirements"


def _make_response(payload=None, content: bytes = b""):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.content = content
    if payload is not None:
        resp.json.return_value = payload
    return resp


def _mock_session(path_map: dict) -> MagicMock:
    """Dispatch mock responses by URL substring."""
    session = MagicMock()

    def side_effect(url, **kwargs):
        for path, response in path_map.items():
            if path in url:
                return response
        raise AssertionError(f"Unexpected URL in test: {url}")

    session.get.side_effect = side_effect
    return session


@pytest.fixture
def json_fetcher():
    session = _mock_session({"Agreements": _make_response(payload=MOCK_JSON_RESPONSE)})
    return DataFetcher(session=session)


@pytest.fixture
def pdf_fetcher():
    session = _mock_session({"/articulation/report": _make_response(content=MOCK_PDF_BYTES)})
    return DataFetcher(session=session)


# ---------------------------------------------------------------------------
# Key detection  (_is_legacy_key)
# ---------------------------------------------------------------------------


class TestIsLegacyKey:
    def test_integer_key_is_legacy(self):
        assert DataFetcher._is_legacy_key("24971025") is True

    def test_integer_key_with_whitespace_is_legacy(self):
        assert DataFetcher._is_legacy_key("  24971025  ") is True

    def test_path_format_key_is_not_legacy(self):
        assert DataFetcher._is_legacy_key(MODERN_KEY) is False

    def test_uuid_alone_is_not_legacy(self):
        assert DataFetcher._is_legacy_key("37adebfb-6deb-4e42-34ac-08ddb349963e") is False

    def test_empty_string_is_not_legacy(self):
        assert DataFetcher._is_legacy_key("") is False

    def test_partial_path_is_not_legacy(self):
        assert DataFetcher._is_legacy_key("76/113") is False


# ---------------------------------------------------------------------------
# Routing — fetch() dispatches on key format
# ---------------------------------------------------------------------------


class TestFetchRouting:
    def test_modern_key_returns_json_artifact_type(self, json_fetcher):
        artifact = json_fetcher.fetch(MODERN_KEY)
        assert artifact.artifact_type == ArtifactType.JSON

    def test_legacy_key_returns_pdf_artifact_type(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            artifact = pdf_fetcher.fetch(LEGACY_KEY)
        assert artifact.artifact_type == ArtifactType.PDF

    def test_modern_key_hits_agreements_endpoint(self, json_fetcher):
        json_fetcher.fetch(MODERN_KEY)
        url_called = json_fetcher._session.get.call_args[0][0]
        assert "Agreements" in url_called

    def test_modern_key_does_not_hit_report_endpoint(self, json_fetcher):
        json_fetcher.fetch(MODERN_KEY)
        url_called = json_fetcher._session.get.call_args[0][0]
        assert "/report/" not in url_called

    def test_legacy_key_hits_report_endpoint(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            pdf_fetcher.fetch(LEGACY_KEY)
        url_called = pdf_fetcher._session.get.call_args[0][0]
        assert f"/report/{LEGACY_KEY}" in url_called

    def test_legacy_key_does_not_hit_agreements_endpoint(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            pdf_fetcher.fetch(LEGACY_KEY)
        url_called = pdf_fetcher._session.get.call_args[0][0]
        assert "Agreements" not in url_called

    def test_key_not_url_encoded_in_agreements_url(self, json_fetcher):
        """Slashes in modern keys must NOT be percent-encoded (%2F)."""
        json_fetcher.fetch(MODERN_KEY)
        url_called = json_fetcher._session.get.call_args[0][0]
        assert "%2F" not in url_called
        assert MODERN_KEY in url_called


# ---------------------------------------------------------------------------
# JSON artifact content
# ---------------------------------------------------------------------------


class TestJsonArtifact:
    def test_result_is_populated(self, json_fetcher):
        assert json_fetcher.fetch(MODERN_KEY).result is not None

    def test_result_name(self, json_fetcher):
        assert json_fetcher.fetch(MODERN_KEY).result["name"] == "Computer Science B.S."

    def test_result_contains_articulations(self, json_fetcher):
        assert "articulations" in json_fetcher.fetch(MODERN_KEY).result

    def test_result_contains_template_assets(self, json_fetcher):
        assert "templateAssets" in json_fetcher.fetch(MODERN_KEY).result

    def test_key_preserved(self, json_fetcher):
        assert json_fetcher.fetch(MODERN_KEY).key == MODERN_KEY

    def test_pdf_fields_are_none(self, json_fetcher):
        artifact = json_fetcher.fetch(MODERN_KEY)
        assert artifact.pdf_url is None
        assert artifact.pdf_text is None
        assert artifact.raw_bytes is None


# ---------------------------------------------------------------------------
# PDF artifact content
# ---------------------------------------------------------------------------


class TestPdfArtifact:
    def test_raw_bytes_populated(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            artifact = pdf_fetcher.fetch(LEGACY_KEY)
        assert artifact.raw_bytes == MOCK_PDF_BYTES

    def test_pdf_url_contains_key(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            artifact = pdf_fetcher.fetch(LEGACY_KEY)
        assert LEGACY_KEY in artifact.pdf_url

    def test_pdf_url_correct_path(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            artifact = pdf_fetcher.fetch(LEGACY_KEY)
        assert artifact.pdf_url == f"https://assist.org/api/articulation/report/{LEGACY_KEY}"

    def test_pdf_text_populated_when_extracted(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            artifact = pdf_fetcher.fetch(LEGACY_KEY)
        assert artifact.pdf_text == MOCK_PDF_TEXT

    def test_key_preserved(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            artifact = pdf_fetcher.fetch(LEGACY_KEY)
        assert artifact.key == LEGACY_KEY

    def test_json_result_is_none(self, pdf_fetcher):
        with patch.object(DataFetcher, "_extract_pdf_text", return_value=MOCK_PDF_TEXT):
            artifact = pdf_fetcher.fetch(LEGACY_KEY)
        assert artifact.result is None


# ---------------------------------------------------------------------------
# _extract_pdf_text  (pdfplumber isolation)
# ---------------------------------------------------------------------------


class TestExtractPdfText:
    def _make_pdfplumber_mock(self, pages_text: list[str]) -> MagicMock:
        """Return a mock pdfplumber module with the given per-page texts."""
        mock_plumber = MagicMock()
        mock_pdf = mock_plumber.open.return_value.__enter__.return_value
        mock_pdf.pages = [
            MagicMock(**{"extract_text.return_value": t}) for t in pages_text
        ]
        return mock_plumber

    def test_extracts_single_page(self):
        mock_plumber = self._make_pdfplumber_mock(["Transfer credit requirements"])
        with patch.dict(sys.modules, {"pdfplumber": mock_plumber}):
            text = DataFetcher._extract_pdf_text(MOCK_PDF_BYTES)
        assert text == "Transfer credit requirements"

    def test_joins_multiple_pages_with_double_newline(self):
        mock_plumber = self._make_pdfplumber_mock(["Page one", "Page two"])
        with patch.dict(sys.modules, {"pdfplumber": mock_plumber}):
            text = DataFetcher._extract_pdf_text(MOCK_PDF_BYTES)
        assert text == "Page one\n\nPage two"

    def test_returns_none_when_pdfplumber_missing(self):
        with patch.dict(sys.modules, {"pdfplumber": None}):
            text = DataFetcher._extract_pdf_text(MOCK_PDF_BYTES)
        assert text is None

    def test_returns_none_for_all_empty_pages(self):
        mock_plumber = self._make_pdfplumber_mock(["", ""])
        with patch.dict(sys.modules, {"pdfplumber": mock_plumber}):
            text = DataFetcher._extract_pdf_text(MOCK_PDF_BYTES)
        assert text is None

    def test_none_page_text_treated_as_empty_string(self):
        """extract_text() returns None for image-only pages; must not crash."""
        mock_plumber = self._make_pdfplumber_mock([None, "Real content"])
        with patch.dict(sys.modules, {"pdfplumber": mock_plumber}):
            text = DataFetcher._extract_pdf_text(MOCK_PDF_BYTES)
        assert text == "Real content"


# ---------------------------------------------------------------------------
# _parse_result_fields  (double-encoded JSON deserialization)
# ---------------------------------------------------------------------------


class TestParseResultFields:
    def test_json_string_articulations_parsed_to_list(self):
        raw = {"articulations": '[{"templateCellId": "abc", "articulation": {}}]'}
        result = DataFetcher._parse_result_fields(raw)
        assert isinstance(result["articulations"], list)
        assert result["articulations"][0]["templateCellId"] == "abc"

    def test_json_string_template_assets_parsed_to_list(self):
        raw = {"templateAssets": '[{"type": "RequirementTitle", "content": "MATH"}]'}
        result = DataFetcher._parse_result_fields(raw)
        assert isinstance(result["templateAssets"], list)
        assert result["templateAssets"][0]["type"] == "RequirementTitle"

    def test_already_parsed_list_left_unchanged(self):
        """Mock data uses pre-parsed lists; guard ensures they are not re-processed."""
        pre_parsed = [{"templateCellId": "abc"}]
        raw = {"articulations": pre_parsed}
        result = DataFetcher._parse_result_fields(raw)
        assert result["articulations"] is pre_parsed

    def test_non_nested_scalar_fields_unchanged(self):
        raw = {"name": "CS B.S.", "type": "Major"}
        result = DataFetcher._parse_result_fields(raw)
        assert result["name"] == "CS B.S."
        assert result["type"] == "Major"

    def test_json_fetch_returns_parsed_articulations(self, json_fetcher):
        """End-to-end: the mock already has parsed lists; result must still be a list."""
        artifact = json_fetcher.fetch(MODERN_KEY)
        assert isinstance(artifact.result["articulations"], list)
        assert isinstance(artifact.result["templateAssets"], list)


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------


class TestErrors:
    def test_empty_pdf_body_raises(self):
        session = _mock_session({"/articulation/report": _make_response(content=b"")})
        fetcher = DataFetcher(session=session)
        with pytest.raises(PdfExtractionError, match="empty body"):
            fetcher.fetch(LEGACY_KEY)

    def test_http_error_on_json_path_propagates(self):
        session = MagicMock()
        session.get.return_value.raise_for_status.side_effect = requests.HTTPError("404")
        with pytest.raises(requests.HTTPError):
            DataFetcher(session=session).fetch(MODERN_KEY)

    def test_http_401_on_pdf_path_propagates(self):
        """Legacy reports sometimes require authentication — 401 must not be swallowed."""
        session = MagicMock()
        session.get.return_value.raise_for_status.side_effect = requests.HTTPError("401")
        with pytest.raises(requests.HTTPError):
            DataFetcher(session=session).fetch(LEGACY_KEY)
