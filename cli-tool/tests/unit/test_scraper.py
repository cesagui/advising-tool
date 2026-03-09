"""
Unit tests for AssistScraper  (Prompt 5 of 5).

All five upstream HTTP endpoints are replaced by a single mock session that
dispatches on URL substring.  The "Golden" dataset exercises every logic type
produced by RequirementParser (Required, Series, Or, NoArticulation, plus the
Series-type UC row with two receiving courses).

Run with:  pytest tests/unit/test_scraper.py -v
"""

import json
from unittest.mock import MagicMock

import pytest

from assist_scraper import AssistScraper

# ---------------------------------------------------------------------------
# Golden fixture data — mirrors the verified live API shapes
# ---------------------------------------------------------------------------

_INSTITUTIONS = [
    {
        "id": 113,
        "names": [{"name": "De Anza College"}],
        "code": "DA      ",
        "isCommunityCollege": True,
    },
    {
        "id": 89,
        "names": [{"name": "University of California, Davis"}],
        "code": "UCD     ",
        "isCommunityCollege": False,
    },
]

_YEARS = [{"Id": 76, "FallYear": 2025}]

_CATEGORIES = [{"label": "Major", "code": "major", "hasReports": True}]

_AGREEMENTS = {
    "reports": [
        {
            "label": "Computer Science B.S.",
            "key": "76/113/to/89/Major/golden-uuid-0001",
            "ownerInstitutionId": 89,
        }
    ],
    "allReports": [
        {
            "label": "All Majors",
            "key": "76/113/to/89/Major/all-uuid",
            "ownerInstitutionId": 89,
        }
    ],
}

# Five articulation rows that cover every LogicType.
# Articulations are pre-parsed Python structures (DataFetcher._parse_result_fields
# skips json.loads when the value is already a list).
_ARTICULATIONS = {
    "result": {
        "name": "Computer Science B.S.",
        "type": "Major",
        "publishDate": "2025-11-17",
        "receivingInstitution": {"id": 89, "name": "University of California, Davis"},
        "sendingInstitution": {"id": 113, "name": "De Anza College"},
        "academicYear": {"id": 76, "name": "2025-2026"},
        "templateAssets": [
            # Group A — Following: ECS 10 (PID 1001), ECS 36A (PID 1002)
            {
                "type": "RequirementGroup",
                "groupId": "group-a",
                "position": 0,
                "hideSectionLetters": False,
                "instruction": {"type": "Following", "id": "i-a", "selectionType": "Complete"},
                "sections": [
                    {
                        "type": "Section",
                        "position": 0,
                        "rows": [
                            {"position": 0, "cells": [
                                {"type": "Course", "id": "x", "position": 0, "attributes": [],
                                 "visibleCrossListedCourses": [], "requisites": [],
                                 "courseAttributes": [],
                                 "course": {"courseIdentifierParentId": 1001,
                                            "courseTitle": "Introduction to the Profession",
                                            "courseNumber": "ECS 10", "prefix": "ECS",
                                            "minUnits": 3.0, "maxUnits": 3.0}}
                            ], "attributes": []},
                            {"position": 1, "cells": [
                                {"type": "Course", "id": "x", "position": 0, "attributes": [],
                                 "visibleCrossListedCourses": [], "requisites": [],
                                 "courseAttributes": [],
                                 "course": {"courseIdentifierParentId": 1002,
                                            "courseTitle": "Programming and Problem Solving I",
                                            "courseNumber": "ECS 36A", "prefix": "ECS",
                                            "minUnits": 4.0, "maxUnits": 4.0}}
                            ], "attributes": []},
                        ],
                        "advisements": [], "attributes": [],
                    }
                ],
                "showConjunctionBetweenSections": False,
                "advisements": [], "attributes": [],
                "academicYearId": 0, "institutionParentId": 0,
            },
            # Group B — NFromArea(2): MAT 021B (PID 1003), ECS 20 (PID 1004)
            {
                "type": "RequirementGroup",
                "groupId": "group-b",
                "position": 1,
                "hideSectionLetters": False,
                "instruction": {"type": "NFromArea", "amount": 2.0,
                                "amountQuantifier": "None", "amountUnitType": "Course",
                                "id": "i-b", "selectionType": "Complete"},
                "sections": [
                    {
                        "type": "Section",
                        "position": 0,
                        "rows": [
                            {"position": 0, "cells": [
                                {"type": "Course", "id": "x", "position": 0, "attributes": [],
                                 "visibleCrossListedCourses": [], "requisites": [],
                                 "courseAttributes": [],
                                 "course": {"courseIdentifierParentId": 1003,
                                            "courseTitle": "Calculus",
                                            "courseNumber": "021B", "prefix": "MAT",
                                            "minUnits": 4.0, "maxUnits": 4.0}}
                            ], "attributes": []},
                            {"position": 1, "cells": [
                                {"type": "Course", "id": "x", "position": 0, "attributes": [],
                                 "visibleCrossListedCourses": [], "requisites": [],
                                 "courseAttributes": [],
                                 "course": {"courseIdentifierParentId": 1004,
                                            "courseTitle": "Discrete Mathematics",
                                            "courseNumber": "ECS 20", "prefix": "ECS",
                                            "minUnits": 4.0, "maxUnits": 4.0}}
                            ], "attributes": []},
                        ],
                        "advisements": [], "attributes": [],
                    }
                ],
                "showConjunctionBetweenSections": False,
                "advisements": [], "attributes": [],
                "academicYearId": 0, "institutionParentId": 0,
            },
            # Non-group asset — should be ignored
            {"type": "RequirementTitle", "content": "MATHEMATICS", "groupId": "t-1",
             "position": 2, "area": "Requirements"},
        ],
        # Row 4 (MAT 021C+021D Series-UC) is intentionally left unassigned
        # so it becomes an orphan in a trailing FOLLOWING group.
        "articulations": [
            # Row 0 — REQUIRED: one UC course, one CC course
            {
                "templateCellId": "cell-001",
                "articulation": {
                    "type": "Course",
                    "course": {
                        "courseIdentifierParentId": 1001,
                        "courseTitle": "Introduction to the Profession",
                        "courseNumber": "ECS 10",
                        "prefix": "ECS",
                        "minUnits": 3.0,
                        "maxUnits": 3.0,
                    },
                    "sendingArticulation": {
                        "noArticulationReason": None,
                        "deniedCourses": [],
                        "items": [
                            {
                                "courseConjunction": "And",
                                "items": [
                                    {
                                        "courseIdentifierParentId": 2001,
                                        "courseTitle": "Introduction to Programming",
                                        "courseNumber": "CIS 1A",
                                        "prefix": "CIS",
                                        "minUnits": 4.5,
                                        "maxUnits": 4.5,
                                    }
                                ],
                                "position": 0,
                                "type": "CourseGroup",
                                "attributes": [],
                            }
                        ],
                        "courseGroupConjunctions": [],
                        "type": "SendingArticulation",
                        "attributes": [],
                    },
                },
            },
            # Row 1 — SERIES: one UC course, three CC courses all required
            {
                "templateCellId": "cell-002",
                "articulation": {
                    "type": "Course",
                    "course": {
                        "courseIdentifierParentId": 1002,
                        "courseTitle": "Programming and Problem Solving I",
                        "courseNumber": "ECS 36A",
                        "prefix": "ECS",
                        "minUnits": 4.0,
                        "maxUnits": 4.0,
                    },
                    "sendingArticulation": {
                        "noArticulationReason": None,
                        "deniedCourses": [],
                        "items": [
                            {
                                "courseConjunction": "And",
                                "items": [
                                    {
                                        "courseIdentifierParentId": 2001,
                                        "courseTitle": "Introduction to Programming",
                                        "courseNumber": "CIS 1A",
                                        "prefix": "CIS",
                                        "minUnits": 4.5,
                                        "maxUnits": 4.5,
                                    },
                                    {
                                        "courseIdentifierParentId": 2002,
                                        "courseTitle": "Object-Oriented Programming",
                                        "courseNumber": "CIS 1B",
                                        "prefix": "CIS",
                                        "minUnits": 4.5,
                                        "maxUnits": 4.5,
                                    },
                                    {
                                        "courseIdentifierParentId": 2003,
                                        "courseTitle": "Advanced Data Structures",
                                        "courseNumber": "CIS 1C",
                                        "prefix": "CIS",
                                        "minUnits": 4.5,
                                        "maxUnits": 4.5,
                                    },
                                ],
                                "position": 0,
                                "type": "CourseGroup",
                                "attributes": [],
                            }
                        ],
                        "courseGroupConjunctions": [],
                        "type": "SendingArticulation",
                        "attributes": [],
                    },
                },
            },
            # Row 2 — OR: one UC course, two single-course options
            {
                "templateCellId": "cell-003",
                "articulation": {
                    "type": "Course",
                    "course": {
                        "courseIdentifierParentId": 1003,
                        "courseTitle": "Calculus",
                        "courseNumber": "021B",
                        "prefix": "MAT",
                        "minUnits": 4.0,
                        "maxUnits": 4.0,
                    },
                    "sendingArticulation": {
                        "noArticulationReason": None,
                        "deniedCourses": [],
                        "items": [
                            {
                                "courseConjunction": "And",
                                "items": [
                                    {
                                        "courseIdentifierParentId": 2005,
                                        "courseTitle": "Calculus II",
                                        "courseNumber": "1B",
                                        "prefix": "MATH",
                                        "minUnits": 5.0,
                                        "maxUnits": 5.0,
                                    }
                                ],
                                "position": 0,
                                "type": "CourseGroup",
                                "attributes": [],
                            },
                            {
                                "courseConjunction": "And",
                                "items": [
                                    {
                                        "courseIdentifierParentId": 2006,
                                        "courseTitle": "Calculus II - HONORS",
                                        "courseNumber": "1BH",
                                        "prefix": "MATH",
                                        "minUnits": 5.0,
                                        "maxUnits": 5.0,
                                    }
                                ],
                                "position": 1,
                                "type": "CourseGroup",
                                "attributes": [],
                            },
                        ],
                        "courseGroupConjunctions": [
                            {
                                "groupConjunction": "Or",
                                "sendingCourseGroupBeginPosition": 0,
                                "sendingCourseGroupEndPosition": 1,
                            }
                        ],
                        "type": "SendingArticulation",
                        "attributes": [],
                    },
                },
            },
            # Row 3 — NO_ARTICULATION: no CC equivalent
            {
                "templateCellId": "cell-004",
                "articulation": {
                    "type": "Course",
                    "course": {
                        "courseIdentifierParentId": 1004,
                        "courseTitle": "Discrete Mathematics",
                        "courseNumber": "ECS 20",
                        "prefix": "ECS",
                        "minUnits": 4.0,
                        "maxUnits": 4.0,
                    },
                    "sendingArticulation": {
                        "noArticulationReason": "No Course Articulated",
                        "deniedCourses": [],
                        "items": [],
                        "courseGroupConjunctions": [],
                        "type": "SendingArticulation",
                        "attributes": [],
                    },
                },
            },
            # Row 4 — Series UC type: two receiving courses, OR between two series groups
            {
                "templateCellId": "cell-005",
                "articulation": {
                    "type": "Series",
                    "series": {
                        "conjunction": "And",
                        "name": "MAT 021C, MAT 021D",
                        "courses": [
                            {
                                "courseIdentifierParentId": 1005,
                                "courseTitle": "Calculus",
                                "courseNumber": "021C",
                                "prefix": "MAT",
                                "minUnits": 4.0,
                                "maxUnits": 4.0,
                            },
                            {
                                "courseIdentifierParentId": 1006,
                                "courseTitle": "Vector Analysis",
                                "courseNumber": "021D",
                                "prefix": "MAT",
                                "minUnits": 4.0,
                                "maxUnits": 4.0,
                            },
                        ],
                    },
                    "sendingArticulation": {
                        "noArticulationReason": None,
                        "deniedCourses": [],
                        "items": [
                            {
                                "courseConjunction": "And",
                                "items": [
                                    {
                                        "courseIdentifierParentId": 2007,
                                        "courseTitle": "Calculus III",
                                        "courseNumber": "1C",
                                        "prefix": "MATH",
                                        "minUnits": 5.0,
                                        "maxUnits": 5.0,
                                    },
                                    {
                                        "courseIdentifierParentId": 2008,
                                        "courseTitle": "Calculus IV",
                                        "courseNumber": "1D",
                                        "prefix": "MATH",
                                        "minUnits": 5.0,
                                        "maxUnits": 5.0,
                                    },
                                ],
                                "position": 0,
                                "type": "CourseGroup",
                                "attributes": [],
                            },
                            {
                                "courseConjunction": "And",
                                "items": [
                                    {
                                        "courseIdentifierParentId": 2007,
                                        "courseTitle": "Calculus III",
                                        "courseNumber": "1C",
                                        "prefix": "MATH",
                                        "minUnits": 5.0,
                                        "maxUnits": 5.0,
                                    },
                                    {
                                        "courseIdentifierParentId": 2009,
                                        "courseTitle": "Calculus IV - HONORS",
                                        "courseNumber": "1DH",
                                        "prefix": "MATH",
                                        "minUnits": 5.0,
                                        "maxUnits": 5.0,
                                    },
                                ],
                                "position": 1,
                                "type": "CourseGroup",
                                "attributes": [],
                            },
                        ],
                        "courseGroupConjunctions": [
                            {
                                "groupConjunction": "Or",
                                "sendingCourseGroupBeginPosition": 0,
                                "sendingCourseGroupEndPosition": 1,
                            }
                        ],
                        "type": "SendingArticulation",
                        "attributes": [],
                    },
                },
            },
        ],
    }
}

# ---------------------------------------------------------------------------
# Mock session fixture
# ---------------------------------------------------------------------------


def _make_resp(payload):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = payload
    resp.content = b"placeholder"
    return resp


def _mock_session():
    """Dispatch by URL substring; more-specific paths listed first."""
    dispatch = {
        "/api/institutions": _make_resp(_INSTITUTIONS),
        "/api/academicYears": _make_resp(_YEARS),
        "/api/agreements/categories": _make_resp(_CATEGORIES),
        "/api/agreements": _make_resp(_AGREEMENTS),
        "/api/articulation/Agreements": _make_resp(_ARTICULATIONS),
    }
    session = MagicMock()

    def side_effect(url, **kwargs):
        for path, resp in dispatch.items():
            if path in url:
                return resp
        raise AssertionError(f"Unexpected URL in test: {url!r}")

    session.get.side_effect = side_effect
    return session


@pytest.fixture
def scraper():
    return AssistScraper(session=_mock_session())


@pytest.fixture
def records(scraper):
    return scraper.run(
        cc="De Anza College",
        university="University of California, Davis",
        major="Computer Science B.S.",
        year="2025-2026",
    )


# ---------------------------------------------------------------------------
# TestPipelineOutput — record count, structure, and field content
# ---------------------------------------------------------------------------


class TestPipelineOutput:
    def test_returns_five_records(self, records):
        assert len(records) == 5

    def test_all_records_have_required_keys(self, records):
        for rec in records:
            assert "university_course" in rec
            assert "cc_courses" in rec
            assert "requirement_status" in rec

    def test_no_extra_keys(self, records):
        expected = {"university_course", "cc_courses", "requirement_status"}
        for rec in records:
            assert set(rec.keys()) == expected


# ---------------------------------------------------------------------------
# TestRequiredRow
# ---------------------------------------------------------------------------


class TestRequiredRow:
    @pytest.fixture
    def row(self, records):
        return records[0]

    def test_requirement_status(self, row):
        assert row["requirement_status"] == "Required"

    def test_university_course_contains_number(self, row):
        assert "ECS 10" in row["university_course"]

    def test_university_course_contains_title(self, row):
        assert "Introduction to the Profession" in row["university_course"]

    def test_university_course_contains_units(self, row):
        assert "3.0 units" in row["university_course"]

    def test_cc_courses_is_single_course(self, row):
        assert row["cc_courses"] == "CIS CIS 1A"

    def test_cc_courses_no_and_or(self, row):
        assert " AND " not in row["cc_courses"]
        assert " OR " not in row["cc_courses"]


# ---------------------------------------------------------------------------
# TestSeriesRow
# ---------------------------------------------------------------------------


class TestSeriesRow:
    @pytest.fixture
    def row(self, records):
        return records[1]

    def test_requirement_status(self, row):
        assert row["requirement_status"] == "Series"

    def test_university_course_is_ecs_36a(self, row):
        assert "ECS 36A" in row["university_course"]

    def test_cc_courses_contains_all_three(self, row):
        assert "CIS 1A" in row["cc_courses"]
        assert "CIS 1B" in row["cc_courses"]
        assert "CIS 1C" in row["cc_courses"]

    def test_cc_courses_uses_and(self, row):
        assert " AND " in row["cc_courses"]

    def test_cc_courses_no_or(self, row):
        assert " OR " not in row["cc_courses"]


# ---------------------------------------------------------------------------
# TestOrRow
# ---------------------------------------------------------------------------


class TestOrRow:
    @pytest.fixture
    def row(self, records):
        return records[2]

    def test_requirement_status(self, row):
        assert row["requirement_status"] == "Or"

    def test_university_course_is_mat_021b(self, row):
        assert "021B" in row["university_course"]

    def test_cc_courses_contains_both_options(self, row):
        assert "MATH 1B" in row["cc_courses"]
        assert "MATH 1BH" in row["cc_courses"]

    def test_cc_courses_uses_or(self, row):
        assert " OR " in row["cc_courses"]

    def test_cc_courses_no_and(self, row):
        assert " AND " not in row["cc_courses"]

    def test_cc_courses_no_parens_for_single_courses(self, row):
        # Parens only added when a group has >1 course
        assert "(" not in row["cc_courses"]


# ---------------------------------------------------------------------------
# TestNoArticulationRow
# ---------------------------------------------------------------------------


class TestNoArticulationRow:
    @pytest.fixture
    def row(self, records):
        return records[3]

    def test_requirement_status(self, row):
        assert row["requirement_status"] == "NoArticulation"

    def test_university_course_is_ecs_20(self, row):
        assert "ECS 20" in row["university_course"]

    def test_cc_courses_shows_reason(self, row):
        assert row["cc_courses"] == "No Course Articulated"


# ---------------------------------------------------------------------------
# TestSeriesUcRow  (type="Series" — two receiving UC courses)
# ---------------------------------------------------------------------------


class TestSeriesUcRow:
    @pytest.fixture
    def row(self, records):
        return records[4]

    def test_requirement_status_is_or(self, row):
        # Two sending groups -> OR
        assert row["requirement_status"] == "Or"

    def test_university_course_contains_both_uc_courses(self, row):
        assert "021C" in row["university_course"]
        assert "021D" in row["university_course"]

    def test_university_course_uses_and(self, row):
        assert " AND " in row["university_course"]

    def test_cc_courses_uses_or(self, row):
        assert " OR " in row["cc_courses"]

    def test_cc_courses_uses_parens_for_series_groups(self, row):
        assert "(" in row["cc_courses"]
        assert ")" in row["cc_courses"]

    def test_cc_courses_contains_1c_and_1d(self, row):
        assert "MATH 1C" in row["cc_courses"]
        assert "MATH 1D" in row["cc_courses"]


# ---------------------------------------------------------------------------
# TestToJson
# ---------------------------------------------------------------------------


class TestToJson:
    def test_returns_valid_json(self, records):
        output = AssistScraper.to_json(records)
        parsed = json.loads(output)
        assert isinstance(parsed, list)

    def test_json_length_matches_records(self, records):
        parsed = json.loads(AssistScraper.to_json(records))
        assert len(parsed) == len(records)

    def test_json_records_have_correct_keys(self, records):
        parsed = json.loads(AssistScraper.to_json(records))
        for item in parsed:
            assert set(item.keys()) == {"university_course", "cc_courses", "requirement_status"}

    def test_json_roundtrip_preserves_values(self, records):
        parsed = json.loads(AssistScraper.to_json(records))
        assert parsed[0]["requirement_status"] == "Required"
        assert parsed[1]["requirement_status"] == "Series"
        assert parsed[2]["requirement_status"] == "Or"
        assert parsed[3]["requirement_status"] == "NoArticulation"

    def test_empty_records_produces_empty_array(self):
        assert AssistScraper.to_json([]) == "[]"


# ---------------------------------------------------------------------------
# TestToMarkdown
# ---------------------------------------------------------------------------


class TestToMarkdown:
    def test_returns_string(self, records):
        assert isinstance(AssistScraper.to_markdown(records), str)

    def test_contains_header_row(self, records):
        md = AssistScraper.to_markdown(records)
        assert "University Course" in md
        assert "CC Course(s)" in md
        assert "Requirement Status" in md

    def test_contains_separator_row(self, records):
        md = AssistScraper.to_markdown(records)
        lines = md.splitlines()
        assert any("---" in line for line in lines)

    def test_row_count_is_records_plus_two(self, records):
        # header + separator + one row per record
        lines = AssistScraper.to_markdown(records).splitlines()
        assert len(lines) == len(records) + 2

    def test_every_line_starts_and_ends_with_pipe(self, records):
        for line in AssistScraper.to_markdown(records).splitlines():
            assert line.startswith("|")
            assert line.endswith("|")

    def test_contains_required_status(self, records):
        assert "Required" in AssistScraper.to_markdown(records)

    def test_contains_series_status(self, records):
        assert "Series" in AssistScraper.to_markdown(records)

    def test_contains_or_status(self, records):
        assert "Or" in AssistScraper.to_markdown(records)

    def test_contains_no_articulation_status(self, records):
        assert "NoArticulation" in AssistScraper.to_markdown(records)

    def test_empty_records_returns_message(self):
        assert AssistScraper.to_markdown([]) == "No articulation data found."


# ---------------------------------------------------------------------------
# Grouped fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def groups(scraper):
    return scraper.run_grouped(
        cc="De Anza College",
        university="University of California, Davis",
        major="Computer Science B.S.",
        year="2025-2026",
    )


# ---------------------------------------------------------------------------
# TestRunGrouped
# ---------------------------------------------------------------------------


class TestRunGrouped:
    def test_returns_three_groups(self, groups):
        # Group A (Following), Group B (NFromArea), orphan group (Following)
        assert len(groups) == 3

    def test_group_a_is_following(self, groups):
        from assist_parser import InstructionType
        assert groups[0].instruction.type == InstructionType.FOLLOWING

    def test_group_b_is_n_from_area(self, groups):
        from assist_parser import InstructionType
        assert groups[1].instruction.type == InstructionType.N_FROM_AREA

    def test_group_b_amount_is_two(self, groups):
        assert groups[1].instruction.amount == 2

    def test_group_a_id(self, groups):
        assert groups[0].group_id == "group-a"

    def test_group_b_id(self, groups):
        assert groups[1].group_id == "group-b"

    def test_group_a_has_two_rows(self, groups):
        assert len(groups[0].rows) == 2

    def test_group_b_has_two_rows(self, groups):
        assert len(groups[1].rows) == 2

    def test_orphan_group_has_one_row(self, groups):
        assert len(groups[2].rows) == 1

    def test_orphan_group_id_is_empty(self, groups):
        assert groups[2].group_id == ""

    def test_all_five_rows_accounted_for(self, groups):
        assert sum(len(g.rows) for g in groups) == 5


# ---------------------------------------------------------------------------
# TestToMarkdownGrouped
# ---------------------------------------------------------------------------


class TestToMarkdownGrouped:
    @pytest.fixture
    def md(self, groups):
        return AssistScraper.to_markdown_grouped(groups)

    def test_returns_string(self, md):
        assert isinstance(md, str)

    def test_contains_complete_all_heading(self, md):
        assert "Complete all" in md

    def test_contains_choose_heading(self, md):
        assert "Choose 2 of 2" in md

    def test_has_three_sections(self, md):
        # Each section starts with "###"
        assert md.count("###") == 3

    def test_contains_ecs_10(self, md):
        assert "ECS 10" in md

    def test_contains_ecs_36a(self, md):
        assert "ECS 36A" in md

    def test_contains_mat_021b(self, md):
        assert "021B" in md

    def test_contains_no_articulation_status(self, md):
        assert "NoArticulation" in md

    def test_empty_groups_returns_message(self):
        assert AssistScraper.to_markdown_grouped([]) == "No articulation data found."

    def test_all_lines_in_tables_use_pipes(self, md):
        table_lines = [l for l in md.splitlines() if l.startswith("|")]
        assert all(l.endswith("|") for l in table_lines)


# ---------------------------------------------------------------------------
# TestToJsonGrouped
# ---------------------------------------------------------------------------


class TestToJsonGrouped:
    @pytest.fixture
    def parsed(self, groups):
        return json.loads(AssistScraper.to_json_grouped(groups))

    def test_returns_valid_json(self, groups):
        output = AssistScraper.to_json_grouped(groups)
        assert isinstance(json.loads(output), list)

    def test_three_group_elements(self, parsed):
        assert len(parsed) == 3

    def test_each_element_has_instruction_and_rows(self, parsed):
        for item in parsed:
            assert "instruction" in item
            assert "rows" in item

    def test_instruction_has_required_keys(self, parsed):
        for item in parsed:
            inst = item["instruction"]
            assert "type" in inst
            assert "amount" in inst
            assert "amount_unit" in inst

    def test_group_a_type_is_following(self, parsed):
        assert parsed[0]["instruction"]["type"] == "Following"

    def test_group_b_type_is_n_from_area(self, parsed):
        assert parsed[1]["instruction"]["type"] == "NFromArea"

    def test_group_b_amount_is_two(self, parsed):
        assert parsed[1]["instruction"]["amount"] == 2

    def test_group_a_rows_count(self, parsed):
        assert len(parsed[0]["rows"]) == 2

    def test_group_b_rows_count(self, parsed):
        assert len(parsed[1]["rows"]) == 2

    def test_orphan_group_rows_count(self, parsed):
        assert len(parsed[2]["rows"]) == 1

    def test_rows_have_flat_record_keys(self, parsed):
        for item in parsed:
            for row in item["rows"]:
                assert set(row.keys()) == {"university_course", "cc_courses", "requirement_status"}

    def test_empty_groups_produces_empty_array(self):
        assert AssistScraper.to_json_grouped([]) == "[]"
