from fastapi import APIRouter
from app.assist_client import get_schools_grouped, fetch_agreements

router = APIRouter()


@router.get("/schools")
def list_schools():
    return get_schools_grouped()


@router.get("/majors")
def list_majors(cc_id: int, university_id: int):
    agreements = fetch_agreements(cc_id, university_id)
    return [{"key": a["key"], "name": a["label"]} for a in agreements]
