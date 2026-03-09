"""
Agreement Discovery Layer for the ASSIST.org API  (Prompt 2 of 5).

Verified API contracts (2026-03-07):

  GET /api/agreements/categories
      ?receivingInstitutionId=X&sendingInstitutionId=Y&academicYearId=Z
      → list of {label, code, reportType, reportCategoryType,
                 courseTransferItemType, hasReports}

  GET /api/agreements
      ?receivingInstitutionId=X&sendingInstitutionId=Y&academicYearId=Z&categoryCode=major
      → {
          reports:    [{label, key, ownerInstitutionId}, ...],
          allReports: [{label, key, ownerInstitutionId}]   ← single "All Majors" catchall
        }

  Key format: "{academicYearId}/{sendingId}/to/{receivingId}/Major/{UUID}"
  artifactId  = UUID (last path segment of key)
"""

from __future__ import annotations

from dataclasses import dataclass
from difflib import get_close_matches
from typing import Optional

import requests


BASE_URL = "https://assist.org"


# ---------------------------------------------------------------------------
# Data class
# ---------------------------------------------------------------------------


@dataclass
class AgreementRecord:
    """One row from the reports list."""

    label: str               # "Computer Science B.S."
    key: str                 # "76/113/to/89/Major/37adebfb-…"
    artifact_id: str         # UUID — last segment of key
    owner_institution_id: int


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------


class CategoryNotFoundError(LookupError):
    """Raised when the requested category (e.g. 'Major') is absent."""


class AgreementNotFoundError(LookupError):
    """Raised when no agreement matches the given major name."""


class AmbiguousAgreementError(LookupError):
    """Raised when multiple agreements match the given major name."""


# ---------------------------------------------------------------------------
# Finder
# ---------------------------------------------------------------------------


class AssistAgreementFinder:
    """Navigate the ASSIST breadcrumb path to a specific major's agreement key."""

    def __init__(
        self,
        base_url: str = BASE_URL,
        session: Optional[requests.Session] = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self._session = session or requests.Session()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _get(self, path: str, params: dict | None = None):
        url = f"{self.base_url}{path}"
        response = self._session.get(url, params=params, timeout=10)
        response.raise_for_status()
        return response.json()

    # ------------------------------------------------------------------
    # Step 1 — confirm category exists
    # ------------------------------------------------------------------

    def get_category_code(
        self,
        receiving_id: int,
        sending_id: int,
        academic_year_id: int,
        label: str = "Major",
    ) -> str:
        """
        Fetch ``/api/agreements/categories`` and return the ``code`` for the
        category whose ``label`` matches *label* (case-insensitive).

        This step both *confirms* the requested category exists and returns
        the ``categoryCode`` query parameter needed by ``/api/agreements``.

        Args:
            receiving_id:      Receiving institution ID (university).
            sending_id:        Sending institution ID (community college).
            academic_year_id:  Academic year ID.
            label:             Human-readable category name (default ``"Major"``).

        Returns:
            The lowercase ``code`` string (e.g. ``"major"``).

        Raises:
            CategoryNotFoundError: *label* not present in the API response.
            requests.HTTPError:    API returned a non-2xx status.
        """
        categories = self._get(
            "/api/agreements/categories",
            params={
                "receivingInstitutionId": receiving_id,
                "sendingInstitutionId": sending_id,
                "academicYearId": academic_year_id,
            },
        )

        target = label.strip().lower()
        for cat in categories:
            if cat.get("label", "").lower() == target:
                return cat["code"]

        available = [c.get("label") for c in categories]
        raise CategoryNotFoundError(
            f"Category {label!r} not found for this institution pair. "
            f"Available categories: {available}"
        )

    # ------------------------------------------------------------------
    # Step 2 — list all agreements
    # ------------------------------------------------------------------

    def list_agreements(
        self,
        receiving_id: int,
        sending_id: int,
        academic_year_id: int,
        category_code: str = "major",
    ) -> list[AgreementRecord]:
        """
        Return every individual agreement for the given institution pair and
        category.  The ``allReports`` catchall entry ("All Majors") is excluded
        so callers always get a clean per-major list.

        Args:
            receiving_id:      Receiving institution ID (university).
            sending_id:        Sending institution ID (community college).
            academic_year_id:  Academic year ID.
            category_code:     Value from ``get_category_code`` (default ``"major"``).

        Returns:
            List of :class:`AgreementRecord`, one per available major.
        """
        data = self._get(
            "/api/agreements",
            params={
                "receivingInstitutionId": receiving_id,
                "sendingInstitutionId": sending_id,
                "academicYearId": academic_year_id,
                "categoryCode": category_code,
            },
        )

        records: list[AgreementRecord] = []
        for item in data.get("reports", []):
            key: str = item["key"]
            records.append(
                AgreementRecord(
                    label=item["label"],
                    key=key,
                    artifact_id=key.rsplit("/", 1)[-1],
                    owner_institution_id=item["ownerInstitutionId"],
                )
            )
        return records

    # ------------------------------------------------------------------
    # Step 3 — find a specific major
    # ------------------------------------------------------------------

    def find_agreement(
        self,
        receiving_id: int,
        sending_id: int,
        academic_year_id: int,
        major_name: str,
    ) -> AgreementRecord:
        """
        Return the :class:`AgreementRecord` for *major_name*.

        Internally calls :meth:`get_category_code` (confirming "Major" exists)
        then :meth:`list_agreements`, then applies three-stage name matching:

        1. **Exact** — case-insensitive equality.
        2. **Substring** — query appears inside a label.
           * Exactly one match → return it.
           * Multiple matches → raise :exc:`AmbiguousAgreementError` with the
             full list, prompting the caller to be more specific.
        3. **Fuzzy** — :func:`difflib.get_close_matches` (cutoff 0.6).
           Raises :exc:`AgreementNotFoundError` with suggestions.

        Args:
            receiving_id:      Receiving institution ID (university).
            sending_id:        Sending institution ID (community college).
            academic_year_id:  Academic year ID.
            major_name:        Major label, e.g. ``"Computer Science B.S."``

        Returns:
            :class:`AgreementRecord` with ``.label``, ``.key``,
            ``.artifact_id``, ``.owner_institution_id``.

        Raises:
            CategoryNotFoundError:   "Major" category absent for this pair.
            AgreementNotFoundError:  No agreement matched *major_name*.
            AmbiguousAgreementError: Multiple agreements matched *major_name*.
            requests.HTTPError:      API returned a non-2xx status.
        """
        # Step 1 — confirm Major category and get its code
        category_code = self.get_category_code(receiving_id, sending_id, academic_year_id)

        # Step 2 — fetch all agreements
        records = self.list_agreements(receiving_id, sending_id, academic_year_id, category_code)

        # Step 3 — match major name
        query = major_name.strip().lower()
        label_map: dict[str, AgreementRecord] = {r.label.lower(): r for r in records}

        # Stage 1: exact (case-insensitive)
        if query in label_map:
            return label_map[query]

        # Stage 2: substring — collect ALL matches
        substring_hits = [r for r in records if query in r.label.lower()]
        if len(substring_hits) == 1:
            return substring_hits[0]
        if len(substring_hits) > 1:
            raise AmbiguousAgreementError(
                f"{major_name!r} matched {len(substring_hits)} agreements: "
                f"{[r.label for r in substring_hits]}. "
                "Provide the full degree label (e.g. 'Computer Science B.S.')."
            )

        # Stage 3: fuzzy — raise with suggestions
        close = get_close_matches(query, list(label_map), n=5, cutoff=0.6)
        if close:
            suggestions = [label_map[c].label for c in close]
            raise AgreementNotFoundError(
                f"No agreement found for {major_name!r}. Did you mean: {suggestions}?"
            )

        raise AgreementNotFoundError(
            f"No agreement found matching {major_name!r}. "
            "Call list_agreements() to browse all available majors."
        )
