# ASSIST.org Articulation Scraper

A five-module Python pipeline that fetches course articulation agreements from
[ASSIST.org](https://assist.org) and outputs them as a Markdown table or JSON
array.

Given a community college, a university, a major, and an academic year, the
tool tells you which community college courses satisfy each university
requirement — including AND-series requirements, OR options, and cases where
no articulation exists.

---

## Requirements

- Python 3.10 or later
- `requests` (the only non-stdlib dependency)

---

## Installation

From the project root (`ws/`), install the package once in editable mode:

```bash
pip install -e .
```

This makes all five modules importable system-wide and activates the
`python3 -m assist_scraper` entry point.

---

## Quickstart

```bash
python3 -m assist_scraper \
  --cc         "De Anza College" \
  --university "University of California, Davis" \
  --major      "Computer Science B.S." \
  --year       "2025-2026"
```

This prints a Markdown table to stdout:

```
| University Course                                    | CC Course(s)            | Requirement Status |
| ---------------------------------------------------- | ----------------------- | ------------------ |
| MAT 021B — Calculus (4.0 units)                      | MATH 1B OR MATH 1BH     | Or                 |
| PHY 009C — Classical Physics (5.0 units)             | PHYS 4B                 | Required           |
| ECS 036A — Programming & Problem Solving (4.0 units) | CIS 22A OR CIS 36A ...  | Or                 |
| MAT 021C — Calculus (4.0 units) AND ...              | (MATH 1C AND MATH 1D).. | Or                 |
| ECS 020 — Discrete Mathematics (4.0 units)           | No Course Articulated   | NoArticulation     |
...
```

---

## CLI Reference

```
usage: python -m assist_scraper --cc NAME --university NAME --major NAME
                                --year YYYY-YYYY [--format {markdown,json}]
```

| Flag | Required | Description |
|---|---|---|
| `--cc` | yes | Community college name |
| `--university` | yes | University name |
| `--major` | yes | Major label |
| `--year` | yes | Academic year, e.g. `2025-2026` |
| `--format` | no | `markdown` (default) or `json` |

### Name matching

You do not need exact names. The tool applies three-stage matching
(exact → substring → fuzzy) at every step. For example:

- `--cc "De Anza"` resolves to `"De Anza College"`
- `--major "Computer Science"` may raise an `AmbiguousAgreementError` if
  multiple majors match; the error lists all candidates so you can be
  more specific.

If a name cannot be resolved, the error message includes suggestions.

---

## Output formats

### Markdown (default)

```bash
python3 -m assist_scraper \
  --cc "De Anza College" \
  --university "University of California, Davis" \
  --major "Computer Science B.S." \
  --year "2025-2026"
```

```
| University Course                            | CC Course(s)        | Requirement Status |
| -------------------------------------------- | ------------------- | ------------------ |
| MAT 021B — Calculus (4.0 units)              | MATH 1B OR MATH 1BH | Or                 |
| PHY 009C — Classical Physics (5.0 units)     | PHYS 4B             | Required           |
```

### JSON

```bash
python3 -m assist_scraper \
  --cc "De Anza College" \
  --university "University of California, Davis" \
  --major "Computer Science B.S." \
  --year "2025-2026" \
  --format json
```

```json
[
  {
    "university_course": "MAT 021B — Calculus (4.0 units)",
    "cc_courses": "MATH 1B OR MATH 1BH",
    "requirement_status": "Or"
  },
  {
    "university_course": "PHY 009C — Classical Physics (5.0 units)",
    "cc_courses": "PHYS 4B",
    "requirement_status": "Required"
  }
]
```

### Saving to a file

```bash
python3 -m assist_scraper \
  --cc "De Anza College" \
  --university "University of California, Davis" \
  --major "Computer Science B.S." \
  --year "2025-2026" \
  --format json > cs_articulation.json
```

---

## Output fields

| Field | Description |
|---|---|
| `university_course` | Receiving (university) course(s). Format: `PREFIX NUMBER — Title (X.X units)`. For UC Series requirements (multiple courses satisfied together), courses are joined with ` AND `. |
| `cc_courses` | Sending (community college) course options. Single courses are bare (`CIS 1A`). Series requirements use ` AND ` (`CIS 1A AND CIS 1B`). Multiple options use ` OR ` (`MATH 1B OR MATH 1BH`). Series-option combinations use parentheses: `(MATH 1C AND MATH 1D) OR (MATH 1C AND MATH 1DH)`. No-articulation rows show the reason string. |
| `requirement_status` | One of `Required`, `Series`, `Or`, or `NoArticulation` (see below). |

### Requirement status values

| Value | Meaning |
|---|---|
| `Required` | One specific CC course satisfies the UC requirement. |
| `Series` | All CC courses in the group must be taken together to satisfy the UC requirement. |
| `Or` | Student chooses one option from multiple CC course groups. Each group may itself be a series. |
| `NoArticulation` | No CC course currently articulates for this UC requirement. |

---

## Python API

The scraper can also be used programmatically:

```python
from assist_scraper import AssistScraper

scraper = AssistScraper()
records = scraper.run(
    cc="De Anza College",
    university="University of California, Davis",
    major="Computer Science B.S.",
    year="2025-2026",
)

# Render as Markdown string
print(scraper.to_markdown(records))

# Render as JSON string
print(scraper.to_json(records))

# Work with the raw list of dicts directly
for rec in records:
    print(rec["university_course"], "->", rec["cc_courses"])
```

Each record is a plain dict:

```python
{
    "university_course": "ECS 036A — Programming & Problem Solving (4.0 units)",
    "cc_courses": "CIS 22A OR CIS 36A OR CIS 22B",
    "requirement_status": "Or",
}
```

---

## Project structure

```
src/
├── assist_identity/      # Prompt 1 — resolve institution/year names to IDs
├── assist_agreement/     # Prompt 2 — find a major's agreement key
├── assist_fetcher/       # Prompt 3 — fetch and parse the raw artifact
├── assist_parser/        # Prompt 4 — parse articulation logic (AND/OR/Series)
└── assist_scraper/       # Prompt 5 — orchestrate pipeline, format output, CLI

tests/
├── unit/                 # Mocked, no network required
└── integration/          # Live ASSIST.org API calls
```

### Running tests

```bash
# Unit tests only (no network required)
python3 -m pytest tests/unit/ -v

# Integration tests (requires internet)
python3 -m pytest tests/integration/ -v

# Full suite
python3 -m pytest tests/ -v

# Skip integration tests (e.g. in CI)
python3 -m pytest tests/ -m "not integration"
```

---

## How it works

The pipeline makes five sequential API calls to ASSIST.org:

```
1. GET /api/institutions
       Resolves "De Anza College" and "UC Davis" to integer institution IDs.

2. GET /api/academicYears
       Resolves "2025-2026" to an academic year ID.

3. GET /api/agreements/categories
       Confirms the "Major" category exists for this institution pair.

4. GET /api/agreements
       Finds the agreement key for "Computer Science B.S."

5. GET /api/articulation/Agreements?Key=...
       Fetches the raw articulation data (receiving + sending courses,
       AND/OR conjunctions, no-articulation reasons).
```

The articulation data is then parsed into structured objects and formatted
for output. All five API calls use `requests` with a shared session, which
can be replaced with a mock for testing.

---

## Known limitations

- **Legacy PDF agreements** (pre-~2019, identified by integer keys) require
  an authenticated session cookie and will return HTTP 401. The pipeline
  currently does not handle authentication; only modern JSON-format
  agreements are supported.
- **ASSIST.org is a live service.** Articulation data changes each academic
  year, and institution IDs or major keys may shift over time.
