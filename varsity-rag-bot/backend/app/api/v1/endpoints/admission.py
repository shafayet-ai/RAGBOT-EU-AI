from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ....services.admission import check_admission_eligibility

router = APIRouter(prefix="/admission", tags=["admission"])


class AdmissionCheckRequest(BaseModel):
    program: str = Field(min_length=1, max_length=160)
    education_track: Literal["ssc_hsc", "english_medium", "diploma", "graduate"] = "ssc_hsc"
    ssc_gpa: float | None = Field(default=None, ge=0.0, le=5.0)
    hsc_gpa: float | None = Field(default=None, ge=0.0, le=5.0)
    diploma_cgpa: float | None = Field(default=None, ge=0.0, le=4.0)
    o_level_subjects: int | None = Field(default=None, ge=0, le=15)
    a_level_subjects: int | None = Field(default=None, ge=0, le=10)
    grade_b_or_above_count: int | None = Field(default=None, ge=0, le=15)
    grade_c_or_above_count: int | None = Field(default=None, ge=0, le=15)
    has_physics_and_math: bool = False
    science_background: bool = False
    chemistry_gpa: float | None = Field(default=None, ge=0.0, le=5.0)
    biology_gpa: float | None = Field(default=None, ge=0.0, le=5.0)
    physics_gpa: float | None = Field(default=None, ge=0.0, le=5.0)
    math_gpa: float | None = Field(default=None, ge=0.0, le=5.0)
    bachelor_cgpa: float | None = Field(default=None, ge=0.0, le=4.0)
    bachelor_marks_percent: float | None = Field(default=None, ge=0.0, le=100.0)
    has_four_year_honors: bool = False
    work_experience_years: float = Field(default=0.0, ge=0.0, le=50.0)
    freedom_fighter_ward: bool = False


@router.post("/check")
async def post_admission_check(payload: AdmissionCheckRequest) -> dict:
    return check_admission_eligibility(**payload.model_dump())
