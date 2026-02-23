"""ASSIST.org API client with caching."""
import json
import time
import urllib.request
from datetime import datetime

# In-memory cache for institutions (rarely changes)
_institutions_cache = None
_institutions_cache_time = 0
_CACHE_TTL = 3600  # 1 hour

CURRENT_YEAR_ID = 76  # 2025-2026

BASE = "https://assist.org/api"


def _get_json(url: str):
    """Fetch JSON from a URL."""
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode())


def fetch_institutions():
    """Return all institutions from ASSIST, cached in memory."""
    global _institutions_cache, _institutions_cache_time
    now = time.time()
    if _institutions_cache and (now - _institutions_cache_time) < _CACHE_TTL:
        return _institutions_cache
    data = _get_json(f"{BASE}/institutions")
    _institutions_cache = data
    _institutions_cache_time = now
    return data


def get_schools_grouped():
    """Return institutions grouped by type."""
    institutions = fetch_institutions()
    ccs = []
    universities = []
    for inst in institutions:
        names = inst.get("names", [])
        name = next((n["name"] for n in names if not n.get("hideInList")), None)
        if not name and names:
            name = names[0]["name"]
        if not name:
            continue
        entry = {"id": inst["id"], "name": name}
        if inst.get("isCommunityCollege") or inst.get("category") == 2:
            ccs.append(entry)
        else:
            universities.append(entry)
    ccs.sort(key=lambda x: x["name"])
    universities.sort(key=lambda x: x["name"])
    return {"community_colleges": ccs, "universities": universities}


def fetch_agreements(cc_id: int, uni_id: int, year_id: int = CURRENT_YEAR_ID):
    """Fetch available majors/agreements for a CC→University pair."""
    url = (
        f"{BASE}/agreements?"
        f"receivingInstitutionId={uni_id}"
        f"&sendingInstitutionId={cc_id}"
        f"&academicYearId={year_id}"
        f"&categoryCode=major"
    )
    data = _get_json(url)
    reports = data.get("reports", [])
    return [{"label": r["label"], "key": r["key"]} for r in reports]


def fetch_articulation(key: str):
    """Fetch and parse an articulation agreement from ASSIST.

    Returns dict with:
      - uni_courses: dict of code -> {code, title, units}
      - cc_courses: dict of code -> {code, title, units}
      - articulations: list of {uni_course, cc_alternatives: [[cc_code, ...]]}
    """
    url = f"{BASE}/articulation/Agreements?Key={key}"
    data = _get_json(url)
    result = data.get("result", data) if isinstance(data, dict) else data

    artics_raw = result.get("articulations", "[]")
    if isinstance(artics_raw, str):
        artics_list = json.loads(artics_raw)
    else:
        artics_list = artics_raw

    uni_courses = {}
    cc_courses = {}
    articulation_map = []

    for entry in artics_list:
        artic = entry.get("articulation", entry)

        uni_c = artic.get("course", {})
        if not uni_c:
            continue
        prefix = uni_c.get("prefix", "")
        number = uni_c.get("courseNumber", "")
        uni_code = f"{prefix} {number}".strip()
        if not uni_code:
            continue
        uni_courses[uni_code] = {
            "code": uni_code,
            "title": uni_c.get("courseTitle", ""),
            "units": uni_c.get("minUnits", 0) or uni_c.get("maxUnits", 0) or 4,
        }

        sending = artic.get("sendingArticulation", {})
        if not sending:
            articulation_map.append({"uni_course": uni_code, "cc_alternatives": []})
            continue

        alternatives = []
        groups = sending.get("items", [])
        for group in groups:
            group_courses = []
            items = group.get("items", [])
            for item in items:
                cc_prefix = item.get("prefix", "")
                cc_number = item.get("courseNumber", "")
                cc_code = f"{cc_prefix} {cc_number}".strip()
                if not cc_code:
                    continue
                cc_courses[cc_code] = {
                    "code": cc_code,
                    "title": item.get("courseTitle", ""),
                    "units": item.get("minUnits", 0) or item.get("maxUnits", 0) or 4,
                }
                group_courses.append(cc_code)
            if group_courses:
                alternatives.append(group_courses)

        articulation_map.append({
            "uni_course": uni_code,
            "cc_alternatives": alternatives,
        })

    return {
        "uni_courses": uni_courses,
        "cc_courses": cc_courses,
        "articulations": articulation_map,
    }
