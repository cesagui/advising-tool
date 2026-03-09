"""
Unit tests for GroupParser  (group-level templateAssets parsing).

Mock data mirrors the verified live API structure (2026-03-07).
Four articulation rows are split across two RequirementGroups:
  Group A — Following      (rows 0, 1: ECS 10 Required, ECS 36A Series)
  Group B — NFromArea(2)   (rows 2, 3: MAT 021B Or, ECS 20 NoArticulation)
Row 4 (MAT 021C+021D Series-UC) is intentionally left out of both groups
to exercise the orphan-collection path.

Run with:  pytest tests/unit/test_group_parser.py -v
"""

import pytest

from assist_parser import (
    ArticulationGroup,
    GroupParser,
    InstructionType,
    LogicType,
)

# ---------------------------------------------------------------------------
# Shared course dicts (reused in both articulations and templateAssets)
# ---------------------------------------------------------------------------

def _c(pid, title, number, prefix, units=4.0):
    return {
        "courseIdentifierParentId": pid,
        "courseTitle": title,
        "courseNumber": number,
        "prefix": prefix,
        "minUnits": units,
        "maxUnits": units,
    }

UC_ECS_10  = _c(1001, "Introduction to the Profession", "ECS 10",  "ECS", 3.0)
UC_ECS_36A = _c(1002, "Programming & Problem Solving I", "ECS 36A", "ECS", 4.0)
UC_MAT_21B = _c(1003, "Calculus",                        "021B",    "MAT", 4.0)
UC_ECS_20  = _c(1004, "Discrete Mathematics",            "ECS 20",  "ECS", 4.0)
UC_MAT_21C = _c(1005, "Calculus",                        "021C",    "MAT", 4.0)
UC_MAT_21D = _c(1006, "Vector Analysis",                 "021D",    "MAT", 4.0)

CC_CIS_1A  = _c(2001, "Intro to Programming",  "CIS 1A",  "CIS", 4.5)
CC_CIS_1B  = _c(2002, "OOP",                   "CIS 1B",  "CIS", 4.5)
CC_CIS_1C  = _c(2003, "Data Structures",       "CIS 1C",  "CIS", 4.5)
CC_MATH_1B = _c(2005, "Calculus II",           "1B",      "MATH", 5.0)
CC_MATH_1BH= _c(2006, "Calculus II - HONORS",  "1BH",     "MATH", 5.0)
CC_MATH_1C = _c(2007, "Calculus III",          "1C",      "MATH", 5.0)
CC_MATH_1D = _c(2008, "Calculus IV",           "1D",      "MATH", 5.0)

# ---------------------------------------------------------------------------
# Mock articulations (5 rows)
# ---------------------------------------------------------------------------

def _group(courses, conj="And"):
    return {"courseConjunction": conj, "items": courses, "position": 0,
            "type": "CourseGroup", "attributes": []}

def _sa(groups, no_art=None, conjs=None):
    return {"noArticulationReason": no_art, "deniedCourses": [], "items": groups,
            "courseGroupConjunctions": conjs or [], "type": "SendingArticulation",
            "attributes": []}

ARTICULATIONS = [
    # Row 0 — REQUIRED
    {"templateCellId": "c1", "articulation": {
        "type": "Course", "course": UC_ECS_10,
        "sendingArticulation": _sa([_group([CC_CIS_1A])])}},
    # Row 1 — SERIES
    {"templateCellId": "c2", "articulation": {
        "type": "Course", "course": UC_ECS_36A,
        "sendingArticulation": _sa([_group([CC_CIS_1A, CC_CIS_1B, CC_CIS_1C])])}},
    # Row 2 — OR
    {"templateCellId": "c3", "articulation": {
        "type": "Course", "course": UC_MAT_21B,
        "sendingArticulation": _sa([_group([CC_MATH_1B]), _group([CC_MATH_1BH])],
                                   conjs=[{"groupConjunction": "Or"}])}},
    # Row 3 — NO_ARTICULATION
    {"templateCellId": "c4", "articulation": {
        "type": "Course", "course": UC_ECS_20,
        "sendingArticulation": _sa([], no_art="No Course Articulated")}},
    # Row 4 — Series-UC type (orphan — not in any RequirementGroup)
    {"templateCellId": "c5", "articulation": {
        "type": "Series",
        "series": {"conjunction": "And", "name": "MAT 021C, MAT 021D",
                   "courses": [UC_MAT_21C, UC_MAT_21D]},
        "sendingArticulation": _sa([_group([CC_MATH_1C, CC_MATH_1D])])}},
]

# ---------------------------------------------------------------------------
# Helper to build a templateAsset cell
# ---------------------------------------------------------------------------

def _course_cell(course_dict):
    return {"type": "Course", "course": course_dict, "id": "x", "position": 0,
            "attributes": [], "visibleCrossListedCourses": [], "requisites": [],
            "courseAttributes": []}

def _series_cell(courses_list):
    return {"type": "Series",
            "series": {"courses": courses_list, "conjunction": "And", "name": ""},
            "id": "x", "position": 0, "attributes": []}

def _req_group(group_id, position, instruction_dict, cells_list):
    """Build a RequirementGroup asset with one section and one row per cell."""
    rows = [{"position": i, "cells": [c], "attributes": []}
            for i, c in enumerate(cells_list)]
    return {
        "type": "RequirementGroup",
        "groupId": group_id,
        "position": position,
        "hideSectionLetters": False,
        "instruction": instruction_dict,
        "sections": [{"type": "Section", "position": 0, "rows": rows,
                       "advisements": [], "attributes": []}],
        "showConjunctionBetweenSections": False,
        "advisements": [],
        "attributes": [],
        "academicYearId": 0,
        "institutionParentId": 0,
    }

# ---------------------------------------------------------------------------
# Mock templateAssets
# ---------------------------------------------------------------------------

TEMPLATE_ASSETS = [
    # Group A — Following: ECS 10, ECS 36A
    _req_group("group-a", position=0,
               instruction_dict={"type": "Following", "id": "i-a",
                                  "selectionType": "Complete"},
               cells_list=[_course_cell(UC_ECS_10),
                            _course_cell(UC_ECS_36A)]),
    # Group B — NFromArea(2): MAT 021B, ECS 20
    _req_group("group-b", position=1,
               instruction_dict={"type": "NFromArea", "amount": 2.0,
                                  "amountQuantifier": "None",
                                  "amountUnitType": "Course",
                                  "id": "i-b", "selectionType": "Complete"},
               cells_list=[_course_cell(UC_MAT_21B),
                            _course_cell(UC_ECS_20)]),
    # Non-group assets (should be ignored)
    {"type": "RequirementTitle", "content": "MATHEMATICS", "groupId": "t-1",
     "position": 2, "area": "Requirements"},
]


# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------


@pytest.fixture
def groups():
    return GroupParser().parse(ARTICULATIONS, TEMPLATE_ASSETS)


# ---------------------------------------------------------------------------
# TestGroupCount
# ---------------------------------------------------------------------------


class TestGroupCount:
    def test_returns_three_groups(self, groups):
        # Group A, Group B, plus orphan group for row 4
        assert len(groups) == 3

    def test_all_are_articulation_groups(self, groups):
        assert all(isinstance(g, ArticulationGroup) for g in groups)

    def test_all_five_rows_accounted_for(self, groups):
        total = sum(len(g.rows) for g in groups)
        assert total == 5


# ---------------------------------------------------------------------------
# TestFollowingGroup  (Group A)
# ---------------------------------------------------------------------------


class TestFollowingGroup:
    @pytest.fixture
    def group(self, groups):
        return groups[0]

    def test_instruction_type_is_following(self, group):
        assert group.instruction.type == InstructionType.FOLLOWING

    def test_amount_is_none(self, group):
        assert group.instruction.amount is None

    def test_group_id(self, group):
        assert group.group_id == "group-a"

    def test_has_two_rows(self, group):
        assert len(group.rows) == 2

    def test_first_row_is_required(self, group):
        assert group.rows[0].logic_type == LogicType.REQUIRED

    def test_second_row_is_series(self, group):
        assert group.rows[1].logic_type == LogicType.SERIES

    def test_first_row_receiving_course(self, group):
        assert group.rows[0].receiving_courses[0].course_number == "ECS 10"

    def test_second_row_receiving_course(self, group):
        assert group.rows[1].receiving_courses[0].course_number == "ECS 36A"


# ---------------------------------------------------------------------------
# TestNFromAreaGroup  (Group B)
# ---------------------------------------------------------------------------


class TestNFromAreaGroup:
    @pytest.fixture
    def group(self, groups):
        return groups[1]

    def test_instruction_type_is_n_from_area(self, group):
        assert group.instruction.type == InstructionType.N_FROM_AREA

    def test_amount_is_two(self, group):
        assert group.instruction.amount == 2

    def test_amount_unit(self, group):
        assert group.instruction.amount_unit == "Course"

    def test_group_id(self, group):
        assert group.group_id == "group-b"

    def test_has_two_rows(self, group):
        assert len(group.rows) == 2

    def test_first_row_is_or(self, group):
        assert group.rows[0].logic_type == LogicType.OR

    def test_second_row_is_no_articulation(self, group):
        assert group.rows[1].logic_type == LogicType.NO_ARTICULATION

    def test_second_row_has_reason(self, group):
        assert group.rows[1].no_articulation_reason == "No Course Articulated"


# ---------------------------------------------------------------------------
# TestOrphanGroup
# ---------------------------------------------------------------------------


class TestOrphanGroup:
    @pytest.fixture
    def group(self, groups):
        return groups[2]

    def test_instruction_is_following(self, group):
        assert group.instruction.type == InstructionType.FOLLOWING

    def test_group_id_is_empty(self, group):
        assert group.group_id == ""

    def test_has_one_row(self, group):
        assert len(group.rows) == 1

    def test_orphan_row_is_series_uc_type(self, group):
        assert len(group.rows[0].receiving_courses) == 2

    def test_orphan_receiving_courses(self, group):
        numbers = [c.course_number for c in group.rows[0].receiving_courses]
        assert numbers == ["021C", "021D"]


# ---------------------------------------------------------------------------
# TestSeriesCellLinking
# ---------------------------------------------------------------------------


class TestSeriesCellLinking:
    """A RequirementGroup cell of type Series links via courses[0].parentId."""

    def test_series_cell_links_to_correct_object(self):
        arts = [
            {"templateCellId": "c1", "articulation": {
                "type": "Series",
                "series": {"conjunction": "And", "name": "",
                           "courses": [UC_MAT_21C, UC_MAT_21D]},
                "sendingArticulation": _sa([_group([CC_MATH_1C, CC_MATH_1D])])}},
        ]
        assets = [
            _req_group("g1", 0,
                       {"type": "Following", "id": "i1", "selectionType": "Complete"},
                       [_series_cell([UC_MAT_21C, UC_MAT_21D])]),
        ]
        groups = GroupParser().parse(arts, assets)
        assert len(groups) == 1
        assert len(groups[0].rows) == 1
        assert groups[0].rows[0].receiving_courses[0].course_number == "021C"


# ---------------------------------------------------------------------------
# TestEdgeCases
# ---------------------------------------------------------------------------


class TestEdgeCases:
    def test_empty_articulations_returns_empty_groups(self):
        groups = GroupParser().parse([], TEMPLATE_ASSETS)
        # Groups exist but all rows lists are empty
        assert all(len(g.rows) == 0 for g in groups)

    def test_empty_template_assets_all_orphans(self):
        groups = GroupParser().parse(ARTICULATIONS, [])
        assert len(groups) == 1
        assert groups[0].instruction.type == InstructionType.FOLLOWING
        assert len(groups[0].rows) == 5

    def test_non_requirement_group_assets_ignored(self):
        assets = [
            {"type": "RequirementTitle", "content": "MATH",
             "groupId": "t1", "position": 0},
            {"type": "GeneralText", "content": "foo", "position": 1},
        ]
        groups = GroupParser().parse(ARTICULATIONS, assets)
        # All rows become orphans
        assert len(groups) == 1
        assert len(groups[0].rows) == 5

    def test_cell_with_unknown_pid_skipped(self):
        unknown_course = _c(9999, "Unknown", "UNK 1", "UNK")
        assets = [
            _req_group("g1", 0,
                       {"type": "Following", "id": "i", "selectionType": "Complete"},
                       [_course_cell(unknown_course)]),
        ]
        groups = GroupParser().parse(ARTICULATIONS, assets)
        # Group has 0 rows (unknown PID), orphan group gets all 5
        assert groups[0].rows == []
        assert len(groups[1].rows) == 5

    def test_position_ordering_respected(self):
        # Group at position=1 before group at position=0 in input list
        assets = [
            _req_group("g-second", position=1,
                       instruction_dict={"type": "NFromArea", "amount": 1.0,
                                          "amountUnitType": "Course", "id": "i2",
                                          "selectionType": "Complete"},
                       cells_list=[_course_cell(UC_MAT_21B)]),
            _req_group("g-first", position=0,
                       instruction_dict={"type": "Following", "id": "i1",
                                          "selectionType": "Complete"},
                       cells_list=[_course_cell(UC_ECS_10)]),
        ]
        groups = GroupParser().parse(ARTICULATIONS, assets)
        assert groups[0].group_id == "g-first"
        assert groups[1].group_id == "g-second"
