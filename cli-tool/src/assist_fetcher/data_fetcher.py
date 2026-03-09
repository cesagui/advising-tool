"""
Artifact Extraction Layer for the ASSIST.org API  (Prompt 3 of 5).

Verified API contracts (2026-03-07):

  Modern (JSON) key:  "{yearId}/{sendingId}/to/{receivingId}/{Category}/{UUID}"
    GET /api/articulation/Agreements?Key={key}
    → {"result": {name, type, publishDate, receivingInstitution, sendingInstitution,
                  academicYear, templateAssets, articulations}}

  Legacy (PDF) key:   bare integer  e.g. "24971025"
    GET /api/articulation/report/{key}
    → raw PDF bytes
    NOTE: this endpoint may return 401 for some report IDs; callers should
          handle requests.HTTPError and consider Gemini Flash as a fallback.

Detection rule:  key.strip().isdigit()  →  PDF path;  otherwise  →  JSON path.

URL construction note: the Key query parameter contains literal "/" characters
that must NOT be percent-encoded.  For this reason _fetch_json builds the URL
manually rather than passing params= to requests (which would encode the slashes
as %2F and cause the API to return 400).
"""

from __future__ import annotations

import io
from dataclasses import dataclass
from enum import Enum
from typing import Optional

import requests

BASE_URL = "https://assist.org"


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------


class ArtifactType(str, Enum):
    JSON = "json"
    PDF = "pdf"


@dataclass
class FetchedArtifact:
    """
    Unified container for both artifact types.

    JSON artifacts (modern agreements):
        ``result``      — the ``result`` object from the API response.

    PDF artifacts (legacy agreements):
        ``pdf_url``     — the URL the PDF was fetched from.
        ``raw_bytes``   — the raw response body.
        ``pdf_text``    — pdfplumber-extracted text, or ``None`` if pdfplumber
                          is not installed (use ``raw_bytes`` with an
                          alternative extractor such as Gemini Flash).
    """

    artifact_type: ArtifactType
    key: str
    result: Optional[dict] = None       # JSON artifact
    pdf_url: Optional[str] = None       # PDF artifact
    pdf_text: Optional[str] = None      # PDF artifact — None if pdfplumber absent
    raw_bytes: Optional[bytes] = None   # PDF artifact


class PdfExtractionError(RuntimeError):
    """Raised when the PDF endpoint returns an empty body."""


# ---------------------------------------------------------------------------
# Fetcher
# ---------------------------------------------------------------------------


class DataFetcher:
    """
    Fetch the raw articulation artifact for a given agreement key.

    Routes automatically between the structured-JSON path (modern agreements,
    keys containing ``/``) and the legacy-PDF path (integer keys) based solely
    on key format — no additional API call is needed to determine the type.
    """

    def __init__(
        self,
        base_url: str = BASE_URL,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._session = session or requests.Session()

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def fetch(self, key: str) -> FetchedArtifact:
        """
        Fetch the articulation artifact identified by *key*.

        Args:
            key: Agreement key from :class:`~assist_agreement.AgreementRecord`.
                 Modern form: ``"{yearId}/{sendingId}/to/{receivingId}/{Cat}/{UUID}"``.
                 Legacy form: bare integer string, e.g. ``"24971025"``.

        Returns:
            :class:`FetchedArtifact` with ``artifact_type`` set to either
            :attr:`ArtifactType.JSON` or :attr:`ArtifactType.PDF`.

        Raises:
            PdfExtractionError: PDF endpoint returned an empty body.
            requests.HTTPError: API returned a non-2xx status (including 401
                                for legacy reports that require authentication).
        """
        if self._is_legacy_key(key):
            return self._fetch_pdf(key)
        return self._fetch_json(key)

    # ------------------------------------------------------------------
    # Detection
    # ------------------------------------------------------------------

    @staticmethod
    def _is_legacy_key(key: str) -> bool:
        """
        Return ``True`` for integer keys (legacy PDF reports).

        Modern path keys always contain ``/`` (e.g. ``"76/113/to/89/…"``).
        Legacy keys are plain non-negative integers (e.g. ``"24971025"``).

        >>> DataFetcher._is_legacy_key("24971025")
        True
        >>> DataFetcher._is_legacy_key("76/113/to/89/Major/37adebfb-…")
        False
        """
        return key.strip().lstrip("-").isdigit()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _fetch_json(self, key: str) -> FetchedArtifact:
        # Build the URL manually — do NOT pass key via params= because
        # requests would percent-encode the "/" characters, breaking the API.
        url = f"{self.base_url}/api/articulation/Agreements?Key={key}"
        response = self._session.get(url, timeout=30)
        response.raise_for_status()
        data = response.json()
        return FetchedArtifact(
            artifact_type=ArtifactType.JSON,
            key=key,
            result=self._parse_result_fields(data["result"]),
        )

    # Fields the API double-encodes as JSON strings inside the JSON response.
    # Verified live: articulations, templateAssets, receivingInstitution,
    # sendingInstitution, and academicYear all arrive as str, not dict/list.
    _NESTED_JSON_FIELDS = frozenset({
        "receivingInstitution",
        "sendingInstitution",
        "academicYear",
        "templateAssets",
        "articulations",
    })

    @classmethod
    def _parse_result_fields(cls, result: dict) -> dict:
        """
        Deserialize the known double-encoded JSON-string fields in *result*.

        Several ``result`` fields are returned by the API as JSON-encoded
        strings (e.g. ``articulations`` arrives as the string
        ``'[{"templateCellId": …}]'``).  This method converts them to Python
        objects so that downstream consumers (Prompt 4's RequirementParser)
        receive a consistent, usable structure.

        Fields that are already parsed objects (e.g. in unit-test mocks) are
        left unchanged — the ``isinstance(value, str)`` guard is a no-op for
        them.
        """
        import json as _json

        for field in cls._NESTED_JSON_FIELDS:
            value = result.get(field)
            if isinstance(value, str):
                result[field] = _json.loads(value)
        return result

    def _fetch_pdf(self, key: str) -> FetchedArtifact:
        """
        Placeholder: fetch a legacy PDF report and extract its text.

        The ``/api/articulation/report/{key}`` endpoint may return 401 for
        some report IDs.  When that happens ``requests.HTTPError`` propagates
        to the caller, which should either surface the error or fall back to
        a Gemini Flash extraction call using the constructed ``pdf_url``.
        """
        pdf_url = f"{self.base_url}/api/articulation/report/{key.strip()}"
        response = self._session.get(pdf_url, timeout=30)
        response.raise_for_status()

        raw_bytes = response.content
        if not raw_bytes:
            raise PdfExtractionError(
                f"PDF endpoint returned an empty body for key {key!r}. "
                "The report may require authentication or may not exist."
            )

        return FetchedArtifact(
            artifact_type=ArtifactType.PDF,
            key=key,
            pdf_url=pdf_url,
            pdf_text=self._extract_pdf_text(raw_bytes),
            raw_bytes=raw_bytes,
        )

    @staticmethod
    def _extract_pdf_text(pdf_bytes: bytes) -> Optional[str]:
        """
        Extract all text from *pdf_bytes* using pdfplumber (soft dependency).

        Returns ``None`` if pdfplumber is not installed so callers can
        substitute an alternative extractor (e.g. a Gemini Flash API call
        on the ``raw_bytes``).  Pages are joined with double newlines.
        An all-whitespace result is normalised to ``None``.
        """
        try:
            import pdfplumber  # soft dependency — not in requirements.txt
        except ImportError:
            return None

        with pdfplumber.open(io.BytesIO(pdf_bytes)) as pdf:
            pages = [page.extract_text() or "" for page in pdf.pages]

        return "\n\n".join(pages).strip() or None
