import json
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ....core.database import get_db
from ....core.security import get_current_user
from ....models import (
    StudentProfile,
    SupportTicket,
    TimetableEntry,
    UniversityNotice,
    User,
    UserDocument,
)
from ....services.academic import (
    build_academic_plan,
    calculate_cgpa,
    list_academic_programs,
)
from .productivity import detect_timetable_conflicts

router = APIRouter(prefix="/academic", tags=["academic"])


class StudentProfilePayload(BaseModel):
    department: str | None = Field(default=None, max_length=120)
    program: str | None = Field(default=None, max_length=160)
    current_semester: int | None = Field(default=None, ge=1, le=20)
    completed_credits: float | None = Field(default=None, ge=0.0, le=300.0)
    completed_courses: list[str] = Field(default_factory=list)
    current_cgpa: float | None = Field(default=None, ge=0.0, le=4.0)


class AcademicPlanRequest(BaseModel):
    program: str = Field(min_length=1, max_length=160)
    completed_credits: float = Field(default=0.0, ge=0.0, le=300.0)
    current_semester: int = Field(default=1, ge=1, le=20)
    credits_per_semester: float = Field(default=12.0, ge=3.0, le=24.0)
    current_cgpa: float | None = Field(default=None, ge=0.0, le=4.0)


class CourseGradeInput(BaseModel):
    course_code: str = Field(default="", max_length=32)
    credits: float = Field(gt=0.0, le=12.0)
    grade_point: float = Field(ge=0.0, le=4.0)


class CgpaRequest(BaseModel):
    courses: list[CourseGradeInput] = Field(min_length=1, max_length=20)
    prior_credits: float = Field(default=0.0, ge=0.0, le=300.0)
    prior_cgpa: float | None = Field(default=None, ge=0.0, le=4.0)


@router.get("/programs")
async def get_academic_programs() -> dict:
    return {"programs": list_academic_programs()}


@router.get("/profile")
async def get_profile(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    profile = await session.scalar(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    )
    if profile is None:
        return {
            "department": None,
            "program": None,
            "current_semester": None,
            "completed_credits": None,
            "completed_courses": [],
            "current_cgpa": None,
            "note": "Self-reported profile only; EU-AI is not connected to Eastern University ERP.",
        }
    try:
        courses = json.loads(profile.completed_courses_json or "[]")
        if not isinstance(courses, list):
            courses = []
    except ValueError:
        courses = []
    return {
        "department": profile.department,
        "program": profile.program,
        "current_semester": profile.current_semester,
        "completed_credits": profile.completed_credits,
        "completed_courses": courses,
        "current_cgpa": profile.current_cgpa,
        "note": "Self-reported profile only; EU-AI is not connected to Eastern University ERP.",
    }


@router.put("/profile")
async def upsert_profile(
    payload: StudentProfilePayload,
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    profile = await session.scalar(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    )
    cleaned_courses = [c.strip().upper() for c in payload.completed_courses if c.strip()]
    if profile is None:
        profile = StudentProfile(
            user_id=current_user.id,
            department=payload.department,
            program=payload.program,
            current_semester=payload.current_semester,
            completed_credits=payload.completed_credits,
            completed_courses_json=json.dumps(cleaned_courses),
            current_cgpa=payload.current_cgpa,
        )
        session.add(profile)
    else:
        profile.department = payload.department
        profile.program = payload.program
        profile.current_semester = payload.current_semester
        profile.completed_credits = payload.completed_credits
        profile.completed_courses_json = json.dumps(cleaned_courses)
        profile.current_cgpa = payload.current_cgpa
    await session.commit()
    return {
        "department": profile.department,
        "program": profile.program,
        "current_semester": profile.current_semester,
        "completed_credits": profile.completed_credits,
        "completed_courses": cleaned_courses,
        "current_cgpa": profile.current_cgpa,
        "note": "Self-reported profile saved.",
    }


@router.post("/plan")
async def post_academic_plan(payload: AcademicPlanRequest) -> dict:
    try:
        return build_academic_plan(
            payload.program,
            completed_credits=payload.completed_credits,
            current_semester=payload.current_semester,
            credits_per_semester=payload.credits_per_semester,
            current_cgpa=payload.current_cgpa,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/cgpa")
async def post_cgpa_calc(payload: CgpaRequest) -> dict:
    return calculate_cgpa(
        [course.model_dump() for course in payload.courses],
        prior_credits=payload.prior_credits,
        prior_cgpa=payload.prior_cgpa,
    )


@router.get("/dashboard")
async def get_student_dashboard(
    current_user: Annotated[User, Depends(get_current_user)],
    session: Annotated[AsyncSession, Depends(get_db)],
) -> dict:
    profile = await session.scalar(
        select(StudentProfile).where(StudentProfile.user_id == current_user.id)
    )
    timetable_rows = (
        await session.scalars(
            select(TimetableEntry).where(TimetableEntry.user_id == current_user.id)
        )
    ).all()
    doc_count = await session.scalar(
        select(func.count())
        .select_from(UserDocument)
        .where(UserDocument.user_id == current_user.id)
    )
    open_ticket_count = await session.scalar(
        select(func.count())
        .select_from(SupportTicket)
        .where(
            SupportTicket.user_id == current_user.id,
            SupportTicket.status != "resolved",
        )
    )
    total_ticket_count = await session.scalar(
        select(func.count())
        .select_from(SupportTicket)
        .where(SupportTicket.user_id == current_user.id)
    )
    notices = (
        await session.scalars(
            select(UniversityNotice)
            .order_by(UniversityNotice.created_at.desc())
            .limit(5)
        )
    ).all()

    timetable_items = [
        {
            "id": str(r.id),
            "course_code": r.course_code,
            "course_title": r.course_title,
            "day_of_week": r.day_of_week,
            "start_time": r.start_time,
            "end_time": r.end_time,
            "room": r.room,
        }
        for r in timetable_rows
    ]
    conflicts = detect_timetable_conflicts(timetable_items)

    plan = None
    if profile and profile.program:
        try:
            plan = build_academic_plan(
                profile.program,
                completed_credits=float(profile.completed_credits or 0.0),
                current_semester=int(profile.current_semester or 1),
                credits_per_semester=12.0,
                current_cgpa=profile.current_cgpa,
            )
        except ValueError:
            plan = None

    return {
        "student": {
            "full_name": current_user.full_name,
            "student_id": current_user.student_id,
            "email": current_user.email,
            "role": current_user.role.value,
        },
        "profile": {
            "department": profile.department if profile else None,
            "program": profile.program if profile else None,
            "current_semester": profile.current_semester if profile else None,
            "completed_credits": profile.completed_credits if profile else None,
            "current_cgpa": profile.current_cgpa if profile else None,
        },
        "academic_plan": plan,
        "timetable": timetable_items,
        "timetable_conflicts": conflicts,
        "uploaded_document_count": doc_count or 0,
        "open_ticket_count": open_ticket_count or 0,
        "total_ticket_count": total_ticket_count or 0,
        "recent_notices": [
            {
                "id": str(n.id),
                "title": n.title,
                "category": n.category,
                "published_date": n.published_date,
                "event_date": n.event_date,
            }
            for n in notices
        ],
        "disclaimer": "Self-reported academic data only — EU-AI is not connected to Eastern University ERP or Registrar records.",
    }
