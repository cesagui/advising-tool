"""
Unit tests for AssistAgreementFinder  (Prompt 2 of 5).

All HTTP traffic is replaced by MagicMock; no network access required.
Run with:  pytest tests/unit/test_agreement_finder.py -v
"""

from unittest.mock import MagicMock

import pytest
import requests

from assist_agreement import (
    AgreementNotFoundError,
    AgreementRecord,
    AmbiguousAgreementError,
    AssistAgreementFinder,
    CategoryNotFoundError,
)

# ---------------------------------------------------------------------------
# Realistic mock payloads (mirrors the live ASSIST.org JSON schema)
# ---------------------------------------------------------------------------

MOCK_CATEGORIES = [
    {
        "label": "Major",
        "code": "major",
        "reportType": 1,
        "reportCategoryType": 1,
        "courseTransferItemType": 1,
        "hasReports": True,
    },
    {
        "label": "General Education",
        "code": "ge",
        "reportType": 2,
        "reportCategoryType": 2,
        "courseTransferItemType": 2,
        "hasReports": True,
    },
]

# Key format: "{academicYearId}/{sendingId}/to/{receivingId}/Major/{UUID}"
MOCK_AGREEMENTS = {
    "reports": [
        {
            "label": "Computer Science B.S.",
            "key": "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000001",
            "ownerInstitutionId": 89,
        },
        {
            "label": "Computer Science B.A.",
            "key": "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000002",
            "ownerInstitutionId": 89,
        },
        {
            "label": "Mathematics B.S.",
            "key": "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000003",
            "ownerInstitutionId": 89,
        },
        {
            "label": "Applied Mathematics B.S.",
            "key": "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000004",
            "ownerInstitutionId": 89,
        },
    ],
    "allReports": [
        {
            "label": "All Majors",
            "key": "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000099",
            "ownerInstitutionId": 89,
        }
    ],
}

CS_BS_KEY         = "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000001"
CS_BA_KEY         = "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000002"
MATH_BS_KEY       = "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000003"
AMATH_BS_KEY      = "76/113/to/89/Major/aaaaaaaa-0000-0000-0000-000000000004"
CS_BS_ARTIFACT_ID = "aaaaaaaa-0000-0000-0000-000000000001"

RECEIVING_ID     = 89
SENDING_ID       = 113
ACADEMIC_YEAR_ID = 76


# ---------------------------------------------------------------------------
# Fixtures / mock helpers
# ---------------------------------------------------------------------------


def _make_response(payload):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = payload
    return resp


def _mock_session(path_map: dict) -> MagicMock:
    """Dispatch mock responses by URL substring."""
    session = MagicMock()

    def side_effect(url, **kwargs):
        for path, data in path_map.items():
            if path in url:
                return _make_response(data)
        raise AssertionError(f"Unexpected URL in test: {url}")

    session.get.side_effect = side_effect
    return session


@pytest.fixture
def finder():
    """Finder pre-wired with both mock endpoints."""
    session = _mock_session(
        {
            "/api/agreements/categories": MOCK_CATEGORIES,
            "/api/agreements": MOCK_AGREEMENTS,
        }
    )
    return AssistAgreementFinder(session=session)


# ---------------------------------------------------------------------------
# get_category_code
# ---------------------------------------------------------------------------


class TestGetCategoryCode:
    def test_major_returns_code(self, finder):
        code = finder.get_category_code(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID)
        assert code == "major"

    def test_general_education_returns_code(self, finder):
        code = finder.get_category_code(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, label="General Education"
        )
        assert code == "ge"

    def test_case_insensitive_label_lookup(self, finder):
        assert (
            finder.get_category_code(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "MAJOR")
            == "major"
        )

    def test_missing_category_raises(self, finder):
        with pytest.raises(CategoryNotFoundError, match="not found"):
            finder.get_category_code(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, label="Nonexistent"
            )

    def test_missing_category_lists_available(self, finder):
        with pytest.raises(CategoryNotFoundError, match="Major"):
            finder.get_category_code(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, label="Transfer"
            )


# ---------------------------------------------------------------------------
# list_agreements
# ---------------------------------------------------------------------------


class TestListAgreements:
    def test_returns_correct_count(self, finder):
        # "All Majors" catchall must be excluded — only the 4 individual majors
        records = finder.list_agreements(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID)
        assert len(records) == 4

    def test_all_majors_catchall_excluded(self, finder):
        records = finder.list_agreements(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID)
        labels = [r.label for r in records]
        assert "All Majors" not in labels

    def test_returns_agreement_records(self, finder):
        records = finder.list_agreements(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID)
        assert all(isinstance(r, AgreementRecord) for r in records)

    def test_artifact_id_extracted_from_key(self, finder):
        records = finder.list_agreements(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID)
        cs_bs = next(r for r in records if r.label == "Computer Science B.S.")
        assert cs_bs.artifact_id == CS_BS_ARTIFACT_ID

    def test_key_and_artifact_id_consistent(self, finder):
        """artifact_id must always be the final segment of key."""
        for record in finder.list_agreements(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID):
            assert record.key.endswith(record.artifact_id)


# ---------------------------------------------------------------------------
# find_agreement — happy paths
# ---------------------------------------------------------------------------


class TestFindAgreement:
    def test_exact_match_returns_key(self, finder):
        """Core unit-test goal: correct key for a given major name and two IDs."""
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science B.S."
        )
        assert result.key == CS_BS_KEY

    def test_exact_match_returns_artifact_id(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science B.S."
        )
        assert result.artifact_id == CS_BS_ARTIFACT_ID

    def test_exact_match_returns_label(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science B.S."
        )
        assert result.label == "Computer Science B.S."

    def test_match_is_case_insensitive(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "computer science b.s."
        )
        assert result.key == CS_BS_KEY

    def test_leading_trailing_whitespace_stripped(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "  Computer Science B.S.  "
        )
        assert result.key == CS_BS_KEY

    def test_mathematics_exact_match(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Mathematics B.S."
        )
        assert result.key == MATH_BS_KEY

    def test_single_substring_match_resolves(self, finder):
        # Only one major contains "Applied Mathematics"
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Applied Mathematics"
        )
        assert result.key == AMATH_BS_KEY

    def test_owner_institution_id_correct(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science B.S."
        )
        assert result.owner_institution_id == RECEIVING_ID


# ---------------------------------------------------------------------------
# find_agreement — error paths
# ---------------------------------------------------------------------------


class TestFindAgreementErrors:
    def test_ambiguous_substring_raises(self, finder):
        """'Computer Science' matches both B.S. and B.A. — must raise."""
        with pytest.raises(AmbiguousAgreementError) as exc_info:
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science"
            )
        msg = str(exc_info.value)
        assert "Computer Science B.S." in msg
        assert "Computer Science B.A." in msg

    def test_ambiguous_error_suggests_full_label(self, finder):
        with pytest.raises(AmbiguousAgreementError, match="full degree label"):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science"
            )

    def test_no_match_raises_not_found(self, finder):
        with pytest.raises(AgreementNotFoundError):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Physics B.S."
            )

    def test_typo_raises_with_suggestions(self, finder):
        with pytest.raises(AgreementNotFoundError, match="Did you mean"):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Mathematcs B.S."
            )

    def test_gibberish_raises_without_suggestions(self, finder):
        with pytest.raises(AgreementNotFoundError):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Xyzzy Underwater Basket Weaving"
            )

    def test_missing_category_propagates(self):
        session = _mock_session({"/api/agreements/categories": []})
        finder = AssistAgreementFinder(session=session)
        with pytest.raises(CategoryNotFoundError):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science B.S."
            )

    def test_http_error_on_categories_propagates(self):
        session = MagicMock()
        session.get.return_value.raise_for_status.side_effect = requests.HTTPError("503")
        finder = AssistAgreementFinder(session=session)
        with pytest.raises(requests.HTTPError):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science B.S."
            )

    def test_http_error_on_agreements_propagates(self):
        """Categories succeed but /api/agreements blows up."""
        session = MagicMock()

        def side_effect(url, **kwargs):
            if "categories" in url:
                return _make_response(MOCK_CATEGORIES)
            resp = MagicMock()
            resp.raise_for_status.side_effect = requests.HTTPError("500")
            return resp

        session.get.side_effect = side_effect
        finder = AssistAgreementFinder(session=session)
        with pytest.raises(requests.HTTPError):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Computer Science B.S."
            )
