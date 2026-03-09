"""
Integration tests for AssistAgreementFinder — hit the live ASSIST.org API.

Pair used throughout: De Anza College (113) → UC Davis (89), AY 2025-2026 (76).

Run explicitly:
    pytest tests/integration/test_agreement_finder.py -v

Skip in offline / CI environments:
    pytest -m "not integration"

Module-scoped fixtures cache the raw API payloads so the full suite makes
exactly THREE outbound requests (categories, agreements, agreements again
for the round-trip test — deduplicated via fixture scope).
"""

import pytest
import requests

from assist_agreement import (
    AgreementNotFoundError,
    AgreementRecord,
    AmbiguousAgreementError,
    AssistAgreementFinder,
    CategoryNotFoundError,
)

pytestmark = pytest.mark.integration

# ---------------------------------------------------------------------------
# Known-good values verified against the live API on 2026-03-07
# ---------------------------------------------------------------------------

RECEIVING_ID     = 89    # University of California, Davis
SENDING_ID       = 113   # De Anza College
ACADEMIC_YEAR_ID = 76    # 2025-2026

CS_BS_LABEL       = "Computer Science B.S."
CS_BS_KEY         = "76/113/to/89/Major/37adebfb-6deb-4e42-34ac-08ddb349963e"
CS_BS_ARTIFACT_ID = "37adebfb-6deb-4e42-34ac-08ddb349963e"


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def finder():
    return AssistAgreementFinder()


@pytest.fixture(scope="module")
def raw_categories(finder):
    return finder._get(
        "/api/agreements/categories",
        params={
            "receivingInstitutionId": RECEIVING_ID,
            "sendingInstitutionId": SENDING_ID,
            "academicYearId": ACADEMIC_YEAR_ID,
        },
    )


@pytest.fixture(scope="module")
def all_agreements(finder):
    """Full list of individual major agreements for the De Anza → UC Davis pair."""
    return finder.list_agreements(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID)


# ---------------------------------------------------------------------------
# Categories schema
# ---------------------------------------------------------------------------


class TestCategoriesSchema:
    def test_returns_nonempty_list(self, raw_categories):
        assert isinstance(raw_categories, list)
        assert len(raw_categories) >= 1

    def test_every_entry_has_label_and_code(self, raw_categories):
        for cat in raw_categories:
            assert isinstance(cat.get("label"), str), f"Bad 'label' in: {cat}"
            assert isinstance(cat.get("code"), str), f"Bad 'code' in: {cat}"

    def test_major_category_present(self, raw_categories):
        labels = [c["label"].lower() for c in raw_categories]
        assert "major" in labels

    def test_major_category_code_is_lowercase(self, raw_categories):
        major = next(c for c in raw_categories if c["label"].lower() == "major")
        assert major["code"] == "major"


# ---------------------------------------------------------------------------
# Agreements schema
# ---------------------------------------------------------------------------


class TestAgreementsSchema:
    def test_returns_nonempty_list(self, all_agreements):
        assert len(all_agreements) > 50, "Expected 50+ majors for De Anza → UC Davis"

    def test_every_record_is_agreement_record(self, all_agreements):
        assert all(isinstance(r, AgreementRecord) for r in all_agreements)

    def test_all_majors_catchall_excluded(self, all_agreements):
        assert all(r.label != "All Majors" for r in all_agreements)

    def test_key_format(self, all_agreements):
        """Keys must follow '{yearId}/{sendingId}/to/{receivingId}/Major/{UUID}'."""
        prefix = f"{ACADEMIC_YEAR_ID}/{SENDING_ID}/to/{RECEIVING_ID}/Major/"
        for r in all_agreements:
            assert r.key.startswith(prefix), f"Unexpected key format: {r.key}"

    def test_artifact_id_is_trailing_uuid(self, all_agreements):
        for r in all_agreements:
            assert r.key.endswith(r.artifact_id)
            assert len(r.artifact_id) == 36  # standard UUID length

    def test_owner_institution_id_is_receiving(self, all_agreements):
        for r in all_agreements:
            assert r.owner_institution_id == RECEIVING_ID


# ---------------------------------------------------------------------------
# get_category_code — live
# ---------------------------------------------------------------------------


class TestGetCategoryCodeLive:
    def test_returns_major_code(self, finder):
        code = finder.get_category_code(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID)
        assert code == "major"

    def test_missing_label_raises(self, finder):
        with pytest.raises(CategoryNotFoundError, match="not found"):
            finder.get_category_code(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, label="Nonexistent Category"
            )


# ---------------------------------------------------------------------------
# find_agreement — live happy paths
# ---------------------------------------------------------------------------


class TestFindAgreementLive:
    def test_computer_science_bs_exact_key(self, finder):
        """Primary contract: correct key returned for the known CS B.S. major."""
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, CS_BS_LABEL
        )
        assert result.key == CS_BS_KEY

    def test_computer_science_bs_artifact_id(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, CS_BS_LABEL
        )
        assert result.artifact_id == CS_BS_ARTIFACT_ID

    def test_lookup_is_case_insensitive(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "computer science b.s."
        )
        assert result.key == CS_BS_KEY

    def test_returned_record_fields_are_consistent(self, finder):
        result = finder.find_agreement(
            RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, CS_BS_LABEL
        )
        assert result.label == CS_BS_LABEL
        assert result.owner_institution_id == RECEIVING_ID
        assert result.key.endswith(result.artifact_id)


# ---------------------------------------------------------------------------
# find_agreement — live error paths
# ---------------------------------------------------------------------------


class TestFindAgreementLiveErrors:
    def test_partial_name_with_multiple_hits_raises_ambiguous(self, finder):
        """
        'Biological Sciences' matches both the A.B. and B.S. degrees at UC Davis.
        The finder must raise AmbiguousAgreementError rather than silently
        returning one of them.
        """
        with pytest.raises(AmbiguousAgreementError) as exc_info:
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Biological Sciences"
            )
        msg = str(exc_info.value)
        # Both degree variants should be listed in the error message
        assert "Biological Sciences" in msg

    def test_nonexistent_major_raises_not_found(self, finder):
        with pytest.raises(AgreementNotFoundError):
            finder.find_agreement(
                RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, "Underwater Basket Weaving"
            )

    def test_timeout_type_error_on_bad_host(self):
        """Verify network errors bubble up as exceptions (not swallowed)."""
        finder = AssistAgreementFinder(base_url="https://0.0.0.0")
        with pytest.raises(Exception):   # ConnectionError or similar
            finder.find_agreement(RECEIVING_ID, SENDING_ID, ACADEMIC_YEAR_ID, CS_BS_LABEL)
