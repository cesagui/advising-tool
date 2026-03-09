"""
Logic Engine for the ASSIST.org articulation data  (Prompt 4 of 5).

Consumes the ``articulations`` list from ``FetchedArtifact.result`` and
returns a list of :class:`ArticulationObject` — one per articulation row.

Verified API structure (2026-03-07, De Anza → UC Davis CS B.S.):

  Each row in ``result["articulations"]``:
    {
      "templateCellId": "<uuid>",
      "articulation": {
        "type": "Course" | "Series",

        # type="Course" — single receiving course
        "course": {
          "courseIdentifierParentId": <int>,
          "courseTitle": <str>,
          "courseNumber": <str>,
          "prefix": <str>,
          "minUnits": <float>,
          "maxUnits": <float>,
          ...
        },

        # type="Series" — multiple receiving courses required together
        "series": {
          "conjunction": "And",
          "name": "MAT 021C, MAT 021D",
          "courses": [<course_dict>, ...]
        },

        "sendingArticulation": {
          "noArticulationReason": null | <str>,
          "items": [          # list of CC CourseGroups
            {
              "courseConjunction": "And" | "Or",
              "items": [<course_dict>, ...],   # CC courses in this group
              "position": <int>,
              "type": "CourseGroup"
            },
            ...
          ],
          "courseGroupConjunctions": [   # conjunctions BETWEEN groups
            {
              "groupConjunction": "Or" | "And",
              "sendingCourseGroupBeginPosition": <int>,
              "sendingCourseGroupEndPosition": <int>,
              ...
            },
            ...
          ],
          ...
        }
      }
    }

Logic-type rules (determined from the sending side):
  - noArticulationReason is not None, or no groups   -> NO_ARTICULATION
  - 1 group, 1 course                                -> REQUIRED
  - 1 group, 2+ courses                              -> SERIES
  - 2+ groups                                        -> OR
    (each group is internally an AND-series if it has 2+ courses)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


# ---------------------------------------------------------------------------
# Enums & data classes
# ---------------------------------------------------------------------------


class LogicType(str, Enum):
    """Describes the sending-side articulation structure for one UC requirement."""
    REQUIRED = "Required"           # one CC course satisfies the UC requirement
    SERIES = "Series"               # all CC courses in one group required together
    OR = "Or"                       # student picks one group from multiple options
    NO_ARTICULATION = "NoArticulation"  # no CC equivalent exists


@dataclass
class CourseInfo:
    """Minimal course record extracted from either the sending or receiving side."""
    course_id: int          # courseIdentifierParentId
    course_title: str
    course_number: str      # e.g. "1B" or "021B"
    prefix: str             # e.g. "MATH" or "MAT"
    min_units: float
    max_units: float


@dataclass
class CourseGroup:
    """
    One option for satisfying a UC requirement from the sending (CC) side.

    If ``courses`` contains more than one entry, all of them are required
    together (And/Series relationship within the group).  Multiple
    :class:`CourseGroup` objects under one :class:`ArticulationObject` are
    related by :attr:`ArticulationObject.logic_type` ``== OR``.
    """
    courses: list[CourseInfo] = field(default_factory=list)


@dataclass
class ArticulationObject:
    """
    Parsed representation of one articulation row.

    ``receiving_courses`` contains:
      * exactly one entry when ``articulation.type == "Course"``
      * two or more entries when ``articulation.type == "Series"``
        (those UC courses are satisfied *together* by the CC equivalent)

    ``sending_groups`` are the CC-side options.  The relationship *between*
    groups is described by ``logic_type``.  Within a single group, all
    courses are required (And/Series).

    Typical combinations
    --------------------
    REQUIRED        -- 1 group, 1 CC course
    SERIES          -- 1 group, 2+ CC courses (all required in sequence)
    OR              -- 2+ groups (student picks one; each group may itself
                      be a series of CC courses)
    NO_ARTICULATION -- no CC equivalent; ``sending_groups`` is empty
    """
    receiving_courses: list[CourseInfo]
    sending_groups: list[CourseGroup]
    logic_type: LogicType
    no_articulation_reason: Optional[str] = None


# ---------------------------------------------------------------------------
# Exception
# ---------------------------------------------------------------------------


class ParserError(ValueError):
    """Raised when an articulation row is structurally invalid."""


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


class RequirementParser:
    """
    Parse the ``articulations`` list from a :class:`~assist_fetcher.FetchedArtifact`
    into a flat list of :class:`ArticulationObject`.

    Usage::

        from assist_parser import RequirementParser

        parser = RequirementParser()
        objects = parser.parse(artifact.result["articulations"])
    """

    def parse(self, articulations: list[dict]) -> list[ArticulationObject]:
        """
        Parse every row in *articulations* and return one
        :class:`ArticulationObject` per row.

        Args:
            articulations: The ``result["articulations"]`` list from
                :class:`~assist_fetcher.FetchedArtifact`.

        Returns:
            List of :class:`ArticulationObject`, same length as input.

        Raises:
            ParserError: A row is missing required structural fields.
        """
        return [self._parse_row(row) for row in articulations]

    # ------------------------------------------------------------------
    # Row-level parsing
    # ------------------------------------------------------------------

    def _parse_row(self, row: dict) -> ArticulationObject:
        try:
            art = row["articulation"]
        except KeyError:
            raise ParserError(
                f"Articulation row is missing 'articulation' key: {row!r}"
            )

        art_type = art.get("type", "")
        sa = art.get("sendingArticulation") or {}
        no_art_reason: Optional[str] = sa.get("noArticulationReason") or None

        receiving = self._parse_receiving(art, art_type)
        groups = [self._parse_group(g) for g in sa.get("items") or []]
        logic = self._determine_logic(groups, no_art_reason)

        return ArticulationObject(
            receiving_courses=receiving,
            sending_groups=groups,
            logic_type=logic,
            no_articulation_reason=no_art_reason,
        )

    # ------------------------------------------------------------------
    # Receiving-side helpers
    # ------------------------------------------------------------------

    def _parse_receiving(self, art: dict, art_type: str) -> list[CourseInfo]:
        """Extract receiving (UC) courses from an articulation object."""
        if art_type == "Course":
            course_dict = art.get("course")
            if course_dict:
                return [self._parse_course(course_dict)]
            return []

        if art_type == "Series":
            series = art.get("series") or {}
            return [self._parse_course(c) for c in series.get("courses") or []]

        return []

    # ------------------------------------------------------------------
    # Sending-side helpers
    # ------------------------------------------------------------------

    def _parse_group(self, group: dict) -> CourseGroup:
        """Parse one sending CourseGroup dict into a :class:`CourseGroup`."""
        raw_items = group.get("items") or []
        return CourseGroup(courses=[self._parse_course(c) for c in raw_items])

    # ------------------------------------------------------------------
    # Shared course helper
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_course(c: dict) -> CourseInfo:
        """Extract :class:`CourseInfo` from any course dict (sending or receiving)."""
        return CourseInfo(
            course_id=c.get("courseIdentifierParentId") or 0,
            course_title=(c.get("courseTitle") or "").strip(),
            course_number=(c.get("courseNumber") or "").strip(),
            prefix=(c.get("prefix") or "").strip(),
            min_units=float(c.get("minUnits") or 0.0),
            max_units=float(c.get("maxUnits") or 0.0),
        )

    # ------------------------------------------------------------------
    # Logic-type determination
    # ------------------------------------------------------------------

    @staticmethod
    def _determine_logic(
        groups: list[CourseGroup],
        no_art_reason: Optional[str],
    ) -> LogicType:
        if no_art_reason or not groups:
            return LogicType.NO_ARTICULATION
        if len(groups) > 1:
            return LogicType.OR
        if len(groups[0].courses) > 1:
            return LogicType.SERIES
        return LogicType.REQUIRED
