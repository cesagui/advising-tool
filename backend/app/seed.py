"""Seed the database with De Anza -> UC Davis CS articulation data."""
import os
from app.models import (
    Base, engine, SessionLocal,
    School, Major, Course, Articulation, Requirement, Prerequisite,
)


def seed():
    # Ensure we create DB in the backend directory
    os.chdir(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    db = SessionLocal()

    # --- Schools ---
    de_anza = School(id=1, name="De Anza College", type="cc")
    uc_davis = School(id=2, name="UC Davis", type="university")
    db.add_all([de_anza, uc_davis])

    # --- Major ---
    cs_major = Major(id=1, name="Computer Science", university_id=2)
    db.add(cs_major)

    # --- UC Davis courses (what the student needs to satisfy) ---
    ucd_courses = {
        "ECS 36A": ("Programming & Problem Solving", 4),
        "ECS 36B": ("Software Development & OOP", 4),
        "ECS 36C": ("Data Structures & Algorithms", 4),
        "MAT 21A": ("Calculus I", 4),
        "MAT 21B": ("Calculus II", 4),
        "MAT 21C": ("Calculus III", 4),
        "MAT 21D": ("Multivariable Calculus", 4),
        "MAT 22A": ("Linear Algebra", 3),
        "PHY 9A": ("Classical Physics I", 5),
        "PHY 9B": ("Classical Physics II", 5),
        "PHY 9C": ("Classical Physics III", 5),
        "ENL 3": ("English Composition", 4),
        "CMN 1": ("Public Speaking", 4),
        "STA 32": ("Probability & Statistics", 4),
        "GE-AH": ("Arts & Humanities Elective", 4),
        "GE-SS1": ("Social Science Elective 1", 4),
        "GE-SS2": ("Social Science Elective 2", 4),
        "GE-SL": ("Science & Lab Elective", 4),
    }
    ucd_objs = {}
    cid = 100
    for code, (name, units) in ucd_courses.items():
        c = Course(id=cid, school_id=2, code=code, name=name, units=units)
        ucd_objs[code] = c
        db.add(c)
        cid += 1

    # --- De Anza courses (what the student actually takes) ---
    da_courses = {
        "CIS 22A": ("Beginning Programming Methodologies in C++", 4.5),
        "CIS 22B": ("Intermediate Programming Methodologies in C++", 4.5),
        "CIS 22C": ("Data Abstraction and Structures", 4.5),
        "MATH 1A": ("Calculus I", 5),
        "MATH 1B": ("Calculus II", 5),
        "MATH 1C": ("Calculus III", 5),
        "MATH 1D": ("Calculus IV", 5),
        "MATH 22": ("Linear Algebra", 5),
        "PHYS 4A": ("Physics for Scientists & Engineers I", 6),
        "PHYS 4B": ("Physics for Scientists & Engineers II", 6),
        "PHYS 4C": ("Physics for Scientists & Engineers III", 6),
        "EWRT 1A": ("English Composition", 5),
        "COMM 10": ("Public Speaking", 5),
        "MATH 10": ("Elementary Statistics", 5),
        "HUMI 1": ("Introduction to Humanities", 4),
        "SOC 1": ("Introduction to Sociology", 4),
        "POLI 1": ("Introduction to Political Science", 4),
        "BIOL 6A": ("Cell & Molecular Biology", 5),
    }
    da_objs = {}
    cid = 200
    for code, (name, units) in da_courses.items():
        c = Course(id=cid, school_id=1, code=code, name=name, units=units)
        da_objs[code] = c
        db.add(c)
        cid += 1

    # --- Articulations (De Anza course -> UC Davis equivalent) ---
    artic_map = {
        "CIS 22A": "ECS 36A",
        "CIS 22B": "ECS 36B",
        "CIS 22C": "ECS 36C",
        "MATH 1A": "MAT 21A",
        "MATH 1B": "MAT 21B",
        "MATH 1C": "MAT 21C",
        "MATH 1D": "MAT 21D",
        "MATH 22": "MAT 22A",
        "PHYS 4A": "PHY 9A",
        "PHYS 4B": "PHY 9B",
        "PHYS 4C": "PHY 9C",
        "EWRT 1A": "ENL 3",
        "COMM 10": "CMN 1",
        "MATH 10": "STA 32",
        "HUMI 1": "GE-AH",
        "SOC 1": "GE-SS1",
        "POLI 1": "GE-SS2",
        "BIOL 6A": "GE-SL",
    }
    aid = 1
    for da_code, ucd_code in artic_map.items():
        db.add(Articulation(
            id=aid, cc_course_id=da_objs[da_code].id,
            university_course_id=ucd_objs[ucd_code].id, major_id=1
        ))
        aid += 1

    # --- Requirements for CS major at UC Davis ---
    major_prep = ["ECS 36A", "ECS 36B", "ECS 36C",
                  "MAT 21A", "MAT 21B", "MAT 21C", "MAT 21D", "MAT 22A",
                  "PHY 9A", "PHY 9B", "PHY 9C", "STA 32"]
    ge_reqs = ["ENL 3", "CMN 1", "GE-AH", "GE-SS1", "GE-SS2", "GE-SL"]

    rid = 1
    for code in major_prep:
        db.add(Requirement(
            id=rid, major_id=1, university_course_id=ucd_objs[code].id,
            category="major_prep", required=True
        ))
        rid += 1
    for code in ge_reqs:
        db.add(Requirement(
            id=rid, major_id=1, university_course_id=ucd_objs[code].id,
            category="ge", required=True
        ))
        rid += 1

    # --- Prerequisites (De Anza course prereq chains) ---
    prereq_chains = [
        ("MATH 1B", "MATH 1A"),
        ("MATH 1C", "MATH 1B"),
        ("MATH 1D", "MATH 1C"),
        ("MATH 22", "MATH 1B"),
        ("CIS 22B", "CIS 22A"),
        ("CIS 22C", "CIS 22B"),
        ("PHYS 4A", "MATH 1A"),
        ("PHYS 4B", "PHYS 4A"),
        ("PHYS 4C", "PHYS 4B"),
        ("MATH 10", "MATH 1A"),
    ]
    pid = 1
    for course_code, prereq_code in prereq_chains:
        db.add(Prerequisite(
            id=pid, course_id=da_objs[course_code].id,
            prereq_course_id=da_objs[prereq_code].id
        ))
        pid += 1

    db.commit()
    db.close()
    print("Database seeded successfully!")


if __name__ == "__main__":
    seed()
