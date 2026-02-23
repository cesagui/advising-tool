"""Plan generation algorithm: topological sort + greedy semester scheduling."""
from collections import defaultdict, deque
from sqlalchemy.orm import Session
from app.models import Articulation, Requirement, Prerequisite, Course


QUARTERS = ["Fall", "Winter", "Spring"]
SEMESTERS = ["Fall", "Spring"]
MAX_UNITS = 16


def generate_plan(db: Session, cc_id: int, university_id: int, major_id: int, years: int):
    """Generate a term-by-term course plan."""

    # 1. Get all requirements for this major
    requirements = db.query(Requirement).filter(Requirement.major_id == major_id).all()
    uni_course_ids = [r.university_course_id for r in requirements]
    req_categories = {r.university_course_id: r.category for r in requirements}

    # 2. Find CC equivalents via articulations
    articulations = (
        db.query(Articulation)
        .filter(
            Articulation.major_id == major_id,
            Articulation.university_course_id.in_(uni_course_ids),
        )
        .all()
    )

    cc_to_uni = {a.cc_course_id: a.university_course_id for a in articulations}
    cc_course_ids = list(cc_to_uni.keys())

    if not cc_course_ids:
        return {"semesters": [], "total_courses": 0, "total_required": 0, "unscheduled": []}

    # 3. Load CC courses
    cc_courses = {c.id: c for c in db.query(Course).filter(Course.id.in_(cc_course_ids)).all()}

    # 4. Build prerequisite graph
    prereqs = (
        db.query(Prerequisite)
        .filter(Prerequisite.course_id.in_(cc_course_ids))
        .all()
    )
    graph = defaultdict(list)
    in_degree = defaultdict(int)
    prereq_set = set()
    for cid in cc_course_ids:
        in_degree[cid] = 0
    for p in prereqs:
        if p.prereq_course_id in cc_courses:
            graph[p.prereq_course_id].append(p.course_id)
            in_degree[p.course_id] += 1
            prereq_set.add((p.prereq_course_id, p.course_id))

    # 5. Topological sort (Kahn's algorithm)
    queue = deque([cid for cid in cc_course_ids if in_degree[cid] == 0])
    topo_order = []
    while queue:
        node = queue.popleft()
        topo_order.append(node)
        for neighbor in graph[node]:
            in_degree[neighbor] -= 1
            if in_degree[neighbor] == 0:
                queue.append(neighbor)

    # 6. Greedy scheduling into terms
    terms = QUARTERS
    total_terms = years * len(terms)
    semesters = []
    scheduled = set()

    # Build uni course code lookup
    uni_course_codes = {}
    for cc_id_val, uni_id_val in cc_to_uni.items():
        uni_c = db.query(Course).filter(Course.id == uni_id_val).first()
        if uni_c:
            uni_course_codes[cc_id_val] = uni_c.code

    for term_idx in range(total_terms):
        year_num = (term_idx // len(terms)) + 1
        term_name = terms[term_idx % len(terms)]
        term_courses = []
        term_units = 0

        for cid in topo_order:
            if cid in scheduled:
                continue
            course = cc_courses.get(cid)
            if not course:
                continue
            prereqs_met = all(
                prereq_id in scheduled
                for prereq_id, dep_id in prereq_set
                if dep_id == cid
            )
            if not prereqs_met:
                continue
            if term_units + course.units > MAX_UNITS:
                continue
            term_courses.append(cid)
            term_units += course.units

        for cid in term_courses:
            scheduled.add(cid)

        if term_courses:
            semesters.append({
                "year": f"Year {year_num}",
                "quarter": term_name,
                "courses": [
                    {
                        "code": cc_courses[cid].code,
                        "name": cc_courses[cid].name,
                        "units": cc_courses[cid].units,
                        "category": req_categories.get(cc_to_uni[cid], "other"),
                        "satisfies": uni_course_codes.get(cid, ""),
                    }
                    for cid in term_courses
                ],
                "total_units": term_units,
            })

    return {
        "semesters": semesters,
        "total_courses": len(scheduled),
        "total_required": len(cc_course_ids),
        "unscheduled": [
            cc_courses[cid].code for cid in cc_course_ids if cid not in scheduled
        ],
    }
