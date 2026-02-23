from sqlalchemy import create_engine, Column, Integer, String, Boolean, ForeignKey, Float, Text, DateTime
from sqlalchemy.orm import declarative_base, relationship, sessionmaker
from datetime import datetime

DATABASE_URL = "sqlite:///data.db"

engine = create_engine(DATABASE_URL, echo=False)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


class School(Base):
    __tablename__ = "schools"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)  # "cc" or "university"
    assist_id = Column(Integer, unique=True, nullable=True)
    courses = relationship("Course", back_populates="school")


class Major(Base):
    __tablename__ = "majors"
    id = Column(Integer, primary_key=True)
    name = Column(String, nullable=False)
    university_id = Column(Integer, ForeignKey("schools.id"), nullable=False)
    assist_key = Column(String, nullable=True)
    university = relationship("School")
    requirements = relationship("Requirement", back_populates="major")


class Course(Base):
    __tablename__ = "courses"
    id = Column(Integer, primary_key=True)
    school_id = Column(Integer, ForeignKey("schools.id"), nullable=False)
    code = Column(String, nullable=False)
    name = Column(String, nullable=False)
    units = Column(Float, nullable=False, default=4.0)
    school = relationship("School", back_populates="courses")


class Articulation(Base):
    __tablename__ = "articulations"
    id = Column(Integer, primary_key=True)
    cc_course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    university_course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=False)
    cc_course = relationship("Course", foreign_keys=[cc_course_id])
    university_course = relationship("Course", foreign_keys=[university_course_id])


class Requirement(Base):
    __tablename__ = "requirements"
    id = Column(Integer, primary_key=True)
    major_id = Column(Integer, ForeignKey("majors.id"), nullable=False)
    university_course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    category = Column(String, nullable=False)  # "major_prep", "ge"
    required = Column(Boolean, default=True)
    major = relationship("Major", back_populates="requirements")
    university_course = relationship("Course")


class Prerequisite(Base):
    __tablename__ = "prerequisites"
    id = Column(Integer, primary_key=True)
    course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    prereq_course_id = Column(Integer, ForeignKey("courses.id"), nullable=False)
    course = relationship("Course", foreign_keys=[course_id])
    prereq = relationship("Course", foreign_keys=[prereq_course_id])


class CachedAgreement(Base):
    __tablename__ = "cached_agreements"
    assist_key = Column(String, primary_key=True)
    data = Column(Text, nullable=False)  # JSON blob
    fetched_at = Column(DateTime, default=datetime.utcnow)


def init_db():
    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
