# ASSIST.org Scraper — Source Guide

This document covers every source file produced in Prompts 1–3 of the
five-prompt pipeline.  Each section describes the file's purpose, its public
surface, the key design decisions, and how it fits into the larger pipeline.

---

## Project layout

```
src/
├── assist_identity/
│   ├── __init__.py          # public re-exports for Prompt 1
│   ├── identity_manager.py  # AssistIdentityManager
│   └── web_scraper.py       # stub (future use)
├── assist_agreement/
│   ├── __init__.py          # public re-exports for Prompt 2
│   └── agreement_finder.py  # AssistAgreementFinder
├── assist_fetcher/
│   ├── __init__.py          # public re-exports for Prompt 3
│   └── data_fetcher.py      # DataFetcher
└── assist_parser/
    ├── __init__.py          # public re-exports for Prompt 4
    └── requirement_parser.py  # RequirementParser

tests/
├── conftest.py              # sys.path bootstrap + pytest marker
├── unit/
│   ├── test_identity_manager.py
│   ├── test_agreement_finder.py
│   ├── test_data_fetcher.py
│   └── test_requirement_parser.py
└── integration/
    ├── test_assist_identity.py
    ├── test_agreement_finder.py
    ├── test_data_fetcher.py
    └── test_requirement_parser.py

docs/
└── source_guide.md          # this file
```

All packages live under `src/` and are made importable by `tests/conftest.py`,
which inserts `src/` into `sys.path` at collection time.

---

## Source modules

### `src/assist_identity/identity_manager.py`

**Role:** Prompt 1 — Identity & Config Layer.  Translates human-readable
institution names and academic-year strings into the integer IDs that every
other ASSIST.org endpoint requires.

#### Public API

```python
from assist_identity import AssistIdentityManager

mgr = AssistIdentityManager()                       # real HTTP
mgr = AssistIdentityManager(session=mock_session)   # testable
```

| Method | Signature | Returns |
|---|---|---|
| `get_institution_id` | `(name: str) -> int` | Integer `id` from `/api/institutions` |
| `get_academic_year_id` | `(year_string: str) -> int` | Integer `Id` from `/api/academicYears` |

#### `get_institution_id`

Fetches `GET /api/institutions` and searches the `names` array of every
institution.  Each institution may carry multiple historical name entries
(renames over the years); all are indexed so a legacy name still resolves.

Three-stage matching (most-to-least strict):

1. **Exact** — case-insensitive equality.
2. **Substring** — the query appears inside a full name (`"Foothill"` → `"Foothill College"`).
3. **Fuzzy** — `difflib.get_close_matches` (cutoff 0.6).  On a near-miss the
   method raises `InstitutionNotFoundError` *with suggestions*, so the caller
   can show a helpful message.  A complete miss raises the same error without
   suggestions.

Live API contract (verified 2026-03-07):

```
GET https://assist.org/api/institutions
→ [
    {
      "id": 89,
      "names": [{"name": "University of California, Davis", "hasDepartments": true, ...}],
      "code": "UCD     ",
      "isCommunityCollege": false
    },
    ...
  ]
```

> **Note:** The live field is `id`, not `institutionId`.

#### `get_academic_year_id`

Fetches `GET /api/academicYears`.  Each entry is `{"Id": 76, "FallYear": 2025}`.
The method parses the first component of the `"YYYY-YYYY"` string as the fall
year and finds the matching entry.

```
"2025-2026"  →  FallYear=2025  →  Id=76
```

#### Exceptions

| Exception | When |
|---|---|
| `InstitutionNotFoundError(LookupError)` | No institution matched the name |
| `AcademicYearNotFoundError(LookupError)` | Year string malformed or absent from API |

Both propagate `requests.HTTPError` from the underlying session unchanged.

---

### `src/assist_identity/__init__.py`

Re-exports the three public symbols so callers can write:

```python
from assist_identity import AssistIdentityManager, InstitutionNotFoundError, AcademicYearNotFoundError
```

---

### `src/assist_agreement/agreement_finder.py`

**Role:** Prompt 2 — Agreement Discovery Layer.  Given institution IDs and an
academic year ID, navigates ASSIST's breadcrumb path to return a specific
major's agreement `key` and `artifact_id`.

#### Public API

```python
from assist_agreement import AssistAgreementFinder, AgreementRecord

finder = AssistAgreementFinder()
finder = AssistAgreementFinder(session=mock_session)  # testable
```

| Method | Signature | Returns |
|---|---|---|
| `get_category_code` | `(receiving_id, sending_id, academic_year_id, label="Major") -> str` | Category code string (e.g. `"major"`) |
| `list_agreements` | `(receiving_id, sending_id, academic_year_id, category_code="major") -> list[AgreementRecord]` | All individual major records (excludes "All Majors" catchall) |
| `find_agreement` | `(receiving_id, sending_id, academic_year_id, major_name) -> AgreementRecord` | Single matching record |

#### `AgreementRecord` dataclass

```python
@dataclass
class AgreementRecord:
    label: str               # "Computer Science B.S."
    key: str                 # "76/113/to/89/Major/37adebfb-…"
    artifact_id: str         # UUID — last path segment of key (36 chars)
    owner_institution_id: int
```

The `artifact_id` is extracted with `key.rsplit("/", 1)[-1]` and is the value
passed to `DataFetcher.fetch()`.

#### Three-step internal flow inside `find_agreement`

```
Step 1  GET /api/agreements/categories?receivingInstitutionId=…&sendingInstitutionId=…&academicYearId=…
        → confirm "Major" exists, get code "major"

Step 2  GET /api/agreements?…&categoryCode=major
        → fetch list of {label, key, ownerInstitutionId} records
          "All Majors" catchall (in allReports) is excluded

Step 3  Name matching (exact → substring → fuzzy)
        → return AgreementRecord or raise
```

Live API contracts (verified 2026-03-07):

```
GET /api/agreements/categories?receivingInstitutionId=89&sendingInstitutionId=113&academicYearId=76
→ [{"label": "Major", "code": "major", "hasReports": true, ...}, ...]

GET /api/agreements?receivingInstitutionId=89&sendingInstitutionId=113&academicYearId=76&categoryCode=major
→ {
    "reports":    [{"label": "Computer Science B.S.", "key": "76/113/to/89/Major/37adebfb-…", "ownerInstitutionId": 89}, ...],
    "allReports": [{"label": "All Majors", "key": "76/113/to/89/Major/…", "ownerInstitutionId": 89}]
  }
```

Key format: `"{academicYearId}/{sendingId}/to/{receivingId}/Major/{UUID}"`

#### Name matching in `find_agreement`

| Stage | Behaviour |
|---|---|
| Exact (case-insensitive) | Returns immediately |
| Substring — one hit | Returns the single match |
| Substring — multiple hits | Raises `AmbiguousAgreementError` listing all matches |
| Fuzzy (difflib, cutoff 0.6) | Raises `AgreementNotFoundError` with suggestions |
| No match at all | Raises `AgreementNotFoundError` directing caller to `list_agreements()` |

`AmbiguousAgreementError` is a distinct class from `AgreementNotFoundError`
because the fix is different: "too many" requires a more specific query,
"none found" requires a different query.

#### Exceptions

| Exception | When |
|---|---|
| `CategoryNotFoundError(LookupError)` | Requested category (e.g. "Major") absent for this institution pair |
| `AgreementNotFoundError(LookupError)` | No agreement matched the major name |
| `AmbiguousAgreementError(LookupError)` | Multiple agreements matched the major name |

---

### `src/assist_agreement/__init__.py`

Re-exports all five public symbols:

```python
from assist_agreement import (
    AssistAgreementFinder,
    AgreementRecord,
    AgreementNotFoundError,
    AmbiguousAgreementError,
    CategoryNotFoundError,
)
```

---

### `src/assist_fetcher/data_fetcher.py`

**Role:** Prompt 3 — Artifact Extraction Layer.  Takes an agreement `key` from
`AgreementRecord`, fetches the raw articulation data, and returns a normalised
`FetchedArtifact` ready for Prompt 4's `RequirementParser`.

#### Public API

```python
from assist_fetcher import DataFetcher, FetchedArtifact, ArtifactType

fetcher = DataFetcher()
fetcher = DataFetcher(session=mock_session)  # testable

artifact = fetcher.fetch(key)   # routes automatically by key format
```

| Method | Signature | Returns |
|---|---|---|
| `fetch` | `(key: str) -> FetchedArtifact` | Populated artifact; type determined by key format |

#### `FetchedArtifact` dataclass

```python
@dataclass
class FetchedArtifact:
    artifact_type: ArtifactType      # ArtifactType.JSON or ArtifactType.PDF
    key: str                         # the original key passed to fetch()
    result: dict | None              # JSON artifact: parsed result object
    pdf_url: str | None              # PDF artifact: source URL
    pdf_text: str | None             # PDF artifact: pdfplumber-extracted text
    raw_bytes: bytes | None          # PDF artifact: raw response body
```

For JSON artifacts `result` is populated and all `pdf_*` fields are `None`.
For PDF artifacts the inverse is true.

#### Key-format detection — `_is_legacy_key`

The branch is decided entirely by key format; no extra API call is made:

| Key example | Format | Path |
|---|---|---|
| `"76/113/to/89/Major/37adebfb-…"` | path with `/` and UUID | JSON |
| `"24971025"` | bare integer | PDF (legacy) |

```python
DataFetcher._is_legacy_key("24971025")                          # True
DataFetcher._is_legacy_key("76/113/to/89/Major/37adebfb-…")    # False
```

#### JSON path — `_fetch_json`

Calls `GET /api/articulation/Agreements?Key={key}`.

> **URL construction gotcha:** the `Key` parameter contains literal `/`
> characters.  Passing it via `params={"Key": key}` causes `requests` to
> percent-encode them as `%2F`, which breaks the API with a 400 error.  The
> URL is therefore built manually: `f"…/Agreements?Key={key}"`.

After fetching, calls `_parse_result_fields` before populating `FetchedArtifact`.

Live API contract (verified 2026-03-07):

```
GET /api/articulation/Agreements?Key=76/113/to/89/Major/37adebfb-6deb-4e42-34ac-08ddb349963e
→ {
    "result": {
      "name": "Computer Science B.S.",
      "type": "Major",
      "publishDate": "2025-11-17T22:53:51.8296428",
      "receivingInstitution": "{…json string…}",
      "sendingInstitution":   "{…json string…}",
      "academicYear":         "{…json string…}",
      "templateAssets":       "[{…json string…}]",
      "articulations":        "[{…json string…}]"
    }
  }
```

#### Double-encoded fields — `_parse_result_fields`

Five fields inside `result` are returned as **JSON-encoded strings** rather
than parsed objects, even though the outer response is valid JSON:

| Field | Raw type | After `_parse_result_fields` |
|---|---|---|
| `receivingInstitution` | `str` (JSON object) | `dict` |
| `sendingInstitution` | `str` (JSON object) | `dict` |
| `academicYear` | `str` (JSON object) | `dict` |
| `templateAssets` | `str` (JSON array) | `list[dict]` |
| `articulations` | `str` (JSON array) | `list[dict]` |

`_parse_result_fields` applies `json.loads()` only when
`isinstance(value, str)` is `True`, so unit-test mocks that already supply
parsed Python objects pass through unchanged.

#### PDF path — `_fetch_pdf` (placeholder)

Calls `GET /api/articulation/report/{key}`.

> **Authentication note:** this endpoint returns `401` for most report IDs
> without a session cookie.  `requests.HTTPError` is propagated to the caller,
> which should either surface the error or fall back to a Gemini Flash
> extraction call using the constructed `pdf_url`.

If the response body is non-empty, calls `_extract_pdf_text` and stores the
result in `FetchedArtifact.pdf_text`.

#### PDF text extraction — `_extract_pdf_text`

pdfplumber is a **soft dependency** — not listed in `requirements.txt`.  If it
is not installed, `_extract_pdf_text` catches the `ImportError` and returns
`None`, leaving `raw_bytes` available for an alternative extractor.  Pages are
joined with `"\n\n"` and an all-whitespace result is normalised to `None`.

#### Exceptions

| Exception | When |
|---|---|
| `PdfExtractionError(RuntimeError)` | PDF endpoint returned an empty body |
| `requests.HTTPError` | API returned a non-2xx status (including 401 for legacy PDFs) |

---

### `src/assist_fetcher/__init__.py`

Re-exports all four public symbols:

```python
from assist_fetcher import DataFetcher, FetchedArtifact, ArtifactType, PdfExtractionError
```

---

### `src/assist_parser/requirement_parser.py`

**Role:** Prompt 4 — Logic Engine.  Parses the `articulations` list from a
`FetchedArtifact` into a flat list of `ArticulationObject` — one per row.

#### Public API

```python
from assist_parser import RequirementParser, ArticulationObject, CourseInfo, CourseGroup, LogicType, ParserError

parser = RequirementParser()
objects = parser.parse(artifact.result["articulations"])
```

| Symbol | Kind | Description |
|---|---|---|
| `RequirementParser` | class | Stateless parser; one method: `parse(articulations)` |
| `ArticulationObject` | dataclass | One parsed articulation row |
| `CourseInfo` | dataclass | A single course (sending or receiving) |
| `CourseGroup` | dataclass | One CC-side option (all courses within are AND-required) |
| `LogicType` | str enum | `Required`, `Series`, `Or`, `NoArticulation` |
| `ParserError` | exception | Row is missing required structural fields |

#### `ArticulationObject` dataclass

```python
@dataclass
class ArticulationObject:
    receiving_courses: list[CourseInfo]   # 1 for type="Course"; 2+ for type="Series"
    sending_groups:    list[CourseGroup]  # CC-side options (Or between groups)
    logic_type:        LogicType
    no_articulation_reason: str | None
```

#### `CourseInfo` dataclass

```python
@dataclass
class CourseInfo:
    course_id:     int    # courseIdentifierParentId
    course_title:  str
    course_number: str    # e.g. "1B" or "021B"
    prefix:        str    # e.g. "MATH" or "MAT"
    min_units:     float
    max_units:     float
```

#### `CourseGroup` dataclass

```python
@dataclass
class CourseGroup:
    courses: list[CourseInfo]   # all required together (And-series within the group)
```

#### Logic-type determination

`_determine_logic` resolves `LogicType` from group count and per-group course count:

```
noArticulationReason set, or no groups  →  NO_ARTICULATION
len(groups) > 1                         →  OR      (student picks one group)
len(groups[0].courses) > 1              →  SERIES  (one group; all CC courses required)
otherwise                               →  REQUIRED
```

OR and SERIES can combine: an `OR` row may contain groups that are themselves
series (multiple courses in one group).  `logic_type` captures the
between-group relationship; within-group course count captures the within-group
relationship.

The `courseGroupConjunctions` field from the API is not consumed — group count
alone is sufficient since all observed data uses `"Or"` between groups.

#### Receiving-side branching

| `articulation.type` | Receiving-course source |
|---|---|
| `"Course"` | `articulation.course` — single course dict |
| `"Series"` | `articulation.series.courses` — list of course dicts |

CS B.S. (De Anza → UC Davis, 2025-2026) has 18 `Course`-type and 2
`Series`-type rows.

#### Verified API structure (2026-03-07)

```
articulations[i]:
  templateCellId: "<uuid>"
  articulation:
    type: "Course" | "Series"
    course: { courseIdentifierParentId, courseTitle, courseNumber,
              prefix, minUnits, maxUnits, ... }       ← type="Course" only
    series:
      conjunction: "And"
      courses: [<course_dict>, ...]                   ← type="Series" only
    sendingArticulation:
      noArticulationReason: null | "<str>"
      items:                                          ← list of CourseGroups
        - courseConjunction: "And"
          items: [<course_dict>, ...]
          position: <int>
          type: "CourseGroup"
      courseGroupConjunctions:
        - groupConjunction: "Or" | "And"
          sendingCourseGroupBeginPosition: <int>
          sendingCourseGroupEndPosition:   <int>
```

#### Exceptions

| Exception | When |
|---|---|
| `ParserError(ValueError)` | Row is missing the `"articulation"` key |

---

### `src/assist_parser/__init__.py`

Re-exports all six public symbols:

```python
from assist_parser import (
    RequirementParser,
    ArticulationObject,
    CourseInfo,
    CourseGroup,
    LogicType,
    ParserError,
)
```

---

## Test suite

### `tests/conftest.py`

Two responsibilities:

1. **`sys.path` bootstrap** — inserts `<project-root>/src/` so all test files
   can import packages by name (`from assist_identity import …`) regardless of
   where pytest is invoked.
2. **Marker registration** — registers the `integration` marker to avoid
   pytest warnings and to allow selective skipping:
   ```
   pytest -m "not integration"   # unit tests only — no network required
   ```

The `__init__.py` files in `tests/`, `tests/unit/`, and `tests/integration/`
are required to prevent pytest from treating same-named files
(`test_agreement_finder.py` in both subdirectories) as the same module.

---

### `tests/unit/test_identity_manager.py`

17 tests for `AssistIdentityManager`.  All HTTP calls replaced with
`unittest.mock.MagicMock`.

| Class | Tests |
|---|---|
| `TestGetInstitutionId` | Exact, case-insensitive, substring, historical name, whitespace stripping |
| `TestGetInstitutionIdErrors` | Unknown name, fuzzy near-miss with suggestions, HTTP 5xx propagation |
| `TestGetAcademicYearId` | 2025-2026→76, 2024-2025→75, 2023-2024→74, whitespace tolerance |
| `TestGetAcademicYearIdErrors` | Malformed string, out-of-range year, HTTP 5xx propagation |

---

### `tests/unit/test_agreement_finder.py`

26 tests for `AssistAgreementFinder`.  Both endpoints mocked.

| Class | Tests |
|---|---|
| `TestGetCategoryCode` | Returns "major", returns "ge", case-insensitive label, missing category, error lists available |
| `TestListAgreements` | Correct count (4, not 5), "All Majors" excluded, `AgreementRecord` type, `artifact_id` extraction, key/artifact_id consistency |
| `TestFindAgreement` | Exact key, exact artifact_id, exact label, case-insensitive, whitespace, second major, single substring hit, correct `owner_institution_id` |
| `TestFindAgreementErrors` | Ambiguous with both labels in message, ambiguous hints at full label, no match, typo with suggestions, gibberish, missing category propagates, HTTP error on categories, HTTP error on agreements |

---

### `tests/unit/test_data_fetcher.py`

38 tests for `DataFetcher`.  All HTTP calls and pdfplumber replaced with mocks.

| Class | Tests |
|---|---|
| `TestIsLegacyKey` | Integer keys detected as legacy; path-format, UUID-only, empty string, partial path all detected as modern |
| `TestFetchRouting` | Modern key hits `Agreements` endpoint; legacy key hits `report` endpoint; neither hits the wrong one; `%2F` absent from URL |
| `TestJsonArtifact` | `result` populated, name correct, articulations/templateAssets present, key preserved, all PDF fields are `None` |
| `TestPdfArtifact` | `raw_bytes` populated, URL contains key, `pdf_text` populated when extracted, key preserved, `result` is `None` |
| `TestExtractPdfText` | Single-page extraction, multi-page double-newline join, `None` when pdfplumber missing, `None` for all-empty pages, `None` page text handled gracefully |
| `TestParseResultFields` | JSON-string fields parsed to list/dict, already-parsed lists left unchanged (identity check), scalar fields unchanged, end-to-end result has parsed lists |
| `TestErrors` | Empty PDF body raises `PdfExtractionError`, HTTP 404 on JSON path propagates, HTTP 401 on PDF path propagates |

---

### `tests/integration/test_assist_identity.py`

19 tests against the live ASSIST.org API.  `scope="module"` fixtures cache
the raw payloads so the suite makes exactly **two** outbound requests.

| Class | Tests |
|---|---|
| `TestInstitutionsSchema` | Non-empty list, every entry has `id`+`names`, unique IDs |
| `TestAcademicYearsSchema` | Non-empty list, every entry has `Id`+`FallYear`, years 2020-2025 present, unique IDs |
| `TestGetInstitutionIdLive` | Full names resolve (UC Davis=89, De Anza=113, Foothill=51), case-insensitive, substring, "UC Davis" abbreviation raises, nonsense raises |
| `TestGetAcademicYearIdLive` | 2025-2026→76, 2024-2025→75, round-trip spot-check on first 10 years, malformed raises, out-of-range raises |

---

### `tests/integration/test_agreement_finder.py`

19 tests against the live ASSIST.org API.  `scope="module"` fixtures cache
the categories and the full agreements list.

| Class | Tests |
|---|---|
| `TestCategoriesSchema` | Non-empty, every entry has `label`+`code`, "Major" present, code is lowercase |
| `TestAgreementsSchema` | 50+ records, all `AgreementRecord` instances, "All Majors" excluded, key format, UUID length, owner ID |
| `TestGetCategoryCodeLive` | Returns "major", missing label raises |
| `TestFindAgreementLive` | CS B.S. key pinned to `37adebfb-…`, artifact_id pinned, case-insensitive, record fields consistent |
| `TestFindAgreementLiveErrors` | "Biological Sciences" (A.B.+B.S.) raises `AmbiguousAgreementError`, unknown major raises, bad host raises network exception |

---

### `tests/integration/test_data_fetcher.py`

13 tests against the live ASSIST.org API.  One `scope="module"` fixture makes
a **single** outbound request; all tests share the cached response.

Only the JSON path is exercised here — the legacy PDF endpoint returns 401
for public access.  PDF branching is fully covered in the unit suite.

| Class | Tests |
|---|---|
| `TestArtifactTypeDetection` | Modern key detected as JSON (live); `_is_legacy_key` called directly for both types (offline) |
| `TestJsonResultSchema` | `result` is a dict, all eight expected keys present, PDF fields absent, key preserved |
| `TestJsonResultValues` | Name matches "Computer Science B.S.", type is "Major", articulations is non-empty list (post-deserialization), templateAssets is non-empty list, each articulation has `templateCellId` + `articulation`, each asset has `type` |

---

### `tests/unit/test_requirement_parser.py`

42 tests for `RequirementParser`.  All input is hand-constructed mock data
matching the verified live API structure.

| Class | Tests |
|---|---|
| `TestRequiredLogic` | `logic_type=REQUIRED`, receiving course fields, one sending group, sending course fields, no_articulation_reason is None |
| `TestSeriesLogic` | `logic_type=SERIES`, three CC courses in single group, course numbers correct, receiving course correct — covers the Prompt 4 unit-test goal |
| `TestOrLogic` | `logic_type=OR`, two groups produced, each group's course correct |
| `TestOrWithSeriesGroups` | OR between groups each containing a 2-course series; mirrors real MAT 021C/021D live data |
| `TestNoArticulation` | `logic_type=NO_ARTICULATION`, groups empty, reason preserved, receiving course still populated |
| `TestSeriesUcType` | `articulation.type="Series"` — two receiving courses, correct IDs, `logic_type=SERIES` |
| `TestMultipleRows` | Correct count, all `ArticulationObject` instances, logic types across mixed list, empty input returns empty |
| `TestEdgeCases` | Missing `articulation` key raises `ParserError`, empty groups, missing `sendingArticulation`, unknown type, missing `course` key, int units coerced to float, whitespace stripped from title |

---

### `tests/integration/test_requirement_parser.py`

20 tests against the live ASSIST.org API.  One `scope="module"` fixture
fetches and parses the CS B.S. artifact once; all tests share the result.

| Class | Tests |
|---|---|
| `TestSchema` | Returns list, count matches raw articulations (20), all `ArticulationObject` instances, every `logic_type` valid, `receiving_courses` and `sending_groups` are lists |
| `TestLogicTypeDistribution` | At least one REQUIRED, at least one OR, NO_ARTICULATION objects have empty groups, REQUIRED objects have exactly one group/course, OR objects have multiple groups |
| `TestReceivingCourses` | 18 single-receiving rows, 2 multi-receiving rows, each multi-receiving has exactly 2 courses, MAT 021C+021D pinned, all titles non-empty, all units positive |
| `TestSendingCourses` | All prefixes non-empty, all units positive, SERIES-logic groups have multiple courses |

---

## Known IDs (De Anza → UC Davis, 2025-2026)

| Description | Value |
|---|---|
| Receiving institution (UC Davis) | `89` |
| Sending institution (De Anza College) | `113` |
| Academic year 2025-2026 | `76` |
| Computer Science B.S. key | `76/113/to/89/Major/37adebfb-6deb-4e42-34ac-08ddb349963e` |
| Computer Science B.S. artifact_id | `37adebfb-6deb-4e42-34ac-08ddb349963e` |
| Other verified IDs | Foothill College=51, UCLA=117 |

---

## Running the tests

```bash
# Unit tests only (no network required, fast)
pytest tests/unit/ -v

# Integration tests (requires internet)
pytest tests/integration/ -v

# Full suite
pytest tests/ -v

# Skip integration in CI
pytest tests/ -m "not integration"
```

---

## Pipeline position

```
Prompt 1  AssistIdentityManager   →  resolves names to integer IDs
Prompt 2  AssistAgreementFinder   →  resolves IDs + major name to key/artifact_id
Prompt 3  DataFetcher             →  fetches and normalises the raw artifact
Prompt 4  RequirementParser       →  parses articulations into ArticulationObjects
Prompt 5  assist_scraper.py       →  orchestrates pipeline, outputs JSON/Markdown
```

Data flows between Prompt 3 and Prompt 4 via `FetchedArtifact.result`:

```python
artifact = DataFetcher().fetch(agreement_record.key)
objects  = RequirementParser().parse(artifact.result["articulations"])

# Each ArticulationObject has:
#   .receiving_courses  → list[CourseInfo]   (UC side)
#   .sending_groups     → list[CourseGroup]  (CC side options)
#   .logic_type         → LogicType          (REQUIRED / SERIES / OR / NO_ARTICULATION)
```

`artifact.result["articulations"]` arrives from the API as a double-encoded
JSON string and is deserialised by `DataFetcher._parse_result_fields` before
being stored, so `RequirementParser` always receives a plain Python list.
