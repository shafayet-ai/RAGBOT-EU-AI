"""Verified Eastern University academic planning, CGPA, and standing calculator."""

from __future__ import annotations

import math
from .tuition import load_program_tuitions

MIN_GOOD_STANDING_GPA = 2.50

PROGRAM_SEMESTERS: dict[str, int] = {
    "B.Sc. in CSE": 12,
    "B.Sc. in EEE": 12,
    "B.Sc. in Civil Engineering": 12,
    "Bachelor of Pharmacy": 8,
    "LL.B. (Hons.)": 12,
    "BBA": 12,
    "BBA in IFBI": 12,
    "B.A. (Hons.) in English": 12,
    "LL.M. (LL.B Graduates)": 3,
    "MBA (Regular)": 6,
    "EMBA": 4,
    "M.A. in ELL (English Graduate)": 3,
}


def list_academic_programs() -> list[dict]:
    result = []
    for prog in load_program_tuitions():
        result.append(
            {
                "name": prog.name,
                "level": prog.level,
                "required_credits": prog.credit_hours,
                "standard_semesters": PROGRAM_SEMESTERS.get(
                    prog.name, 12 if prog.level == "undergraduate" else 4
                ),
                "min_good_standing_gpa": MIN_GOOD_STANDING_GPA,
            }
        )
    return result


def evaluate_academic_standing(gpa: float | None) -> dict:
    if gpa is None:
        return {
            "status": "unknown",
            "summary": "Enter your GPA/CGPA to check Eastern University academic standing (minimum 2.50 required for good standing).",
            "sgpa_waiver_tier": None,
        }
    if gpa >= 3.85:
        waiver_tier = "30% SGPA semester waiver (SGPA 3.85–4.00, Undergraduate)"
    elif gpa >= 3.70:
        waiver_tier = "20% SGPA semester waiver (SGPA 3.70–3.84, Undergraduate)"
    elif gpa >= 3.50:
        waiver_tier = "10% SGPA semester waiver (SGPA 3.50–3.69, Undergraduate)"
    else:
        waiver_tier = None

    if gpa >= MIN_GOOD_STANDING_GPA:
        return {
            "status": "good_standing",
            "summary": f"Good academic standing (GPA {gpa:.2f} meets EU's minimum 2.50 threshold).",
            "sgpa_waiver_tier": waiver_tier,
        }
    return {
        "status": "probation_risk",
        "summary": (
            f"Below EU's 2.50 minimum good-standing threshold (GPA {gpa:.2f}). "
            "Per EU Academic Standing policy, students below 2.50 are placed on probation and given up to two semesters to raise their GPA."
        ),
        "sgpa_waiver_tier": None,
    }


def build_academic_plan(
    program_name: str,
    *,
    completed_credits: float = 0.0,
    current_semester: int = 1,
    credits_per_semester: float = 12.0,
    current_cgpa: float | None = None,
) -> dict:
    programs = list_academic_programs()
    matched = next(
        (p for p in programs if p["name"].casefold() == program_name.strip().casefold()),
        None,
    )
    if matched is None:
        raise ValueError(f"Unknown program: {program_name}")

    required = float(matched["required_credits"])
    completed = max(0.0, min(completed_credits, required))
    remaining = max(0.0, round(required - completed, 2))
    pace = max(3.0, credits_per_semester)
    estimated_semesters_left = int(math.ceil(remaining / pace)) if remaining > 0 else 0
    progress_percent = round((completed / required) * 100.0, 1) if required > 0 else 0.0
    standing = evaluate_academic_standing(current_cgpa)

    return {
        "program": matched["name"],
        "level": matched["level"],
        "required_credits": int(required),
        "completed_credits": completed,
        "remaining_credits": remaining,
        "progress_percent": progress_percent,
        "current_semester": current_semester,
        "standard_semesters": matched["standard_semesters"],
        "credits_per_semester": pace,
        "estimated_semesters_remaining": estimated_semesters_left,
        "standing": standing,
        "course_catalog_available": False,
        "course_catalog_note": (
            "Detailed course-by-course prerequisite mapping requires the official semester-wise "
            "curriculum PDF (e.g., CSE.pdf) to be uploaded by an administrator. "
            "No course codes or prerequisites are fabricated."
        ),
        "disclaimer": (
            "This plan uses self-reported profile data and Eastern University's published program credit "
            "requirements. EU-AI does not access private ERP or Registrar student records."
        ),
    }


def calculate_cgpa(
    courses: list[dict],
    *,
    prior_credits: float = 0.0,
    prior_cgpa: float | None = None,
) -> dict:
    semester_credits = sum(float(c["credits"]) for c in courses)
    semester_points = sum(float(c["credits"]) * float(c["grade_point"]) for c in courses)
    semester_gpa = (
        round(semester_points / semester_credits, 2) if semester_credits > 0 else 0.0
    )

    total_credits = semester_credits + max(0.0, prior_credits)
    prior_points = (
        max(0.0, prior_credits) * float(prior_cgpa)
        if prior_cgpa is not None and prior_credits > 0
        else 0.0
    )
    cumulative_cgpa = (
        round((prior_points + semester_points) / total_credits, 2)
        if total_credits > 0
        else 0.0
    )
    return {
        "semester_credits": round(semester_credits, 2),
        "semester_gpa": semester_gpa,
        "total_credits": round(total_credits, 2),
        "cumulative_cgpa": cumulative_cgpa,
        "standing": evaluate_academic_standing(cumulative_cgpa),
    }
