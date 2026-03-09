"""
Unit tests for RequirementParser  (Prompt 4 of 5).

No HTTP calls — all input is hand-constructed mock data that matches the
verified live API structure (2026-03-07).

Run with:  pytest tests/unit/test_requirement_parser.py -v
"""

import pytest

from assist_parser import (
    ArticulationObject,
    CourseGroup,
    CourseInfo,
    LogicType,
    ParserError,
    RequirementParser,
)

# ---------------------------------------------------------------------------
# Mock-data helpers
# ---------------------------------------------------------------------------


def _course(course_id, title, number, prefix, units=4.0):
    """Return a course dict matching the live API shape."""
    return {
        "courseIdentifierParentId": course_id,
        "courseTitle": title,
        "courseNumber": number,
        "prefix": prefix,
        "minUnits": units,
        "maxUnits": units,
    }


def _group(courses, conjunction="And"):
    """Return a CourseGroup dict matching the live API shape."""
    return {
        "courseConjunction": conjunction,
        "items": courses,
        "position": 0,
        "type": "CourseGroup",
        "attributes": [],
    }


def _sending(groups, no_art_reason=None, conjunctions=None):
    """Return a sendingArticulation dict."""
    return {
        "noArticulationReason": no_art_reason,
        "deniedCourses": [],
        "items": groups,
        "courseGroupConjunctions": conjunctions or [],
        "type": "SendingArticulation",
        "attributes": [],
    }


def _row_course(cell_id, receiving_course, sending_art):
    """Build an articulation row of type 'Course'."""
    return {
        "templateCellId": cell_id,
        "articulation": {
            "type": "Course",
            "course": receiving_course,
            "sendingArticulation": sending_art,
            "visibleCrossListedCourses": [],
            "attributes": [],
        },
        "receivingAttributes": [],
    }


def _row_series(cell_id, receiving_courses, sending_art):
    """Build an articulation row of type 'Series'."""
    return {
        "templateCellId": cell_id,
        "articulation": {
            "type": "Series",
            "series": {
                "conjunction": "And",
                "name": ", ".join(
                    f"{c['prefix']} {c['courseNumber']}" for c in receiving_courses
                ),
                "courses": receiving_courses,
            },
            "sendingArticulation": sending_art,
            "attributes": [],
        },
        "receivingAttributes": [],
    }


# ---------------------------------------------------------------------------
# Reusable course constants
# ---------------------------------------------------------------------------

UC_ECS_10 = _course(1001, "Introduction to the Profession", "ECS 10", "ECS", 3.0)
UC_ECS_36A = _course(1002, "Programming and Problem Solving I", "ECS 36A", "ECS", 4.0)
UC_MAT_21C = _course(1003, "Calculus", "021C", "MAT", 4.0)
UC_MAT_21D = _course(1004, "Vector Analysis", "021D", "MAT", 4.0)

CC_CIS_1A = _course(2001, "Introduction to Programming", "CIS 1A", "CIS", 4.5)
CC_CIS_1B = _course(2002, "Object-Oriented Programming", "CIS 1B", "CIS", 4.5)
CC_CIS_1C = _course(2003, "Advanced Data Structures", "CIS 1C", "CIS", 4.5)
CC_CIS_22A = _course(2004, "C++ Programming", "CIS 22A", "CIS", 4.5)
CC_MATH_1C = _course(2005, "Calculus III", "1C", "MATH", 5.0)
CC_MATH_1D = _course(2006, "Calculus IV", "1D", "MATH", 5.0)
CC_MATH_1DH = _course(2007, "Calculus IV - HONORS", "1DH", "MATH", 5.0)


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def parser():
    return RequirementParser()


# ---------------------------------------------------------------------------
# TestRequiredLogic
# ---------------------------------------------------------------------------


class TestRequiredLogic:
    """Single CC course -> single UC course."""

    @pytest.fixture
    def row(self):
        return _row_course(
            "cell-001",
            UC_ECS_10,
            _sending([_group([CC_CIS_1A])]),
        )

    def test_logic_type_is_required(self, parser, row):
        result = parser.parse([row])
        assert result[0].logic_type == LogicType.REQUIRED

    def test_receiving_course_populated(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.receiving_courses) == 1
        assert obj.receiving_courses[0].course_number == "ECS 10"

    def test_receiving_course_fields(self, parser, row):
        c = parser.parse([row])[0].receiving_courses[0]
        assert c.course_id == 1001
        assert c.course_title == "Introduction to the Profession"
        assert c.prefix == "ECS"
        assert c.min_units == 3.0

    def test_one_sending_group(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.sending_groups) == 1

    def test_sending_group_has_one_course(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.sending_groups[0].courses) == 1

    def test_sending_course_fields(self, parser, row):
        c = parser.parse([row])[0].sending_groups[0].courses[0]
        assert c.course_number == "CIS 1A"
        assert c.prefix == "CIS"
        assert c.min_units == 4.5

    def test_no_articulation_reason_is_none(self, parser, row):
        assert parser.parse([row])[0].no_articulation_reason is None


# ---------------------------------------------------------------------------
# TestSeriesLogic  (primary complex test from Prompt 4 spec)
# ---------------------------------------------------------------------------


class TestSeriesLogic:
    """
    One UC course satisfied by a sequence of three CC courses (all required).

    This is the exact scenario called out in the Prompt 4 unit-test goal:
      "one UC course vs. a sequence of three CC courses"
    """

    @pytest.fixture
    def row(self):
        return _row_course(
            "cell-002",
            UC_ECS_36A,
            _sending([_group([CC_CIS_1A, CC_CIS_1B, CC_CIS_1C])]),
        )

    def test_logic_type_is_series(self, parser, row):
        result = parser.parse([row])
        assert result[0].logic_type == LogicType.SERIES

    def test_has_three_cc_courses(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.sending_groups[0].courses) == 3

    def test_all_three_courses_in_single_group(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.sending_groups) == 1

    def test_three_course_numbers(self, parser, row):
        courses = parser.parse([row])[0].sending_groups[0].courses
        numbers = [c.course_number for c in courses]
        assert numbers == ["CIS 1A", "CIS 1B", "CIS 1C"]

    def test_receiving_course_is_ecs_36a(self, parser, row):
        obj = parser.parse([row])[0]
        assert obj.receiving_courses[0].course_number == "ECS 36A"

    def test_no_articulation_reason_is_none(self, parser, row):
        assert parser.parse([row])[0].no_articulation_reason is None


# ---------------------------------------------------------------------------
# TestOrLogic
# ---------------------------------------------------------------------------


class TestOrLogic:
    """Two CC course groups — student chooses one."""

    @pytest.fixture
    def row(self):
        conj = [{"groupConjunction": "Or",
                 "sendingCourseGroupBeginPosition": 0,
                 "sendingCourseGroupEndPosition": 1}]
        return _row_course(
            "cell-003",
            UC_ECS_10,
            _sending(
                [_group([CC_CIS_1A]), _group([CC_CIS_22A])],
                conjunctions=conj,
            ),
        )

    def test_logic_type_is_or(self, parser, row):
        assert parser.parse([row])[0].logic_type == LogicType.OR

    def test_two_sending_groups(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.sending_groups) == 2

    def test_first_group_course(self, parser, row):
        obj = parser.parse([row])[0]
        assert obj.sending_groups[0].courses[0].course_number == "CIS 1A"

    def test_second_group_course(self, parser, row):
        obj = parser.parse([row])[0]
        assert obj.sending_groups[1].courses[0].course_number == "CIS 22A"


# ---------------------------------------------------------------------------
# TestOrWithSeriesGroups
# ---------------------------------------------------------------------------


class TestOrWithSeriesGroups:
    """Multiple groups, each group is a 2-course AND-series (matches real live data)."""

    @pytest.fixture
    def row(self):
        conj = [{"groupConjunction": "Or",
                 "sendingCourseGroupBeginPosition": 0,
                 "sendingCourseGroupEndPosition": 1}]
        return _row_series(
            "cell-004",
            [UC_MAT_21C, UC_MAT_21D],
            _sending(
                [
                    _group([CC_MATH_1C, CC_MATH_1D]),
                    _group([CC_MATH_1C, CC_MATH_1DH]),
                ],
                conjunctions=conj,
            ),
        )

    def test_logic_type_is_or(self, parser, row):
        assert parser.parse([row])[0].logic_type == LogicType.OR

    def test_two_receiving_courses(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.receiving_courses) == 2

    def test_receiving_course_numbers(self, parser, row):
        obj = parser.parse([row])[0]
        numbers = [c.course_number for c in obj.receiving_courses]
        assert numbers == ["021C", "021D"]

    def test_two_sending_groups(self, parser, row):
        assert len(parser.parse([row])[0].sending_groups) == 2

    def test_each_group_has_two_courses(self, parser, row):
        obj = parser.parse([row])[0]
        assert all(len(g.courses) == 2 for g in obj.sending_groups)

    def test_first_group_courses(self, parser, row):
        obj = parser.parse([row])[0]
        assert [c.course_number for c in obj.sending_groups[0].courses] == ["1C", "1D"]

    def test_second_group_courses(self, parser, row):
        obj = parser.parse([row])[0]
        assert [c.course_number for c in obj.sending_groups[1].courses] == ["1C", "1DH"]


# ---------------------------------------------------------------------------
# TestNoArticulation
# ---------------------------------------------------------------------------


class TestNoArticulation:
    """noArticulationReason is set — no CC equivalent exists."""

    @pytest.fixture
    def row(self):
        return _row_course(
            "cell-005",
            UC_ECS_10,
            _sending([], no_art_reason="No Course Articulated"),
        )

    def test_logic_type_is_no_articulation(self, parser, row):
        assert parser.parse([row])[0].logic_type == LogicType.NO_ARTICULATION

    def test_sending_groups_empty(self, parser, row):
        assert parser.parse([row])[0].sending_groups == []

    def test_reason_preserved(self, parser, row):
        assert parser.parse([row])[0].no_articulation_reason == "No Course Articulated"

    def test_receiving_course_still_populated(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.receiving_courses) == 1
        assert obj.receiving_courses[0].course_number == "ECS 10"


# ---------------------------------------------------------------------------
# TestSeriesUcType
# ---------------------------------------------------------------------------


class TestSeriesUcType:
    """articulation.type == 'Series' — multiple UC courses grouped together."""

    @pytest.fixture
    def row(self):
        return _row_series(
            "cell-006",
            [UC_MAT_21C, UC_MAT_21D],
            _sending([_group([CC_MATH_1C, CC_MATH_1D])]),
        )

    def test_two_receiving_courses(self, parser, row):
        obj = parser.parse([row])[0]
        assert len(obj.receiving_courses) == 2

    def test_receiving_course_ids(self, parser, row):
        obj = parser.parse([row])[0]
        ids = [c.course_id for c in obj.receiving_courses]
        assert ids == [1003, 1004]

    def test_logic_type_is_series(self, parser, row):
        # Single group with 2 CC courses -> SERIES
        assert parser.parse([row])[0].logic_type == LogicType.SERIES


# ---------------------------------------------------------------------------
# TestMultipleRows
# ---------------------------------------------------------------------------


class TestMultipleRows:
    """parse() handles a mixed list with the correct count and types."""

    @pytest.fixture
    def rows(self):
        return [
            _row_course("c1", UC_ECS_10, _sending([_group([CC_CIS_1A])])),
            _row_course("c2", UC_ECS_36A, _sending([_group([CC_CIS_1A, CC_CIS_1B, CC_CIS_1C])])),
            _row_course("c3", UC_ECS_10, _sending([], no_art_reason="No Course Articulated")),
            _row_course("c4", UC_ECS_10, _sending([_group([CC_CIS_1A]), _group([CC_CIS_22A])])),
        ]

    def test_returns_correct_count(self, parser, rows):
        assert len(parser.parse(rows)) == 4

    def test_all_are_articulation_objects(self, parser, rows):
        assert all(isinstance(o, ArticulationObject) for o in parser.parse(rows))

    def test_logic_types_match(self, parser, rows):
        types = [o.logic_type for o in parser.parse(rows)]
        assert types == [
            LogicType.REQUIRED,
            LogicType.SERIES,
            LogicType.NO_ARTICULATION,
            LogicType.OR,
        ]

    def test_empty_list_returns_empty(self, parser):
        assert parser.parse([]) == []


# ---------------------------------------------------------------------------
# TestEdgeCases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_missing_articulation_key_raises(self, parser):
        with pytest.raises(ParserError, match="'articulation' key"):
            parser.parse([{"templateCellId": "x"}])

    def test_empty_groups_treated_as_no_articulation(self, parser):
        row = _row_course("c1", UC_ECS_10, _sending([]))
        obj = parser.parse([row])[0]
        assert obj.logic_type == LogicType.NO_ARTICULATION

    def test_missing_sending_articulation_treated_as_no_articulation(self, parser):
        row = {
            "templateCellId": "c1",
            "articulation": {"type": "Course", "course": UC_ECS_10},
        }
        obj = parser.parse([row])[0]
        assert obj.logic_type == LogicType.NO_ARTICULATION
        assert obj.sending_groups == []

    def test_unknown_type_returns_empty_receiving(self, parser):
        row = {
            "templateCellId": "c1",
            "articulation": {
                "type": "Unknown",
                "sendingArticulation": _sending([_group([CC_CIS_1A])]),
            },
        }
        obj = parser.parse([row])[0]
        assert obj.receiving_courses == []
        assert obj.logic_type == LogicType.REQUIRED

    def test_course_with_missing_course_key_returns_empty_receiving(self, parser):
        row = {
            "templateCellId": "c1",
            "articulation": {
                "type": "Course",
                "sendingArticulation": _sending([_group([CC_CIS_1A])]),
            },
        }
        obj = parser.parse([row])[0]
        assert obj.receiving_courses == []

    def test_units_coerced_to_float(self, parser):
        course = dict(CC_CIS_1A)
        course["minUnits"] = 4
        course["maxUnits"] = 4
        row = _row_course("c1", UC_ECS_10, _sending([_group([course])]))
        c = parser.parse([row])[0].sending_groups[0].courses[0]
        assert isinstance(c.min_units, float)
        assert c.min_units == 4.0

    def test_whitespace_stripped_from_title(self, parser):
        course = dict(CC_CIS_1A)
        course["courseTitle"] = "  Introduction to Programming  "
        row = _row_course("c1", UC_ECS_10, _sending([_group([course])]))
        c = parser.parse([row])[0].sending_groups[0].courses[0]
        assert c.course_title == "Introduction to Programming"
