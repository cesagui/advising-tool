"""
Unit tests for AssistIdentityManager  (Prompt 1 of 5).

All HTTP calls are replaced by MagicMock so no network access is needed.
Run with:  pytest tests/unit/test_identity_manager.py -v
"""

from unittest.mock import MagicMock

import pytest
import requests

from assist_identity import (
    AcademicYearNotFoundError,
    AssistIdentityManager,
    InstitutionNotFoundError,
)

# ---------------------------------------------------------------------------
# Realistic mock payloads (mirrors the live ASSIST.org JSON schema)
# ---------------------------------------------------------------------------

MOCK_INSTITUTIONS = [
    {
        "id": 79,
        "names": [{"name": "UC Davis", "hasDepartments": False, "hideInList": False}],
        "code": "UCD     ",
        "isCommunityCollege": False,
    },
    {
        "id": 117,
        "names": [{"name": "De Anza College", "hasDepartments": False, "hideInList": False}],
        "code": "DEANZA  ",
        "isCommunityCollege": True,
    },
    {
        "id": 21,
        "names": [
            # Simulate a historical rename: old name present alongside the current one
            {"name": "UCLA", "hasDepartments": False, "hideInList": False, "fromYear": 31},
            {
                "name": "University of California, Los Angeles",
                "hasDepartments": True,
                "hideInList": False,
            },
        ],
        "code": "UCLA    ",
        "isCommunityCollege": False,
    },
    {
        "id": 8,
        "names": [{"name": "Foothill College", "hasDepartments": False, "hideInList": False}],
        "code": "FTHLL   ",
        "isCommunityCollege": True,
    },
]

MOCK_ACADEMIC_YEARS = [
    {"Id": 74, "FallYear": 2023},
    {"Id": 75, "FallYear": 2024},
    {"Id": 76, "FallYear": 2025},
    {"Id": 77, "FallYear": 2026},
]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


def _make_response(payload):
    """Return a mock requests.Response whose .json() yields *payload*."""
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = payload
    return resp


def _mock_session(path_map: dict) -> MagicMock:
    """
    Build a session mock that dispatches on URL substring.

    path_map example::

        {"/api/institutions": MOCK_INSTITUTIONS, "/api/academicYears": MOCK_ACADEMIC_YEARS}
    """
    session = MagicMock()

    def side_effect(url, **kwargs):
        for path, data in path_map.items():
            if path in url:
                return _make_response(data)
        raise AssertionError(f"Unexpected URL requested in test: {url}")

    session.get.side_effect = side_effect
    return session


@pytest.fixture
def institutions_manager():
    session = _mock_session({"/api/institutions": MOCK_INSTITUTIONS})
    return AssistIdentityManager(session=session)


@pytest.fixture
def years_manager():
    session = _mock_session({"/api/academicYears": MOCK_ACADEMIC_YEARS})
    return AssistIdentityManager(session=session)


# ---------------------------------------------------------------------------
# get_institution_id — happy paths
# ---------------------------------------------------------------------------


class TestGetInstitutionId:
    def test_uc_davis_returns_79(self, institutions_manager):
        """Core requirement: 'UC Davis' resolves to institution ID 79."""
        assert institutions_manager.get_institution_id("UC Davis") == 79

    def test_exact_match_is_case_insensitive(self, institutions_manager):
        assert institutions_manager.get_institution_id("uc davis") == 79
        assert institutions_manager.get_institution_id("UC DAVIS") == 79

    def test_community_college_exact_match(self, institutions_manager):
        assert institutions_manager.get_institution_id("De Anza College") == 117

    def test_substring_match_partial_name(self, institutions_manager):
        # "De Anza" is a substring of "De Anza College"
        assert institutions_manager.get_institution_id("De Anza") == 117

    def test_historical_name_resolves_to_same_id(self, institutions_manager):
        # "UCLA" is the legacy name entry for institution 21
        assert institutions_manager.get_institution_id("UCLA") == 21

    def test_current_full_name_resolves(self, institutions_manager):
        assert (
            institutions_manager.get_institution_id(
                "University of California, Los Angeles"
            )
            == 21
        )

    def test_leading_trailing_whitespace_stripped(self, institutions_manager):
        assert institutions_manager.get_institution_id("  UC Davis  ") == 79


# ---------------------------------------------------------------------------
# get_institution_id — error paths
# ---------------------------------------------------------------------------


class TestGetInstitutionIdErrors:
    def test_completely_unknown_name_raises(self, institutions_manager):
        with pytest.raises(InstitutionNotFoundError, match="No institution found"):
            institutions_manager.get_institution_id("XYZ Nonexistent University 99999")

    def test_close_match_raises_with_suggestions(self, institutions_manager):
        # "De Anza Collage" is a typo; difflib should surface the suggestion
        with pytest.raises(InstitutionNotFoundError, match="Did you mean"):
            institutions_manager.get_institution_id("De Anza Collage")

    def test_http_error_propagates(self):
        session = MagicMock()
        session.get.return_value.raise_for_status.side_effect = requests.HTTPError(
            "503 Service Unavailable"
        )
        mgr = AssistIdentityManager(session=session)
        with pytest.raises(requests.HTTPError):
            mgr.get_institution_id("UC Davis")


# ---------------------------------------------------------------------------
# get_academic_year_id — happy paths
# ---------------------------------------------------------------------------


class TestGetAcademicYearId:
    def test_2025_2026_returns_76(self, years_manager):
        """2025-2026 maps to FallYear=2025, Id=76 per the live API."""
        assert years_manager.get_academic_year_id("2025-2026") == 76

    def test_2024_2025_returns_75(self, years_manager):
        assert years_manager.get_academic_year_id("2024-2025") == 75

    def test_2023_2024_returns_74(self, years_manager):
        assert years_manager.get_academic_year_id("2023-2024") == 74

    def test_extra_whitespace_around_year(self, years_manager):
        assert years_manager.get_academic_year_id(" 2025-2026 ") == 76


# ---------------------------------------------------------------------------
# get_academic_year_id — error paths
# ---------------------------------------------------------------------------


class TestGetAcademicYearIdErrors:
    def test_malformed_string_raises(self, years_manager):
        with pytest.raises(AcademicYearNotFoundError, match="Cannot parse"):
            years_manager.get_academic_year_id("not-a-year")

    def test_missing_year_raises_with_available_list(self, years_manager):
        with pytest.raises(AcademicYearNotFoundError, match="No academic year found"):
            years_manager.get_academic_year_id("1800-1801")

    def test_http_error_propagates(self):
        session = MagicMock()
        session.get.return_value.raise_for_status.side_effect = requests.HTTPError(
            "500 Internal Server Error"
        )
        mgr = AssistIdentityManager(session=session)
        with pytest.raises(requests.HTTPError):
            mgr.get_academic_year_id("2025-2026")
