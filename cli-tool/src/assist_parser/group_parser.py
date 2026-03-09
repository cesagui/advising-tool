"""
Group Parser for the ASSIST.org templateAssets layer.

While RequirementParser works row-by-row through the ``articulations`` list,
GroupParser reads the parallel ``templateAssets`` list to discover the
higher-level selection rules that span multiple articulation rows:

  instruction.type = "Following"   -> complete ALL listed courses
  instruction.type = "NFromArea"   -> choose N of the listed courses
                    (instruction.amount = N)

The two lists are linked via courseIdentifierParentId:

  templateAssets[i].sections[j].rows[k].cells[l].course.courseIdentifierParentId
                    matches
  articulations[m].articulation.course.courseIdentifierParentId

Verified live structure (2026-03-07, De Anza -> UC Davis CS B.S.):
  4 RequirementGroups in templateAssets:
    - Following      (3 rows)  — MATHEMATICS block
    - NFromArea(3)  (11 rows)  — BIS/CHE/PHY "choose 3" block
    - Following      (5 rows)  — ECS/MAT required courses
    - NFromArea(1)   (3 rows)  — single-choice elective block
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional

from assist_parser.requirement_parser import ArticulationObject, RequirementParser


# ---------------------------------------------------------------------------
# Types
# ---------------------------------------------------------------------------


class InstructionType(str, Enum):
    """Selection rule applied to all courses within one RequirementGroup."""
    FOLLOWING = "Following"     # complete every course in the group
    N_FROM_AREA = "NFromArea"   # complete exactly N courses from the group


@dataclass
class GroupInstruction:
    """Parsed selection rule from a RequirementGroup's ``instruction`` field."""
    type: InstructionType
    amount: Optional[int]       # N for NFromArea; None for Following
    amount_unit: str = "Course"


@dataclass
class ArticulationGroup:
    """
    One RequirementGroup from ``templateAssets``, with its selection rule and
    the corresponding :class:`~assist_parser.ArticulationObject` rows.

    ``instruction.type == FOLLOWING``
        The student must complete every row in ``rows``.

    ``instruction.type == N_FROM_AREA``
        The student must complete exactly ``instruction.amount`` rows from
        ``rows`` (their choice).

    Rows not associated with any RequirementGroup in ``templateAssets`` are
    collected into a trailing ``FOLLOWING`` group with ``group_id == ""``.
    """
    instruction: GroupInstruction
    rows: list[ArticulationObject] = field(default_factory=list)
    group_id: str = ""


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


class GroupParser:
    """
    Parse ``articulations`` and ``templateAssets`` together into a list of
    :class:`ArticulationGroup` objects.

    Usage::

        from assist_parser import GroupParser

        groups = GroupParser().parse(
            artifact.result["articulations"],
            artifact.result["templateAssets"],
        )
        for group in groups:
            print(group.instruction, len(group.rows), "rows")
    """

    def parse(
        self,
        articulations: list[dict],
        template_assets: list[dict],
    ) -> list[ArticulationGroup]:
        """
        Parse *articulations* and *template_assets* into grouped output.

        Args:
            articulations:   ``result["articulations"]`` from
                             :class:`~assist_fetcher.FetchedArtifact`.
            template_assets: ``result["templateAssets"]`` from the same
                             artifact.

        Returns:
            List of :class:`ArticulationGroup`, one per ``RequirementGroup``
            found in *template_assets*, in position order.  Any articulation
            rows not referenced by any group are appended in a trailing
            ``FOLLOWING`` group.
        """
        # Step 1 — parse individual articulation rows
        art_objects = RequirementParser().parse(articulations)

        # Step 2 — index by courseIdentifierParentId for O(1) lookup
        pid_index: dict[int, ArticulationObject] = {}
        for obj in art_objects:
            for course in obj.receiving_courses:
                pid_index[course.course_id] = obj

        # Step 3 — walk RequirementGroup assets in position order
        groups: list[ArticulationGroup] = []
        assigned_ids: set[int] = set()   # tracks which objects have been placed

        for asset in sorted(template_assets, key=lambda a: a.get("position", 0)):
            if asset.get("type") != "RequirementGroup":
                continue

            instruction = self._parse_instruction(asset.get("instruction") or {})
            rows = self._collect_rows(asset, pid_index, assigned_ids)

            groups.append(ArticulationGroup(
                instruction=instruction,
                rows=rows,
                group_id=asset.get("groupId", ""),
            ))

        # Step 4 — collect orphans (rows not referenced by any RequirementGroup)
        orphans = [obj for obj in art_objects if id(obj) not in assigned_ids]
        if orphans:
            groups.append(ArticulationGroup(
                instruction=GroupInstruction(
                    type=InstructionType.FOLLOWING,
                    amount=None,
                    amount_unit="Course",
                ),
                rows=orphans,
                group_id="",
            ))

        return groups

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_instruction(raw: dict) -> GroupInstruction:
        """Extract :class:`GroupInstruction` from a raw instruction dict."""
        raw_type = raw.get("type", "Following")
        try:
            inst_type = InstructionType(raw_type)
        except ValueError:
            inst_type = InstructionType.FOLLOWING

        amount: Optional[int] = None
        if inst_type == InstructionType.N_FROM_AREA:
            raw_amount = raw.get("amount", 0)
            amount = int(raw_amount) if raw_amount else None

        amount_unit = raw.get("amountUnitType", "Course")
        return GroupInstruction(type=inst_type, amount=amount, amount_unit=amount_unit)

    def _collect_rows(
        self,
        asset: dict,
        pid_index: dict[int, ArticulationObject],
        assigned_ids: set[int],
    ) -> list[ArticulationObject]:
        """
        Walk the cells of *asset* and return the matching
        :class:`ArticulationObject` for each, de-duplicated.
        """
        rows: list[ArticulationObject] = []
        seen: set[int] = set()

        for section in asset.get("sections") or []:
            for row in section.get("rows") or []:
                for cell in row.get("cells") or []:
                    obj = self._cell_to_obj(cell, pid_index)
                    if obj is not None and id(obj) not in seen:
                        rows.append(obj)
                        seen.add(id(obj))
                        assigned_ids.add(id(obj))

        return rows

    @staticmethod
    def _cell_to_obj(
        cell: dict,
        pid_index: dict[int, ArticulationObject],
    ) -> Optional[ArticulationObject]:
        """Resolve a templateAsset cell to its :class:`ArticulationObject`."""
        if "course" in cell:
            pid = cell["course"].get("courseIdentifierParentId", 0)
            return pid_index.get(pid)

        if "series" in cell:
            # Series cell: use the first course's parentId as the lookup key.
            # All courses in the series belong to the same ArticulationObject.
            courses = cell["series"].get("courses") or []
            if courses:
                pid = courses[0].get("courseIdentifierParentId", 0)
                return pid_index.get(pid)

        return None
