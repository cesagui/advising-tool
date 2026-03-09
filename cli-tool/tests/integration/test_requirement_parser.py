"""
Integration tests for RequirementParser against live ASSIST.org data.

Uses the same CS B.S. (De Anza -> UC Davis, 2025-2026) artifact verified
throughout the pipeline.  A single module-scoped fixture fetches the artifact
once; all tests share the cached parsed result.

Run explicitly:
    pytest tests/integration/test_requirement_parser.py -v

Skip in offline / CI environments:
    pytest -m "not integration"

Known counts for CS B.S. (verified 2026-03-07):
  Total articulation rows : 20
  type="Course"           : 18
  type="Series"           : 2
"""

import pytest

from assist_fetcher import DataFetcher
from assist_parser import ArticulationObject, LogicType, RequirementParser

pytestmark = pytest.mark.integration

CS_BS_KEY = "76/113/to/89/Major/37adebfb-6deb-4e42-34ac-08ddb349963e"


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def parsed_objects() -> list[ArticulationObject]:
    """Fetch once, parse once; reused by every test in this module."""
    artifact = DataFetcher().fetch(CS_BS_KEY)
    return RequirementParser().parse(artifact.result["articulations"])


# ---------------------------------------------------------------------------
# Schema / count checks
# ---------------------------------------------------------------------------


class TestSchema:
    def test_returns_list(self, parsed_objects):
        assert isinstance(parsed_objects, list)

    def test_count_matches_raw_articulations(self, parsed_objects):
        assert len(parsed_objects) == 20

    def test_all_are_articulation_objects(self, parsed_objects):
        assert all(isinstance(o, ArticulationObject) for o in parsed_objects)

    def test_every_object_has_valid_logic_type(self, parsed_objects):
        valid = set(LogicType)
        assert all(o.logic_type in valid for o in parsed_objects)

    def test_every_object_has_receiving_courses_list(self, parsed_objects):
        assert all(isinstance(o.receiving_courses, list) for o in parsed_objects)

    def test_every_object_has_sending_groups_list(self, parsed_objects):
        assert all(isinstance(o.sending_groups, list) for o in parsed_objects)


# ---------------------------------------------------------------------------
# Logic-type distribution
# ---------------------------------------------------------------------------


class TestLogicTypeDistribution:
    def test_at_least_one_required(self, parsed_objects):
        assert any(o.logic_type == LogicType.REQUIRED for o in parsed_objects)

    def test_at_least_one_or(self, parsed_objects):
        assert any(o.logic_type == LogicType.OR for o in parsed_objects)

    def test_no_articulation_objects_account_for_none_sending(self, parsed_objects):
        no_art = [o for o in parsed_objects if o.logic_type == LogicType.NO_ARTICULATION]
        # Each no-articulation object must have an empty sending_groups list
        assert all(o.sending_groups == [] for o in no_art)

    def test_required_objects_have_exactly_one_group_and_one_course(self, parsed_objects):
        required = [o for o in parsed_objects if o.logic_type == LogicType.REQUIRED]
        assert all(len(o.sending_groups) == 1 for o in required)
        assert all(len(o.sending_groups[0].courses) == 1 for o in required)

    def test_or_objects_have_multiple_groups(self, parsed_objects):
        or_objects = [o for o in parsed_objects if o.logic_type == LogicType.OR]
        assert all(len(o.sending_groups) > 1 for o in or_objects)


# ---------------------------------------------------------------------------
# Receiving-course checks
# ---------------------------------------------------------------------------


class TestReceivingCourses:
    def test_course_type_rows_have_one_receiving_course(self, parsed_objects):
        # For type="Course" rows, receiving_courses always has exactly 1 entry
        # (We can infer Course type from having exactly 1 receiving course and
        # no_articulation_reason is None, or by checking count distribution.)
        single_receiving = [
            o for o in parsed_objects
            if len(o.receiving_courses) == 1
        ]
        assert len(single_receiving) >= 18  # 18 Course-type rows verified

    def test_series_type_rows_have_multiple_receiving_courses(self, parsed_objects):
        multi_receiving = [
            o for o in parsed_objects
            if len(o.receiving_courses) > 1
        ]
        assert len(multi_receiving) == 2  # 2 Series-type rows verified

    def test_series_rows_have_two_receiving_courses_each(self, parsed_objects):
        multi = [o for o in parsed_objects if len(o.receiving_courses) > 1]
        assert all(len(o.receiving_courses) == 2 for o in multi)

    def test_known_series_row_contains_mat_021c_and_021d(self, parsed_objects):
        series_rows = [o for o in parsed_objects if len(o.receiving_courses) == 2]
        numbers = {
            frozenset(c.course_number for c in o.receiving_courses)
            for o in series_rows
        }
        assert frozenset({"021C", "021D"}) in numbers

    def test_all_receiving_courses_have_nonempty_title(self, parsed_objects):
        for o in parsed_objects:
            for c in o.receiving_courses:
                assert c.course_title, f"Empty title for {c}"

    def test_all_receiving_courses_have_positive_units(self, parsed_objects):
        for o in parsed_objects:
            for c in o.receiving_courses:
                assert c.min_units > 0, f"Non-positive units for {c}"


# ---------------------------------------------------------------------------
# Sending-course checks
# ---------------------------------------------------------------------------


class TestSendingCourses:
    def test_all_sending_courses_have_nonempty_prefix(self, parsed_objects):
        for o in parsed_objects:
            for g in o.sending_groups:
                for c in g.courses:
                    assert c.prefix, f"Empty prefix for {c}"

    def test_all_sending_courses_have_positive_units(self, parsed_objects):
        for o in parsed_objects:
            for g in o.sending_groups:
                for c in g.courses:
                    assert c.min_units > 0, f"Non-positive units for {c}"

    def test_series_logic_group_has_multiple_courses(self, parsed_objects):
        series_objs = [o for o in parsed_objects if o.logic_type == LogicType.SERIES]
        assert all(len(o.sending_groups[0].courses) > 1 for o in series_objs)
