"""
Integration tests for AssistScraper — runs the full pipeline against the
live ASSIST.org API.

One module-scoped fixture executes the complete five-step pipeline once;
all tests share the cached output.

Run explicitly:
    pytest tests/integration/test_scraper.py -v

Skip in offline / CI environments:
    pytest -m "not integration"

Known values for De Anza -> UC Davis, CS B.S., 2025-2026 (verified 2026-03-07):
  Total articulation rows: 20
  Series-type UC rows:     2  (each has two receiving courses)
  OR rows:                 >= 1
  Required rows:           >= 1
"""

import json

import pytest

from assist_scraper import AssistScraper

pytestmark = pytest.mark.integration


# ---------------------------------------------------------------------------
# Shared fixture
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def records() -> list[dict]:
    """Run the full pipeline once; reuse across every test in this module."""
    return AssistScraper().run(
        cc="De Anza College",
        university="University of California, Davis",
        major="Computer Science B.S.",
        year="2025-2026",
    )


# ---------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------


class TestStructure:
    def test_returns_list(self, records):
        assert isinstance(records, list)

    def test_count_matches_known_articulation_rows(self, records):
        assert len(records) == 20

    def test_every_record_has_three_keys(self, records):
        expected = {"university_course", "cc_courses", "requirement_status"}
        for rec in records:
            assert set(rec.keys()) == expected

    def test_all_values_are_strings(self, records):
        for rec in records:
            for val in rec.values():
                assert isinstance(val, str), f"Non-string value: {val!r}"

    def test_no_empty_university_course(self, records):
        for rec in records:
            assert rec["university_course"].strip(), "Empty university_course field"

    def test_no_empty_cc_courses(self, records):
        for rec in records:
            assert rec["cc_courses"].strip(), "Empty cc_courses field"

    def test_all_statuses_are_valid(self, records):
        valid = {"Required", "Series", "Or", "NoArticulation"}
        for rec in records:
            assert rec["requirement_status"] in valid, (
                f"Unknown status: {rec['requirement_status']!r}"
            )


# ---------------------------------------------------------------------------
# Logic-type distribution
# ---------------------------------------------------------------------------


class TestLogicTypeDistribution:
    def test_at_least_one_required(self, records):
        assert any(r["requirement_status"] == "Required" for r in records)

    def test_at_least_one_or(self, records):
        assert any(r["requirement_status"] == "Or" for r in records)

    def test_known_series_uc_rows_present(self, records):
        # CS B.S. has 2 Series-type UC rows (MAT 021C+021D and one other)
        series_rows = [r for r in records if " AND " in r["university_course"]]
        assert len(series_rows) == 2

    def test_series_uc_rows_contain_021c_021d(self, records):
        uc_courses = " ".join(r["university_course"] for r in records)
        assert "021C" in uc_courses
        assert "021D" in uc_courses


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


class TestFormatting:
    def test_university_course_contains_em_dash(self, records):
        # Every non-empty UC course string uses " — " as separator
        for rec in records:
            assert "\u2014" in rec["university_course"], (
                f"Missing em dash in: {rec['university_course']!r}"
            )

    def test_university_course_contains_units(self, records):
        for rec in records:
            assert "units" in rec["university_course"], (
                f"Missing units in: {rec['university_course']!r}"
            )

    def test_or_rows_use_or_separator(self, records):
        or_rows = [r for r in records if r["requirement_status"] == "Or"]
        assert all(" OR " in r["cc_courses"] for r in or_rows)

    def test_series_rows_use_and_separator(self, records):
        series_rows = [r for r in records if r["requirement_status"] == "Series"]
        assert all(" AND " in r["cc_courses"] for r in series_rows)

    def test_or_with_series_groups_uses_parens(self, records):
        # Any OR row whose CC courses contain parentheses has multi-course groups
        paren_rows = [
            r for r in records
            if r["requirement_status"] == "Or" and "(" in r["cc_courses"]
        ]
        assert len(paren_rows) >= 1


# ---------------------------------------------------------------------------
# to_markdown
# ---------------------------------------------------------------------------


class TestToMarkdown:
    @pytest.fixture(scope="class")
    def md(self, records):
        return AssistScraper.to_markdown(records)

    def test_has_correct_line_count(self, md, records):
        assert len(md.splitlines()) == len(records) + 2

    def test_all_lines_pipe_delimited(self, md):
        for line in md.splitlines():
            assert line.startswith("|") and line.endswith("|")

    def test_header_present(self, md):
        assert "University Course" in md
        assert "CC Course(s)" in md
        assert "Requirement Status" in md


# ---------------------------------------------------------------------------
# to_json
# ---------------------------------------------------------------------------


class TestToJson:
    @pytest.fixture(scope="class")
    def parsed(self, records):
        return json.loads(AssistScraper.to_json(records))

    def test_valid_json_list(self, parsed):
        assert isinstance(parsed, list)

    def test_correct_count(self, parsed, records):
        assert len(parsed) == len(records)

    def test_all_keys_present(self, parsed):
        for item in parsed:
            assert set(item.keys()) == {"university_course", "cc_courses", "requirement_status"}
