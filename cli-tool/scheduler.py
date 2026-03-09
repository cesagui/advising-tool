"""
ASSIST.org Course Scheduler CLI.

Given a target university, community college, and major, produces a flat
ordered list of CC courses to take to fulfill the articulation agreement.

Usage
-----
    python scheduler.py \\
        --cc         "De Anza College" \\
        --university "University of California, Davis" \\
        --major      "Computer Science B.S." \\
        [--year      "2025-2026"] \\
        [--honors]

Selection rules
---------------
- FOLLOWING groups: every row is required.
- NFromArea groups: the N rows with the fewest total CC units are selected.
- For OR rows (multiple sending options): the option with the fewest total
  CC units is preferred.  Unless --honors is given, honors options are
  skipped in favour of a non-honors option when one exists.
- Honors detection: course number ends with 'H' (case-insensitive), OR
  the word "Honors" appears in the course title.
- Courses are sorted by (prefix, numeric part, letter suffix) so that
  e.g. CHEM 1A appears before CHEM 1B.
- Courses with no CC equivalent appear in the list with a "[No CC
  Equivalent]" note.  When any such course exists, the header carries:
      note: missing CC equivalents at current institution
"""

from __future__ import annotations

import argparse
import os
import re
import sys
from dataclasses import dataclass
from datetime import date
from typing import Optional

# Allow running directly (python scheduler.py) without a prior `pip install -e .`
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "src"))

from assist_parser import (
    ArticulationGroup,
    ArticulationObject,
    CourseGroup,
    CourseInfo,
    InstructionType,
    LogicType,
)
from assist_scraper import AssistScraper


# ---------------------------------------------------------------------------
# Data structure
# ---------------------------------------------------------------------------


@dataclass
class ScheduledCourse:
    prefix: str
    course_number: str
    course_title: str
    min_units: float
    is_honors: bool
    no_articulation: bool = False
    no_articulation_reason: str = ""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _is_honors_course(course: CourseInfo) -> bool:
    """Return True if *course* is an honors section."""
    return (
        course.course_number.strip().upper().endswith("H")
        or "honors" in course.course_title.lower()
    )


def _is_honors_group(group: CourseGroup) -> bool:
    return any(_is_honors_course(c) for c in group.courses)


def _group_units(group: CourseGroup) -> float:
    return sum(c.min_units for c in group.courses)


def _best_option(
    obj: ArticulationObject,
    allow_honors: bool,
) -> Optional[CourseGroup]:
    """
    Return the best sending CourseGroup for *obj*, or None if no articulation.

    Priority:
    1. If *allow_honors* is False, prefer non-honors groups.
    2. Among eligible groups, pick the one with the fewest total CC units.
    3. If every group is an honors group (and *allow_honors* is False), fall
       back to the fewest-unit honors group — no other choice exists.
    """
    if obj.logic_type == LogicType.NO_ARTICULATION or not obj.sending_groups:
        return None

    non_honors = [g for g in obj.sending_groups if not _is_honors_group(g)]
    candidates = non_honors if (non_honors and not allow_honors) else obj.sending_groups
    return min(candidates, key=_group_units)


def _courses_from_group(group: CourseGroup, allow_honors: bool) -> list[CourseInfo]:
    """
    Return the courses to schedule from *group*.

    The ASSIST API sometimes places both a course and its honors variant
    inside the same ``CourseGroup`` using an implicit OR relationship
    (``courseConjunction: "Or"``).  The parser treats all courses within
    a group as AND-required, so we need to handle this here.

    When *allow_honors* is False and the group contains both an honors
    course and a non-honors course whose base number matches (e.g. CHEM 1A
    and CHEM 1AH in the same group), the honors variant is dropped.
    """
    if allow_honors or len(group.courses) < 2:
        return list(group.courses)

    # Collect (prefix, base_number) for all non-honors courses in the group
    non_honors_bases: set[tuple[str, str]] = set()
    for c in group.courses:
        if not _is_honors_course(c):
            non_honors_bases.add((c.prefix.upper(), c.course_number.strip().upper()))

    filtered: list[CourseInfo] = []
    for c in group.courses:
        if _is_honors_course(c):
            num = c.course_number.strip().upper()
            base = num[:-1] if num.endswith("H") else num
            if (c.prefix.upper(), base) in non_honors_bases:
                continue  # non-honors equivalent present in same group — skip honors
        filtered.append(c)

    # Safety: never return an empty list
    return filtered if filtered else list(group.courses)


def _row_cc_units(obj: ArticulationObject, allow_honors: bool) -> float:
    """CC unit cost for *obj* — used to rank rows inside an NFromArea group."""
    if obj.logic_type == LogicType.NO_ARTICULATION:
        return float("inf")
    best = _best_option(obj, allow_honors)
    return _group_units(best) if best else float("inf")


def _row_is_honors_selection(obj: ArticulationObject, allow_honors: bool) -> bool:
    """True if the best available option for *obj* resolves to an honors course."""
    best = _best_option(obj, allow_honors)
    if best is None:
        return False
    return any(_is_honors_course(c) for c in _courses_from_group(best, allow_honors))


def _sort_key(course: ScheduledCourse) -> tuple:
    """
    Sort key: (prefix, numeric part, letter suffix).

    Examples: "1A" → (1, "A"),  "021B" → (21, "B"),  "3" → (3, "").
    Handles honors suffix too: "1BH" → (1, "BH").
    Falls back to (0, raw_number) for non-standard formats.
    """
    m = re.match(r"^(\d+)([A-Za-z]*)$", course.course_number.strip())
    if m:
        return (course.prefix.upper(), int(m.group(1)), m.group(2).upper())
    return (course.prefix.upper(), 0, course.course_number.upper())


def _default_year() -> str:
    today = date.today()
    if today.month >= 8:
        return f"{today.year}-{today.year + 1}"
    return f"{today.year - 1}-{today.year}"


# ---------------------------------------------------------------------------
# Post-build deduplication
# ---------------------------------------------------------------------------


def _deduplicate(
    schedule: list[ScheduledCourse],
    allow_honors: bool,
) -> list[ScheduledCourse]:
    """
    Remove redundant courses from *schedule* after it has been sorted.

    Two kinds of redundancy are handled:

    1. **Exact duplicates** — same prefix + course number appearing more than
       once.  This happens when multiple UC courses in the same FOLLOWING group
       all articulate to identical CC courses (e.g. PHY 007A, 007B, and 007C
       all mapping to PHYS 2B + PHYS 2C).  Keep only the first occurrence.

    2. **Honors / non-honors overlap** (when *allow_honors* is False) — the
       ASSIST template sometimes lists both a standard UC course series (e.g.
       CHE 002A/B) *and* its honors counterpart (CHE 004A/B) as required in
       the same group, even though in practice a student takes one or the
       other.  When both the base course (e.g. CHEM 1A) and its honors variant
       (CHEM 1AH) end up in the schedule and the student has not opted in to
       honors, the honors course is dropped — the non-honors base represents
       that CC course family.

       The honors variant is only retained when *no* non-honors base is
       present (i.e. the honors course was the sole option for that
       requirement).
    """
    # Pass 1 — exact deduplication by (prefix, course_number)
    seen_exact: set[tuple[str, str]] = set()
    pass1: list[ScheduledCourse] = []
    for c in schedule:
        key = (c.prefix.upper(), c.course_number.upper())
        if key not in seen_exact:
            seen_exact.add(key)
            pass1.append(c)

    if allow_honors:
        return pass1

    # Pass 2 — drop honors courses whose non-honors base is already present
    non_honors_keys: set[tuple[str, str]] = set()
    for c in pass1:
        if not c.is_honors and not c.no_articulation:
            non_honors_keys.add((c.prefix.upper(), c.course_number.upper()))

    pass2: list[ScheduledCourse] = []
    for c in pass1:
        if c.is_honors and not c.no_articulation:
            num = c.course_number.strip().upper()
            base = num[:-1] if num.endswith("H") else num
            if (c.prefix.upper(), base) in non_honors_keys:
                continue  # non-honors base already covers this course family
        pass2.append(c)

    return pass2


# ---------------------------------------------------------------------------
# Core scheduler
# ---------------------------------------------------------------------------


def build_schedule(
    groups: list[ArticulationGroup],
    allow_honors: bool,
) -> list[ScheduledCourse]:
    """
    Resolve *groups* into a flat, ordered list of CC courses.

    Args:
        groups:       Grouped articulation data from ``AssistScraper.run_grouped()``.
        allow_honors: If True, honors courses may be freely selected.
                      If False, honors courses are only used when no
                      non-honors option exists for a given requirement.

    Returns:
        Sorted list of :class:`ScheduledCourse` objects.
    """
    selected: list[ArticulationObject] = []

    for group in groups:
        if group.instruction.type == InstructionType.FOLLOWING:
            selected.extend(group.rows)
        else:
            # NFromArea — pick the N rows with fewest total CC units.
            # Tiebreaker: prefer rows whose best option is non-honors.
            n = group.instruction.amount or len(group.rows)
            ranked = sorted(
                group.rows,
                key=lambda obj: (
                    _row_cc_units(obj, allow_honors),
                    _row_is_honors_selection(obj, allow_honors),  # False < True
                ),
            )
            selected.extend(ranked[:n])

    schedule: list[ScheduledCourse] = []

    for obj in selected:
        best = _best_option(obj, allow_honors)

        if best is None:
            # No CC equivalent — represent using the receiving UC course info
            # so the item sorts into a sensible position.
            reason = obj.no_articulation_reason or "No Articulation"
            rc = obj.receiving_courses[0] if obj.receiving_courses else None
            schedule.append(ScheduledCourse(
                prefix=rc.prefix if rc else "",
                course_number=rc.course_number if rc else "",
                course_title=rc.course_title if rc else "Unknown",
                min_units=rc.min_units if rc else 0.0,
                is_honors=False,
                no_articulation=True,
                no_articulation_reason=reason,
            ))
        else:
            for course in _courses_from_group(best, allow_honors):
                schedule.append(ScheduledCourse(
                    prefix=course.prefix,
                    course_number=course.course_number,
                    course_title=course.course_title,
                    min_units=course.min_units,
                    is_honors=_is_honors_course(course),
                ))

    schedule.sort(key=_sort_key)
    return _deduplicate(schedule, allow_honors)


# ---------------------------------------------------------------------------
# Formatting
# ---------------------------------------------------------------------------


def format_schedule(
    schedule: list[ScheduledCourse],
    major: str,
    cc: str,
    university: str,
    year: str,
) -> str:
    lines: list[str] = []
    has_missing = any(c.no_articulation for c in schedule)

    lines.append(f"Schedule: {major}")
    lines.append(f"{cc} → {university} ({year})")
    if has_missing:
        lines.append("note: missing CC equivalents at current institution")
    lines.append("")

    for i, course in enumerate(schedule, 1):
        if course.no_articulation:
            label = f"{course.prefix} {course.course_number} — {course.course_title}"
            lines.append(
                f"{i:>3}. {label}  [No CC Equivalent: {course.no_articulation_reason}]"
            )
        else:
            label = (
                f"{course.prefix} {course.course_number}"
                f" — {course.course_title} ({course.min_units:.1f} units)"
            )
            honors_tag = " [Honors]" if course.is_honors else ""
            lines.append(f"{i:>3}. {label}{honors_tag}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="python scheduler.py",
        description=(
            "Generate an ordered CC course schedule from an "
            "ASSIST.org articulation agreement."
        ),
    )
    parser.add_argument(
        "--cc", required=True, metavar="NAME",
        help='Community college name, e.g. "De Anza College"',
    )
    parser.add_argument(
        "--university", required=True, metavar="NAME",
        help='Target university name, e.g. "University of California, Davis"',
    )
    parser.add_argument(
        "--major", required=True, metavar="NAME",
        help='Major label, e.g. "Computer Science B.S."',
    )
    parser.add_argument(
        "--year", required=False, default=None, metavar="YYYY-YYYY",
        help='Academic year, e.g. "2025-2026" (default: current academic year)',
    )
    parser.add_argument(
        "--honors", action="store_true",
        help=(
            "Allow honors course options to be selected freely. "
            "By default, honors courses are only used when no "
            "non-honors option exists for a requirement."
        ),
    )

    args = parser.parse_args(argv)
    year = args.year or _default_year()

    scraper = AssistScraper()
    try:
        groups = scraper.run_grouped(args.cc, args.university, args.major, year)
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    schedule = build_schedule(groups, allow_honors=args.honors)
    print(format_schedule(schedule, args.major, args.cc, args.university, year))


if __name__ == "__main__":
    main()
