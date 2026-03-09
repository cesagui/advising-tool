"""
Integration tests for AssistIdentityManager — hit the live ASSIST.org API.

Run explicitly:
    pytest tests/integration/test_assist_identity.py -v

Skip in offline / CI environments:
    pytest -m "not integration"

Module-scoped fixtures cache the raw API payloads so the full suite makes
exactly TWO outbound requests regardless of how many tests run.
"""

import pytest
import requests

from assist_identity import (
    AcademicYearNotFoundError,
    AssistIdentityManager,
    InstitutionNotFoundError,
)

pytestmark = pytest.mark.integration

# ---------------------------------------------------------------------------
# Known-good values verified against the live API on 2026-03-07
# ---------------------------------------------------------------------------

UC_DAVIS_ID       = 89   # "University of California, Davis"
DE_ANZA_ID        = 113  # "De Anza College"
FOOTHILL_ID       = 51   # "Foothill College"
YEAR_2025_2026_ID = 76   # FallYear=2025
YEAR_2024_2025_ID = 75   # FallYear=2024


# ---------------------------------------------------------------------------
# Shared fixtures  (scope="module" → one HTTP call per endpoint per test run)
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def mgr():
    return AssistIdentityManager()


@pytest.fixture(scope="module")
def raw_institutions(mgr):
    """Raw list from GET /api/institutions — fetched once for the whole module."""
    return mgr._get("/api/institutions")


@pytest.fixture(scope="module")
def raw_years(mgr):
    """Raw list from GET /api/academicYears — fetched once for the whole module."""
    return mgr._get("/api/academicYears")


# ---------------------------------------------------------------------------
# Schema validation — assert the live payload matches the expected contract
# ---------------------------------------------------------------------------


class TestInstitutionsSchema:
    def test_returns_nonempty_list(self, raw_institutions):
        assert isinstance(raw_institutions, list)
        assert len(raw_institutions) > 50, "Expected 50+ institutions from ASSIST"

    def test_every_entry_has_id_and_names(self, raw_institutions):
        for inst in raw_institutions:
            assert isinstance(inst.get("id"), int), f"Bad 'id' in: {inst}"
            assert isinstance(inst.get("names"), list), f"Bad 'names' in: {inst}"
            assert len(inst["names"]) > 0, f"Empty 'names' list in: {inst}"
            assert isinstance(inst["names"][0].get("name"), str), f"Bad name string in: {inst}"

    def test_ids_are_unique(self, raw_institutions):
        ids = [inst["id"] for inst in raw_institutions]
        assert len(ids) == len(set(ids)), "Duplicate institution IDs found"


class TestAcademicYearsSchema:
    def test_returns_nonempty_list(self, raw_years):
        assert isinstance(raw_years, list)
        assert len(raw_years) > 10

    def test_every_entry_has_id_and_fall_year(self, raw_years):
        for entry in raw_years:
            assert isinstance(entry.get("Id"), int), f"Bad 'Id' in: {entry}"
            assert isinstance(entry.get("FallYear"), int), f"Bad 'FallYear' in: {entry}"

    def test_recent_years_are_present(self, raw_years):
        fall_years = {y["FallYear"] for y in raw_years}
        for year in (2020, 2021, 2022, 2023, 2024, 2025):
            assert year in fall_years, f"Expected FallYear {year} in response"

    def test_fall_year_ids_are_unique(self, raw_years):
        ids = [y["Id"] for y in raw_years]
        assert len(ids) == len(set(ids)), "Duplicate academic-year IDs found"


# ---------------------------------------------------------------------------
# get_institution_id — live lookups
# ---------------------------------------------------------------------------


class TestGetInstitutionIdLive:
    def test_uc_davis_full_name(self, mgr):
        """The canonical name on ASSIST is the full form, not the abbreviation."""
        assert mgr.get_institution_id("University of California, Davis") == UC_DAVIS_ID

    def test_de_anza_college(self, mgr):
        assert mgr.get_institution_id("De Anza College") == DE_ANZA_ID

    def test_foothill_college(self, mgr):
        assert mgr.get_institution_id("Foothill College") == FOOTHILL_ID

    def test_lookup_is_case_insensitive(self, mgr):
        assert mgr.get_institution_id("de anza college") == DE_ANZA_ID
        assert mgr.get_institution_id("FOOTHILL COLLEGE") == FOOTHILL_ID

    def test_substring_match_without_suffix(self, mgr):
        # "Foothill" is a substring of "Foothill College"
        assert mgr.get_institution_id("Foothill") == FOOTHILL_ID

    def test_uc_davis_abbreviation_raises(self, mgr):
        """
        'UC Davis' is NOT an official ASSIST name; the error message should
        guide the user toward the full official name.
        """
        with pytest.raises(InstitutionNotFoundError):
            mgr.get_institution_id("UC Davis")

    def test_nonsense_input_raises(self, mgr):
        with pytest.raises(InstitutionNotFoundError):
            mgr.get_institution_id("Hogwarts School of Witchcraft")


# ---------------------------------------------------------------------------
# get_academic_year_id — live lookups
# ---------------------------------------------------------------------------


class TestGetAcademicYearIdLive:
    def test_2025_2026(self, mgr):
        assert mgr.get_academic_year_id("2025-2026") == YEAR_2025_2026_ID

    def test_2024_2025(self, mgr):
        assert mgr.get_academic_year_id("2024-2025") == YEAR_2024_2025_ID

    def test_fall_year_is_always_start_of_range(self, mgr, raw_years):
        """
        Spot-check: for every year in the live payload, constructing
        'YYYY-(YYYY+1)' and looking it up must return the same Id.
        """
        for entry in raw_years[:10]:   # limit to 10 to keep the test fast
            year_str = f"{entry['FallYear']}-{entry['FallYear'] + 1}"
            assert mgr.get_academic_year_id(year_str) == entry["Id"]

    def test_malformed_string_raises(self, mgr):
        with pytest.raises(AcademicYearNotFoundError, match="Cannot parse"):
            mgr.get_academic_year_id("spring2025")

    def test_out_of_range_year_raises(self, mgr):
        with pytest.raises(AcademicYearNotFoundError, match="No academic year found"):
            mgr.get_academic_year_id("1799-1800")
