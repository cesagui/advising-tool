import json
from datetime import datetime
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from app.models import get_db, CachedAgreement, School, Major, Course, Articulation, Requirement, init_db
from app.assist_client import fetch_articulation
from app.planner import generate_plan

router = APIRouter()


class PlanRequest(BaseModel):
    cc_assist_id: int
    uni_assist_id: int
    agreement_key: str
    major_name: str
    years: int  # 1-3


def _populate_from_assist(db: Session, key: str, cc_assist_id: int, uni_assist_id: int, major_name: str):
    """Fetch articulation from ASSIST, populate DB tables, cache result."""
    cached = db.query(CachedAgreement).filter(CachedAgreement.assist_key == key).first()
    if cached:
        data = json.loads(cached.data)
        return data["major_id"]

    parsed = fetch_articulation(key)

    cc = db.query(School).filter(School.assist_id == cc_assist_id).first()
    if not cc:
        cc = School(name=f"CC-{cc_assist_id}", type="cc", assist_id=cc_assist_id)
        db.add(cc)
        db.flush()

    uni = db.query(School).filter(School.assist_id == uni_assist_id).first()
    if not uni:
        uni = School(name=f"Uni-{uni_assist_id}", type="university", assist_id=uni_assist_id)
        db.add(uni)
        db.flush()

    major = Major(name=major_name, university_id=uni.id, assist_key=key)
    db.add(major)
    db.flush()

    uni_course_objs = {}
    for code, info in parsed["uni_courses"].items():
        c = Course(school_id=uni.id, code=code, name=info["title"], units=info["units"])
        db.add(c)
        db.flush()
        uni_course_objs[code] = c
        db.add(Requirement(
            major_id=major.id, university_course_id=c.id,
            category="major_prep", required=True
        ))

    cc_course_objs = {}
    for code, info in parsed["cc_courses"].items():
        c = Course(school_id=cc.id, code=code, name=info["title"], units=info["units"])
        db.add(c)
        db.flush()
        cc_course_objs[code] = c

    for mapping in parsed["articulations"]:
        uni_code = mapping["uni_course"]
        uni_course = uni_course_objs.get(uni_code)
        if not uni_course:
            continue
        for alt_group in mapping["cc_alternatives"]:
            for cc_code in alt_group:
                cc_course = cc_course_objs.get(cc_code)
                if cc_course:
                    db.add(Articulation(
                        cc_course_id=cc_course.id,
                        university_course_id=uni_course.id,
                        major_id=major.id
                    ))
            break  # use first alternative group only

    cache_data = {"major_id": major.id}
    db.add(CachedAgreement(assist_key=key, data=json.dumps(cache_data), fetched_at=datetime.utcnow()))
    db.commit()
    return major.id


@router.post("/generate-plan")
def create_plan(req: PlanRequest, db: Session = Depends(get_db)):
    init_db()
    major_id = _populate_from_assist(db, req.agreement_key, req.cc_assist_id, req.uni_assist_id, req.major_name)

    cc = db.query(School).filter(School.assist_id == req.cc_assist_id).first()
    uni = db.query(School).filter(School.assist_id == req.uni_assist_id).first()

    plan = generate_plan(db, cc.id, uni.id, major_id, req.years)
    return plan
