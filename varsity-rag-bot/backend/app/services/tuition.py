"""Verified Eastern University tuition estimator backed by scraped official fee tables."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import re

PROJECT_ROOT = Path(__file__).resolve().parents[3]
TUITION_DOC_PATH = (
    PROJECT_ROOT / "data" / "raw" / "scraped" / "general_tuition_fees_native_students.md"
)
WAIVER_DOC_URL = "https://www.easternuni.edu.bd/admission/waivers"
TUITION_DOC_URL = "https://www.easternuni.edu.bd/admission/tuition-fees"


@dataclass(frozen=True)
class ProgramTuition:
    name: str
    level: str  # "undergraduate" | "graduate"
    credit_hours: int
    credit_rate: int
    tuition_fee: int
    total_cost: int
    payable_at_admission: int | None
    special_package: int | None
    result_waivers_raw: str | None


EXTRA_WAIVER_RULES: dict[str, tuple[str, int, str]] = {
    "female": ("Female student", 10, "both"),
    "tribal": ("Tribal student (certificate required)", 10, "both"),
    "siblings_spouse": ("Siblings / Spouse admitted together", 10, "both"),
    "physically_disabled": ("Physically disabled student", 10, "both"),
    "acid_victim": ("Acid victim student", 10, "both"),
    "eu_alumni": ("EU Alumni (Graduate programs)", 20, "graduate"),
    "alumni_employee_family": ("EU Alumni / Employee family", 10, "both"),
    "bhuiyan_lcls": ("Bhuiyan Academy / LCLS student", 10, "both"),
    "freedom_fighter": ("Children of Freedom Fighter (3% quota)", 100, "both"),
    "national_player_artist": ("National level player / prize-winning artist", 75, "both"),
    "divisional_player_artist": ("Divisional level player / artist", 50, "both"),
}


def _parse_bdt(text: str) -> int | None:
    match = re.search(r"BDT\s*([\d,]+)", text)
    if not match:
        return None
    return int(match.group(1).replace(",", ""))


@lru_cache(maxsize=1)
def load_program_tuitions() -> tuple[ProgramTuition, ...]:
    if not TUITION_DOC_PATH.is_file():
        return ()
    content = TUITION_DOC_PATH.read_text(encoding="utf-8")
    level = "undergraduate"
    programs: list[ProgramTuition] = []

    current_name: str | None = None
    current_lines: list[str] = []

    def flush() -> None:
        if not current_name:
            return
        credits: int | None = None
        rate: int | None = None
        tuition: int | None = None
        total: int | None = None
        admission_payable: int | None = None
        special_pkg: int | None = None
        waivers_raw: str | None = None
        for line in current_lines:
            lower = line.casefold()
            if "credit hours:" in lower:
                m = re.search(r"(\d+)", line)
                if m:
                    credits = int(m.group(1))
            elif "credit rate:" in lower:
                rate = _parse_bdt(line)
            elif lower.startswith("- tuition fee:"):
                tuition = _parse_bdt(line)
            elif lower.startswith("- total cost"):
                total = _parse_bdt(line)
            elif lower.startswith("- special package:"):
                special_pkg = _parse_bdt(line)
            elif lower.startswith("- result-based tuition waivers:"):
                waivers_raw = line.split(":", 1)[1].strip()
            elif lower.startswith("- payable during admission:"):
                totals = re.findall(r"total\s+BDT\s*([\d,]+)", line, re.IGNORECASE)
                if totals:
                    admission_payable = int(totals[-1].replace(",", ""))
        if credits and rate and tuition and total:
            programs.append(
                ProgramTuition(
                    name=current_name,
                    level=level,
                    credit_hours=credits,
                    credit_rate=rate,
                    tuition_fee=tuition,
                    total_cost=total,
                    payable_at_admission=admission_payable,
                    special_package=special_pkg,
                    result_waivers_raw=waivers_raw,
                )
            )

    for raw_line in content.splitlines():
        line = raw_line.strip()
        if line.startswith("## Undergraduate"):
            flush()
            current_name = None
            current_lines = []
            level = "undergraduate"
        elif line.startswith("## Graduate"):
            flush()
            current_name = None
            current_lines = []
            level = "graduate"
        elif line.startswith("### "):
            flush()
            current_name = line[4:].strip()
            current_lines = []
        elif current_name and line.startswith("- "):
            current_lines.append(line)
    flush()
    return tuple(programs)


def _result_waiver_percent(
    program: ProgramTuition,
    combined_gpa: float | None,
    without_fourth_subject: bool,
) -> int:
    if combined_gpa is None:
        return 0
    if program.level == "undergraduate":
        # Pharmacy and LL.B. have slightly different Spring 2027 tiers on the official tuition page
        is_pharmacy_or_law = any(
            token in program.name.casefold() for token in ("pharmacy", "ll.b")
        )
        if combined_gpa >= 10.0 and without_fourth_subject:
            return 100
        if combined_gpa >= 10.0:
            return 30 if is_pharmacy_or_law else 40
        if combined_gpa >= 9.0:
            return 20 if is_pharmacy_or_law else 30
        if is_pharmacy_or_law:
            if "pharmacy" in program.name.casefold():
                return 10 if combined_gpa >= 8.0 else 0
            return 10 if combined_gpa >= 7.0 else 0
        if combined_gpa >= 7.0:
            return 20
        if combined_gpa >= 6.0:
            return 10
        return 0
    # Graduate programs
    if combined_gpa >= 12.0:
        return 40
    if combined_gpa >= 11.0:
        return 30
    if combined_gpa >= 10.0:
        return 20
    return 0


def estimate_tuition(
    program_name: str,
    *,
    combined_gpa: float | None = None,
    without_fourth_subject: bool = False,
    extra_waivers: list[str] | None = None,
) -> dict:
    programs = load_program_tuitions()
    matched = next(
        (p for p in programs if p.name.casefold() == program_name.strip().casefold()),
        None,
    )
    if matched is None:
        raise ValueError(f"Unknown program: {program_name}")

    result_waiver = _result_waiver_percent(
        matched, combined_gpa, without_fourth_subject
    )
    applied_extra_labels: list[str] = []
    extra_sum = 0
    special_override = 0
    for code in extra_waivers or []:
        rule = EXTRA_WAIVER_RULES.get(code)
        if not rule:
            continue
        label, pct, allowed_level = rule
        if allowed_level != "both" and allowed_level != matched.level:
            continue
        applied_extra_labels.append(f"{label} ({pct}%)")
        if pct >= 50:
            special_override = max(special_override, pct)
        else:
            extra_sum += pct

    cap = 50 if matched.level == "undergraduate" else 40
    if result_waiver == 100 or special_override >= 50:
        applied_waiver = max(result_waiver, special_override)
    else:
        applied_waiver = min(result_waiver + extra_sum, cap)

    non_tuition_fees = matched.total_cost - matched.tuition_fee
    waiver_discount = round(matched.tuition_fee * (applied_waiver / 100.0))
    net_tuition = matched.tuition_fee - waiver_discount
    estimated_total = net_tuition + non_tuition_fees

    disclaimers = [
        "Figures are based on Eastern University's Spring 2027 native student fee schedule (BDT).",
        f"Cumulative waiver cap applied: {cap}% for {matched.level} programs (excluding 100% GPA-10 without 4th subject or Freedom Fighter/National/Divisional special waivers).",
        "Note: Eastern University's general Waivers page lists slightly higher mid-tier result waivers than the Spring 2027 Tuition page. Confirm final payable fees with the EU Admission Office.",
    ]
    if matched.special_package is not None:
        disclaimers.append(
            f"A Special Package of BDT {matched.special_package:,} is also listed for this program; verify eligibility with Admissions."
        )

    return {
        "program": matched.name,
        "level": matched.level,
        "effective_term": "Spring 2027",
        "currency": "BDT",
        "credit_hours": matched.credit_hours,
        "credit_rate": matched.credit_rate,
        "base_tuition": matched.tuition_fee,
        "non_tuition_fees": non_tuition_fees,
        "payable_at_admission": matched.payable_at_admission,
        "result_waiver_percent": result_waiver,
        "extra_waiver_percent": extra_sum if not special_override else special_override,
        "applied_waiver_percent": applied_waiver,
        "applied_extra_waivers": applied_extra_labels,
        "waiver_discount": waiver_discount,
        "net_tuition": net_tuition,
        "estimated_total_cost": estimated_total,
        "special_package_cost": matched.special_package,
        "source_title": "Tuition and Fees for Native Students — Spring 2027",
        "source_url": TUITION_DOC_URL,
        "waiver_source_url": WAIVER_DOC_URL,
        "disclaimers": disclaimers,
    }
