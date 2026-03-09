"""
Formatter & CLI Orchestrator for the ASSIST.org pipeline  (Prompt 5 of 5).

Ties together all four prior layers:
  Prompt 1  AssistIdentityManager  — CC name / university name / year -> integer IDs
  Prompt 2  AssistAgreementFinder  — IDs + major name -> AgreementRecord (key)
  Prompt 3  DataFetcher            — key -> FetchedArtifact (raw articulation data)
  Prompt 4  RequirementParser      — articulations list -> list[ArticulationObject]

Public surface
--------------
  AssistScraper.run(cc, university, major, year) -> list[dict]
      Each dict has three keys:
        "university_course"   — receiving (UC) course(s), formatted as a string
        "cc_courses"          — sending (CC) course options, formatted as a string
        "requirement_status"  — LogicType value: Required / Series / Or / NoArticulation

  AssistScraper.to_markdown(records) -> str   — GitHub-flavoured Markdown table
  AssistScraper.to_json(records)     -> str   — indented JSON array

Formatting rules for cc_courses
--------------------------------
  REQUIRED        — "CIS 1A"
  SERIES          — "CIS 1A AND CIS 1B AND CIS 1C"
  OR (1-course)   — "MATH 1B OR MATH 1BH"
  OR (series)     — "(MATH 1C AND MATH 1D) OR (MATH 1C AND MATH 1DH)"
  NO_ARTICULATION — noArticulationReason text, or "No Articulation"

Formatting rules for university_course
---------------------------------------
  type="Course"   — "MAT 021B \u2014 Calculus (4.0 units)"
  type="Series"   — "MAT 021C \u2014 Calculus (4.0 units) AND MAT 021D \u2014 Vector Analysis (4.0 units)"
"""

from __future__ import annotations

import html as _html
import json
from typing import Optional

import requests

from assist_agreement import AssistAgreementFinder
from assist_fetcher import DataFetcher
from assist_identity import AssistIdentityManager
from assist_parser import (
    ArticulationObject,
    ArticulationGroup,
    GroupParser,
    InstructionType,
    LogicType,
    RequirementParser,
)


class AssistScraper:
    """
    Orchestrate the full ASSIST.org scraping pipeline.

    All four sub-managers accept an optional ``session`` parameter so the
    entire pipeline can be driven by a single mock session in unit tests.

    Usage::

        scraper = AssistScraper()
        records = scraper.run(
            cc="De Anza College",
            university="University of California, Davis",
            major="Computer Science B.S.",
            year="2025-2026",
        )
        print(scraper.to_markdown(records))
    """

    def __init__(self, session: Optional[requests.Session] = None) -> None:
        self._identity = AssistIdentityManager(session=session)
        self._finder = AssistAgreementFinder(session=session)
        self._fetcher = DataFetcher(session=session)
        self._parser = RequirementParser()

    # ------------------------------------------------------------------
    # Pipeline
    # ------------------------------------------------------------------

    def list_majors(
        self,
        cc: str,
        university: str,
        year: str,
    ) -> list[str]:
        """Return a sorted list of major labels available for the given pair."""
        cc_id   = self._identity.get_institution_id(cc)
        univ_id = self._identity.get_institution_id(university)
        year_id = self._identity.get_academic_year_id(year)
        cat     = self._finder.get_category_code(univ_id, cc_id, year_id, "Major")
        records = self._finder.list_agreements(univ_id, cc_id, year_id, cat)
        return sorted(r.label for r in records)

    def run(
        self,
        cc: str,
        university: str,
        major: str,
        year: str,
    ) -> list[dict]:
        """
        Run the full pipeline and return a list of flattened output records.

        Args:
            cc:         Community college name (e.g. ``"De Anza College"``).
            university: University name (e.g. ``"University of California, Davis"``).
            major:      Major label (e.g. ``"Computer Science B.S."``).
            year:       Academic year string (e.g. ``"2025-2026"``).

        Returns:
            List of dicts with keys ``university_course``, ``cc_courses``,
            and ``requirement_status``.  One dict per articulation row.

        Raises:
            InstitutionNotFoundError:  CC or university name not found.
            AcademicYearNotFoundError: Year string malformed or not in API.
            AgreementNotFoundError:    Major not found for this institution pair.
            AmbiguousAgreementError:   Multiple majors matched the name.
            requests.HTTPError:        Any upstream API error.
        """
        cc_id = self._identity.get_institution_id(cc)
        univ_id = self._identity.get_institution_id(university)
        year_id = self._identity.get_academic_year_id(year)

        agreement = self._finder.find_agreement(univ_id, cc_id, year_id, major)
        artifact = self._fetcher.fetch(agreement.key)

        objects = self._parser.parse(artifact.result["articulations"])
        return [self._to_record(obj) for obj in objects]

    def run_grouped(
        self,
        cc: str,
        university: str,
        major: str,
        year: str,
    ) -> list[ArticulationGroup]:
        """
        Run the full pipeline and return articulation rows grouped by their
        requirement-group selection rule.

        Unlike :meth:`run`, which returns a flat list of records, this method
        reads both ``articulations`` and ``templateAssets`` from the artifact
        and uses :class:`~assist_parser.GroupParser` to assemble
        :class:`~assist_parser.ArticulationGroup` objects that reflect the
        actual structure of the agreement:

        * ``FOLLOWING`` groups — the student must complete **every** row.
        * ``NFromArea`` groups — the student must complete exactly
          ``instruction.amount`` rows of their choosing.

        Args:
            cc, university, major, year: Same as :meth:`run`.

        Returns:
            List of :class:`~assist_parser.ArticulationGroup`, one per
            ``RequirementGroup`` in ``templateAssets``, in position order.
            Any rows not linked to a group are appended in a trailing
            ``FOLLOWING`` group.
        """
        cc_id = self._identity.get_institution_id(cc)
        univ_id = self._identity.get_institution_id(university)
        year_id = self._identity.get_academic_year_id(year)

        agreement = self._finder.find_agreement(univ_id, cc_id, year_id, major)
        artifact = self._fetcher.fetch(agreement.key)

        return GroupParser().parse(
            artifact.result["articulations"],
            artifact.result["templateAssets"],
        )

    # ------------------------------------------------------------------
    # Record construction
    # ------------------------------------------------------------------

    @staticmethod
    def _to_record(obj: ArticulationObject) -> dict:
        """Convert one :class:`~assist_parser.ArticulationObject` to a flat dict."""
        university_course = AssistScraper._format_receiving(obj)
        cc_courses = AssistScraper._format_sending(obj)
        return {
            "university_course": university_course,
            "cc_courses": cc_courses,
            "requirement_status": obj.logic_type.value,
        }

    @staticmethod
    def _format_receiving(obj: ArticulationObject) -> str:
        if not obj.receiving_courses:
            return "Unknown"
        parts = [
            f"{c.prefix} {c.course_number} \u2014 {c.course_title} ({c.min_units:.1f} units)"
            for c in obj.receiving_courses
        ]
        return " AND ".join(parts)

    @staticmethod
    def _format_sending(obj: ArticulationObject) -> str:
        if obj.logic_type == LogicType.NO_ARTICULATION:
            return obj.no_articulation_reason or "No Articulation"

        group_strs: list[str] = []
        for group in obj.sending_groups:
            course_strs = [f"{c.prefix} {c.course_number}" for c in group.courses]
            if len(course_strs) > 1:
                group_strs.append("(" + " AND ".join(course_strs) + ")")
            else:
                group_strs.append(course_strs[0])

        return " OR ".join(group_strs)

    # ------------------------------------------------------------------
    # Formatters
    # ------------------------------------------------------------------

    @staticmethod
    def to_json(records: list[dict]) -> str:
        """Serialize *records* to an indented JSON array string."""
        return json.dumps(records, indent=2, ensure_ascii=False)

    @staticmethod
    def to_markdown(records: list[dict]) -> str:
        """
        Render *records* as a GitHub-flavoured Markdown table.

        Columns are padded to align pipe characters.  Returns a plain
        message string when *records* is empty.
        """
        if not records:
            return "No articulation data found."

        headers = ["University Course", "CC Course(s)", "Requirement Status"]
        rows = [
            [r["university_course"], r["cc_courses"], r["requirement_status"]]
            for r in records
        ]

        widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                widths[i] = max(widths[i], len(cell))

        def fmt_row(cells: list[str]) -> str:
            return "| " + " | ".join(
                cell.ljust(widths[i]) for i, cell in enumerate(cells)
            ) + " |"

        separator = "| " + " | ".join("-" * w for w in widths) + " |"
        lines = [fmt_row(headers), separator] + [fmt_row(row) for row in rows]
        return "\n".join(lines)

    @staticmethod
    def to_markdown_grouped(groups: list[ArticulationGroup]) -> str:
        """
        Render *groups* as a Markdown document with one section per group.

        Each section opens with a heading that states the selection rule
        (``Complete all`` or ``Choose N of M``), followed by a table of
        that group's articulation rows.
        """
        if not groups:
            return "No articulation data found."

        sections: list[str] = []
        for group in groups:
            inst = group.instruction
            n = len(group.rows)
            if inst.type == InstructionType.FOLLOWING:
                heading = f"### Complete all ({n} course{'s' if n != 1 else ''})"
            else:
                heading = f"### Choose {inst.amount} of {n}"

            records = [AssistScraper._to_record(row) for row in group.rows]
            table = AssistScraper.to_markdown(records)
            sections.append(f"{heading}\n\n{table}")

        return "\n\n".join(sections)

    @staticmethod
    def to_html_grouped(
        groups: list[ArticulationGroup],
        title: str = "Articulation Agreement",
    ) -> str:
        """
        Generate a self-contained Cytoscape.js HTML page.

        CC equivalents are hidden until hovering a UC course node, which
        shows them in a fixed panel in the bottom-right corner.  Click any
        UC course node to toggle it complete; the group turns green once its
        completion requirement (all for Following, N for NFromArea) is met.
        """
        # ── Layout geometry (canvas pixels) ──────────────────────────────
        UC_W, UC_H       = 160, 50
        UC_X_GAP         = 20
        UC_Y_GAP         = 16
        COLS             = 5      # max UC nodes per row inside a group
        G_HEADER         = 52     # vertical band for group label
        G_PAD            = 16     # padding inside group around UC rows
        G_GAP            = 32     # vertical gap between groups
        MARGIN           = 32     # outer canvas margin

        elements: list[dict] = []
        y = MARGIN

        for g_idx, group in enumerate(groups):
            gid   = f"g{g_idx}"
            inst  = group.instruction
            n     = len(group.rows)
            required = inst.amount if inst.type == InstructionType.N_FROM_AREA else n

            if inst.type == InstructionType.FOLLOWING:
                g_label = f"Complete all ({n} course{'s' if n != 1 else ''})"
            else:
                g_label = f"Choose {inst.amount} of {n}"

            elements.append({"data": {
                "id": gid, "label": g_label, "ntype": "group",
                "instruction": inst.type.value,
                "required": required, "total": n, "complete": "false",
            }})

            grid_rows = max(1, (n + COLS - 1) // COLS)
            for r_idx, row in enumerate(group.rows):
                uid  = f"uc{g_idx}_{r_idx}"
                col  = r_idx % COLS
                rrow = r_idx // COLS

                uc_label = (
                    " +\n".join(
                        f"{c.prefix} {c.course_number}"
                        for c in row.receiving_courses
                    ) if row.receiving_courses else "Unknown"
                )

                # Build CC options stored on the node for the hover panel
                cc_info: list[dict] = []
                if row.logic_type == LogicType.NO_ARTICULATION:
                    cc_info.append({
                        "label": row.no_articulation_reason or "No Articulation",
                        "ntype": "no_art",
                    })
                else:
                    is_or = len(row.sending_groups) > 1
                    for sg in row.sending_groups:
                        parts = [f"{c.prefix} {c.course_number}" for c in sg.courses]
                        if len(sg.courses) > 1:
                            ntype = "cc_series"
                        elif is_or:
                            ntype = "cc_or"
                        else:
                            ntype = "cc_required"
                        cc_info.append({"label": " AND ".join(parts), "ntype": ntype})

                elements.append({"data": {
                    "id": uid, "label": uc_label, "ntype": "uc",
                    "parent": gid, "completed": "false",
                    "uc_full": AssistScraper._format_receiving(row),
                    "cc_info": cc_info,
                    "pos": {
                        "x": MARGIN + col * (UC_W + UC_X_GAP) + UC_W / 2,
                        "y": y + G_HEADER + G_PAD + rrow * (UC_H + UC_Y_GAP) + UC_H / 2,
                    },
                }})

            group_h = (
                G_HEADER + G_PAD
                + grid_rows * UC_H + max(0, grid_rows - 1) * UC_Y_GAP
                + G_PAD
            )
            y += group_h + G_GAP

        elements_json = json.dumps(elements, ensure_ascii=False)
        safe_title = _html.escape(title)

        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<title>{safe_title}</title>
<script src="https://cdnjs.cloudflare.com/ajax/libs/cytoscape/3.28.1/cytoscape.min.js"></script>
<style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{ font-family: system-ui, sans-serif; background: #0f172a; color: #e2e8f0; overflow: hidden; }}

header {{
  display: flex; align-items: center; justify-content: space-between;
  padding: 10px 20px; background: #1e293b;
  border-bottom: 1px solid #334155; height: 45px; gap: 16px;
}}
header h1 {{ font-size: 0.9rem; font-weight: 600; color: #e2e8f0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }}

#legend {{
  display: flex; gap: 10px; flex-wrap: wrap; flex-shrink: 0;
  font-size: 0.72rem; color: #94a3b8;
}}
.sw {{ display: inline-flex; align-items: center; gap: 4px; }}
.dot {{ width: 10px; height: 10px; border-radius: 2px; border: 1.5px solid; flex-shrink: 0; }}

#progress {{
  font-size: 0.75rem; color: #64748b; white-space: nowrap; flex-shrink: 0;
}}

#cy {{ width: 100vw; height: calc(100vh - 45px); }}

/* ── Hover panel ──────────────────────────────────────────────── */
#panel {{
  display: none; position: fixed; bottom: 24px; right: 24px;
  width: 290px; max-width: calc(100vw - 48px);
  background: #1e293b; border: 1px solid #334155;
  border-radius: 10px; padding: 14px 16px;
  box-shadow: 0 8px 32px rgba(0,0,0,0.55);
  pointer-events: none; z-index: 10;
}}
#panel-uc {{
  font-size: 0.78rem; font-weight: 600; color: #93c5fd;
  margin-bottom: 6px; line-height: 1.4;
}}
#panel-sep {{
  font-size: 0.67rem; color: #475569; text-transform: uppercase;
  letter-spacing: 0.06em; margin-bottom: 8px;
}}
#panel-opts {{ display: flex; flex-direction: column; gap: 5px; margin-bottom: 10px; }}
.pill {{
  display: inline-block; padding: 4px 10px; border-radius: 5px;
  font-size: 0.75rem; font-weight: 500; border: 1px solid;
}}
.pill-req  {{ background:#14532d; border-color:#22c55e; color:#bbf7d0; }}
.pill-ser  {{ background:#164e63; border-color:#38bdf8; color:#bae6fd; }}
.pill-or   {{ background:#431407; border-color:#f97316; color:#fed7aa; }}
.pill-na   {{ background:#1c1917; border-color:#78716c; color:#a8a29e; }}
.or-sep    {{ font-size: 0.7rem; color: #f97316; font-weight: 700; padding-left: 4px; }}
#panel-hint {{ font-size: 0.68rem; color: #475569; }}
#panel-hint b {{ color: #60a5fa; font-weight: 500; }}
</style>
</head>
<body>
<header>
  <h1>{safe_title}</h1>
  <div id="legend">
    <span class="sw"><span class="dot" style="background:#1a3a5c;border-color:#3b82f6"></span>Required group</span>
    <span class="sw"><span class="dot" style="background:#2d1a5c;border-color:#a855f7"></span>Choose-N group</span>
    <span class="sw"><span class="dot" style="background:#052e16;border-color:#16a34a"></span>Group done</span>
    <span class="sw"><span class="dot" style="background:#1e3a5f;border-color:#60a5fa"></span>UC course</span>
    <span class="sw"><span class="dot" style="background:#14532d;border-color:#22c55e"></span>Completed</span>
  </div>
  <div id="progress">0 / 0 complete</div>
</header>
<div id="cy"></div>

<div id="panel">
  <div id="panel-uc"></div>
  <div id="panel-sep">De Anza equivalent</div>
  <div id="panel-opts"></div>
  <div id="panel-hint"></div>
</div>

<script>
const elements = {elements_json};

const cy = cytoscape({{
  container: document.getElementById('cy'),
  elements,
  style: [
    {{
      selector: 'node[ntype = "group"][instruction = "Following"][complete = "false"]',
      style: {{
        'label': 'data(label)', 'background-color': '#1a3a5c',
        'border-color': '#3b82f6', 'border-width': 2,
        'text-valign': 'top', 'text-halign': 'center',
        'color': '#93c5fd', 'font-size': '11px', 'font-weight': 'bold',
        'text-wrap': 'wrap', 'padding': '28px', 'shape': 'roundrectangle',
      }}
    }},
    {{
      selector: 'node[ntype = "group"][instruction = "NFromArea"][complete = "false"]',
      style: {{
        'label': 'data(label)', 'background-color': '#2d1a5c',
        'border-color': '#a855f7', 'border-width': 2,
        'text-valign': 'top', 'text-halign': 'center',
        'color': '#d8b4fe', 'font-size': '11px', 'font-weight': 'bold',
        'text-wrap': 'wrap', 'padding': '28px', 'shape': 'roundrectangle',
      }}
    }},
    {{
      selector: 'node[ntype = "group"][complete = "true"]',
      style: {{
        'label': 'data(label)', 'background-color': '#052e16',
        'border-color': '#16a34a', 'border-width': 2.5,
        'text-valign': 'top', 'text-halign': 'center',
        'color': '#86efac', 'font-size': '11px', 'font-weight': 'bold',
        'text-wrap': 'wrap', 'padding': '28px', 'shape': 'roundrectangle',
      }}
    }},
    {{
      selector: 'node[ntype = "uc"][completed = "false"]',
      style: {{
        'label': 'data(label)', 'background-color': '#1e3a5f',
        'border-color': '#60a5fa', 'border-width': 1.5,
        'color': '#bfdbfe', 'font-size': '10px',
        'text-valign': 'center', 'text-halign': 'center',
        'text-wrap': 'wrap', 'text-max-width': '140px',
        'width': {UC_W}, 'height': {UC_H}, 'shape': 'roundrectangle',
        'cursor': 'pointer',
      }}
    }},
    {{
      selector: 'node[ntype = "uc"][completed = "true"]',
      style: {{
        'label': 'data(label)', 'background-color': '#14532d',
        'border-color': '#22c55e', 'border-width': 2,
        'color': '#bbf7d0', 'font-size': '10px',
        'text-valign': 'center', 'text-halign': 'center',
        'text-wrap': 'wrap', 'text-max-width': '140px',
        'width': {UC_W}, 'height': {UC_H}, 'shape': 'roundrectangle',
        'cursor': 'pointer',
      }}
    }},
  ],
  layout: {{ name: 'null' }},
}});

// ── Manual positioning: preset positions stored in node data ────────────
cy.nodes('[ntype = "uc"]').forEach(node => {{
  const pos = node.data('pos');
  if (pos) node.position(pos);
}});
cy.fit(undefined, 40);

// ── Completion logic ────────────────────────────────────────────────────
const progressEl = document.getElementById('progress');

function refreshGroup(groupId) {{
  const g = cy.getElementById(groupId);
  const done = g.children('[completed = "true"]').length;
  g.data('complete', done >= g.data('required') ? 'true' : 'false');
}}

function updateProgress() {{
  const total = cy.nodes('[ntype = "uc"]').length;
  const done  = cy.nodes('[ntype = "uc"][completed = "true"]').length;
  progressEl.textContent = `${{done}} / ${{total}} complete`;
}}

cy.on('tap', 'node[ntype = "uc"]', e => {{
  const node = e.target;
  const was  = node.data('completed') === 'true';
  node.data('completed', was ? 'false' : 'true');
  refreshGroup(node.data('parent'));
  updateProgress();
  // Refresh hint text if panel is visible for this node
  if (panel.style.display !== 'none') {{
    renderHint(node.data('completed') === 'true');
  }}
}});

updateProgress();

// ── Hover panel ─────────────────────────────────────────────────────────
const panel    = document.getElementById('panel');
const panelUc  = document.getElementById('panel-uc');
const panelOpts = document.getElementById('panel-opts');
const panelHint = document.getElementById('panel-hint');

const PILL_CLASS = {{
  cc_required: 'pill pill-req',
  cc_series:   'pill pill-ser',
  cc_or:       'pill pill-or',
  no_art:      'pill pill-na',
}};

function renderHint(isDone) {{
  panelHint.innerHTML = isDone
    ? 'Click to <b>mark incomplete</b>'
    : 'Click to <b>mark complete</b>';
}}

cy.on('mouseover', 'node[ntype = "uc"]', e => {{
  const node   = e.target;
  const ccInfo = node.data('cc_info') || [];
  const isOr   = ccInfo.length > 1 && ccInfo.some(c => c.ntype === 'cc_or');

  panelUc.textContent = node.data('uc_full');
  panelOpts.innerHTML = '';

  ccInfo.forEach((opt, i) => {{
    if (isOr && i > 0) {{
      const sep = document.createElement('div');
      sep.className = 'or-sep';
      sep.textContent = 'OR';
      panelOpts.appendChild(sep);
    }}
    const pill = document.createElement('div');
    pill.className = PILL_CLASS[opt.ntype] || 'pill pill-na';
    pill.textContent = opt.label;
    panelOpts.appendChild(pill);
  }});

  renderHint(node.data('completed') === 'true');
  panel.style.display = 'block';
}});

cy.on('mouseout', 'node[ntype = "uc"]', () => {{
  panel.style.display = 'none';
}});
</script>
</body>
</html>
"""

    @staticmethod
    def to_json_grouped(groups: list[ArticulationGroup]) -> str:
        """
        Serialize *groups* to an indented JSON array.

        Each element has an ``instruction`` object (type, amount, amount_unit)
        and a ``rows`` array of the flat record dicts produced by
        :meth:`to_record`.
        """
        output = []
        for group in groups:
            inst = group.instruction
            output.append({
                "instruction": {
                    "type": inst.type.value,
                    "amount": inst.amount,
                    "amount_unit": inst.amount_unit,
                },
                "rows": [AssistScraper._to_record(row) for row in group.rows],
            })
        return json.dumps(output, indent=2, ensure_ascii=False)
