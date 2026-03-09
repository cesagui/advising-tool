"""
Identity & Config Layer for the ASSIST.org API  (Prompt 1 of 5).

Verified API contracts (2026-03-07):
  GET /api/institutions  → list of {id, names:[{name, hasDepartments, hideInList, ...}], code, ...}
  GET /api/academicYears → list of {Id, FallYear}   (FallYear is the fall semester calendar year)

Note: the live API field is `id`, not `institutionId`; both names refer to the same integer value.
"""

from __future__ import annotations

from difflib import get_close_matches
from typing import Optional

import requests


BASE_URL = "https://assist.org"


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------


class InstitutionNotFoundError(LookupError):
    """Raised when no institution matches the supplied name."""


class AcademicYearNotFoundError(LookupError):
    """Raised when the year string is malformed or absent from the API."""


# ---------------------------------------------------------------------------
# Manager
# ---------------------------------------------------------------------------


class AssistIdentityManager:
    """Resolve human-readable names to the integer IDs expected by ASSIST.org."""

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

    def _get(self, path: str) -> list:
        """Issue a GET request and return the decoded JSON list."""
        url = f"{self.base_url}{path}"
        response = self._session.get(url, timeout=10)
        response.raise_for_status()          # propagate 4xx / 5xx as HTTPError
        return response.json()

    @staticmethod
    def _build_name_map(institutions: list) -> dict[str, tuple[int, str]]:
        """
        Flatten the nested `names` array into a single lookup dict.

        Returns:
            { lowercased_name: (institution_id, original_display_name) }

        Institutions may carry multiple historical names; all are indexed so
        that a search against a former name still resolves to the current record.
        """
        name_map: dict[str, tuple[int, str]] = {}
        for inst in institutions:
            inst_id: int = inst["id"]
            for name_obj in inst.get("names", []):
                display: str = name_obj["name"]
                name_map[display.lower()] = (inst_id, display)
        return name_map

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get_institution_id(self, name: str) -> int:
        """
        Return the integer institution ID for *name*.

        Matching is attempted in three stages (most-to-least strict):

        1. **Exact** — case-insensitive equality against every historical name.
        2. **Substring** — the lowercased query appears inside a full name
           (e.g. ``"De Anza"`` matches ``"De Anza College"``).
        3. **Fuzzy** — :func:`difflib.get_close_matches` with cutoff 0.6.
           When a close-but-not-exact match is found the method raises
           :exc:`InstitutionNotFoundError` *with* suggestions so the caller
           can surface a helpful message to the user.

        Args:
            name: A human-readable institution name such as ``"De Anza College"``
                  or ``"UC Davis"``.

        Returns:
            The integer ``id`` returned by ``/api/institutions``.

        Raises:
            InstitutionNotFoundError: No institution matched *name*.
            requests.HTTPError: The upstream API returned a non-2xx status.
        """
        institutions = self._get("/api/institutions")
        name_map = self._build_name_map(institutions)
        query = name.strip().lower()

        # Stage 1 — exact (case-insensitive)
        if query in name_map:
            return name_map[query][0]

        # Stage 2 — substring
        for key, (inst_id, _display) in name_map.items():
            if query in key:
                return inst_id

        # Stage 3 — fuzzy; raise with helpful suggestions
        close = get_close_matches(query, list(name_map), n=3, cutoff=0.6)
        if close:
            suggestions = [name_map[c][1] for c in close]
            raise InstitutionNotFoundError(
                f"No exact match for {name!r}. Did you mean one of: {suggestions}?"
            )

        raise InstitutionNotFoundError(
            f"No institution found matching {name!r}. "
            "Provide the full official name (e.g. 'University of California, Davis')."
        )

    def get_academic_year_id(self, year_string: str) -> int:
        """
        Return the integer ID for *year_string* (e.g. ``"2025-2026"``).

        The API stores academic years as ``{Id, FallYear}`` pairs where
        ``FallYear`` is the first calendar year of the term.  For
        ``"2025-2026"`` the fall year is ``2025`` and the corresponding
        ``Id`` is ``76``.

        Args:
            year_string: Academic year in ``"YYYY-YYYY"`` format.

        Returns:
            The integer ``Id`` returned by ``/api/academicYears``.

        Raises:
            AcademicYearNotFoundError: *year_string* is malformed or not in
                the API response.
            requests.HTTPError: The upstream API returned a non-2xx status.
        """
        try:
            fall_year = int(year_string.split("-")[0].strip())
        except (ValueError, IndexError) as exc:
            raise AcademicYearNotFoundError(
                f"Cannot parse {year_string!r}. "
                "Expected format: 'YYYY-YYYY' (e.g. '2025-2026')."
            ) from exc

        academic_years = self._get("/api/academicYears")

        for entry in academic_years:
            if entry.get("FallYear") == fall_year:
                return entry["Id"]

        available = sorted(
            f"{y['FallYear']}-{y['FallYear'] + 1}"
            for y in academic_years
            if "FallYear" in y
        )
        raise AcademicYearNotFoundError(
            f"No academic year found for {year_string!r}. "
            f"Available years include: {available[:5]} … (use the API to list all)."
        )
