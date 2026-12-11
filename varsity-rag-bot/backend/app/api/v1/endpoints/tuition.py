from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ....services.tuition import EXTRA_WAIVER_RULES, estimate_tuition, load_program_tuitions

router = APIRouter(prefix="/tuition", tags=["tuition"])


class TuitionEstimateRequest(BaseModel):
    program: str = Field(min_length=1, max_length=160)
    combined_gpa: float | None = Field(default=None, ge=0.0, le=15.0)
    without_fourth_subject: bool = False
    extra_waivers: list[str] = Field(default_factory=list)


@router.get("/programs")
async def get_tuition_programs() -> dict:
    programs = [
        {
            "name": p.name,
            "level": p.level,
            "credit_hours": p.credit_hours,
            "credit_rate": p.credit_rate,
            "tuition_fee": p.tuition_fee,
            "total_cost": p.total_cost,
            "payable_at_admission": p.payable_at_admission,
            "special_package": p.special_package,
        }
        for p in load_program_tuitions()
    ]
    waivers = [
        {"code": code, "label": label, "percent": pct, "level": level}
        for code, (label, pct, level) in EXTRA_WAIVER_RULES.items()
    ]
    return {
        "effective_term": "Spring 2027",
        "currency": "BDT",
        "programs": programs,
        "extra_waivers": waivers,
    }


@router.post("/estimate")
async def post_tuition_estimate(payload: TuitionEstimateRequest) -> dict:
    try:
        return estimate_tuition(
            payload.program,
            combined_gpa=payload.combined_gpa,
            without_fourth_subject=payload.without_fourth_subject,
            extra_waivers=payload.extra_waivers,
        )
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
