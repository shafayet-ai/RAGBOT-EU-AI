"""Verified Eastern University Admission Eligibility Checker.

All rules are derived strictly from:
- data/raw/scraped/general_admission_admission_eligibility.md
- data/raw/scraped/general_admission_admission_required_documents.md
"""

from __future__ import annotations

ELIGIBILITY_SOURCE_URL = "https://www.easternuni.edu.bd/admission/admission-eligibility"
HOW_TO_APPLY_URL = "https://www.easternuni.edu.bd/admission/how-to-apply"

ENGINEERING_PROGRAMS = {
    "B.Sc. in CSE",
    "B.Sc. in EEE",
    "B.Sc. in Civil Engineering",
}
GRADUATE_PROGRAMS = {
    "LL.M. (LL.B Graduates)",
    "MBA (Regular)",
    "EMBA",
    "M.A. in ELL (English Graduate)",
    "M.A. in ELT",
    "MBA in IFBI",
}


def check_admission_eligibility(
    *,
    program: str,
    education_track: str,  # "ssc_hsc" | "english_medium" | "diploma" | "graduate"
    ssc_gpa: float | None = None,
    hsc_gpa: float | None = None,
    diploma_cgpa: float | None = None,
    o_level_subjects: int | None = None,
    a_level_subjects: int | None = None,
    grade_b_or_above_count: int | None = None,
    grade_c_or_above_count: int | None = None,
    has_physics_and_math: bool = False,
    science_background: bool = False,
    chemistry_gpa: float | None = None,
    biology_gpa: float | None = None,
    physics_gpa: float | None = None,
    math_gpa: float | None = None,
    bachelor_cgpa: float | None = None,
    bachelor_marks_percent: float | None = None,
    has_four_year_honors: bool = False,
    work_experience_years: float = 0.0,
    freedom_fighter_ward: bool = False,
) -> dict:
    met: list[str] = []
    missing: list[str] = []
    notes: list[str] = []

    is_grad = program in GRADUATE_PROGRAMS or education_track == "graduate"
    is_eng = program in ENGINEERING_PROGRAMS
    is_pharm = "pharmacy" in program.casefold()
    is_emba = program.strip().casefold() == "emba"

    if is_grad:
        gpa_ok = bachelor_cgpa is not None and bachelor_cgpa >= 2.0
        marks_ok = bachelor_marks_percent is not None and bachelor_marks_percent >= 40.0
        if gpa_ok or marks_ok:
            met.append(
                "Meets minimum Graduate Bachelor requirement (GPA >= 2.00 on 4.0 scale or >= 40% marks)."
            )
        else:
            missing.append(
                "Minimum Bachelor GPA of 2.00 (out of 4.00) or 40% marks from a recognized university is required."
            )
        if is_emba:
            if has_four_year_honors or work_experience_years >= 2.0:
                met.append(
                    "Meets EMBA additional requirement (4-year Bachelor Honors degree or >= 2 years job experience)."
                )
            else:
                missing.append(
                    "EMBA requires either a 4-year Bachelor (Honors) degree or at least 2 years of job experience with a Bachelor degree."
                )
    elif is_pharm:
        if education_track == "english_medium":
            if (o_level_subjects or 0) >= 5 and (a_level_subjects or 0) >= 2:
                met.append("Meets 5 O-Level and 2 A-Level subject count.")
            else:
                missing.append("Requires at least 5 O-Level and 2 A-Level subjects.")
            notes.append(
                "For B. Pharm (A-Level): minimum B grade in Chemistry and Biology, and minimum C grade in Physics and Mathematics."
            )
        else:
            if not science_background:
                missing.append("Bachelor of Pharmacy requires Science background in SSC/HSC.")
            else:
                met.append("Science background confirmed.")
            if ssc_gpa is not None and hsc_gpa is not None:
                combined = round(ssc_gpa + hsc_gpa, 2)
                if combined >= 8.0 and ssc_gpa >= 3.5 and hsc_gpa >= 3.5:
                    met.append(
                        f"Meets B. Pharm aggregate GPA >= 8.00 (yours: {combined:.2f}) with >= 3.50 in both SSC and HSC."
                    )
                else:
                    missing.append(
                        f"B. Pharm requires aggregate GPA >= 8.00 and at least 3.50 in each exam (yours: SSC {ssc_gpa:.2f}, HSC {hsc_gpa:.2f}, total {combined:.2f})."
                    )
            else:
                missing.append("Provide both SSC and HSC GPAs to verify B. Pharm eligibility.")
            if chemistry_gpa is not None and biology_gpa is not None:
                if chemistry_gpa >= 3.5 and biology_gpa >= 3.5:
                    met.append("Meets B. Pharm Chemistry & Biology GPA >= 3.50.")
                else:
                    missing.append("B. Pharm requires minimum GPA 3.50 separately in Chemistry and Biology.")
            if physics_gpa is not None and physics_gpa < 3.0:
                missing.append("B. Pharm requires minimum GPA 3.00 in Physics.")
            if math_gpa is not None and math_gpa < 3.0:
                notes.append(
                    "Applicants without/below minimum Mathematics in HSC can still be admitted to B. Pharm, but must complete an additional 3-credit Mathematics course."
                )
    else:
        if education_track == "english_medium":
            if (o_level_subjects or 0) >= 5 and (a_level_subjects or 0) >= 2:
                met.append("Meets minimum 5 O-Level and 2 A-Level subjects.")
            else:
                missing.append("English Medium requires at least 5 O-Level and 2 A-Level subjects.")
            if (grade_b_or_above_count or 0) >= 4 and (grade_c_or_above_count or 0) >= 3:
                met.append("Meets grade requirement (min B/4.00 in 4 subjects and C/3.50 in 3 subjects).")
            else:
                missing.append(
                    "Out of 7 O/A-Level subjects, requires minimum B grade (GPA 4.00) in 4 subjects and C grade (GPA 3.50) in 3 subjects."
                )
        elif education_track == "diploma":
            if ssc_gpa is not None and diploma_cgpa is not None:
                if ssc_gpa >= 2.5 and diploma_cgpa >= 2.5:
                    met.append("Meets Diploma track requirement (SSC GPA >= 2.50 and 4-year Diploma CGPA >= 2.50).")
                else:
                    missing.append("Diploma track requires minimum GPA 2.50 in SSC and CGPA 2.50 in a 4-year relevant Diploma.")
            else:
                missing.append("Provide both SSC GPA and 4-year Diploma CGPA.")
        else:
            if ssc_gpa is not None and hsc_gpa is not None:
                combined = round(ssc_gpa + hsc_gpa, 2)
                if freedom_fighter_ward and combined >= 5.0:
                    met.append(
                        f"Meets Freedom Fighter ward criterion (combined GPA >= 5.00; yours: {combined:.2f})."
                    )
                elif ssc_gpa >= 2.5 and hsc_gpa >= 2.5:
                    met.append(
                        f"Meets standard UG requirement (SSC {ssc_gpa:.2f} >= 2.50 and HSC {hsc_gpa:.2f} >= 2.50)."
                    )
                elif ssc_gpa >= 2.0 and hsc_gpa >= 2.0 and combined >= 6.0:
                    met.append(
                        f"Meets alternative UG requirement (min 2.00 in each exam and combined GPA {combined:.2f} >= 6.00)."
                    )
                else:
                    missing.append(
                        f"Standard UG requires >= 2.50 in both SSC and HSC, OR >= 2.00 in each with combined >= 6.00 (yours: SSC {ssc_gpa:.2f}, HSC {hsc_gpa:.2f}, total {combined:.2f})."
                    )
            else:
                missing.append("Provide both SSC and HSC GPAs.")

        if is_eng:
            if has_physics_and_math:
                met.append(f"Meets {program} subject requirement (Physics and Mathematics in HSC/A-Level/Equivalent).")
            else:
                missing.append(
                    f"{program} requires Physics and Mathematics at HSC / A-Level / Equivalent level."
                )

    eligible = len(missing) == 0 and len(met) > 0
    notes.append("All regular applicants must also achieve an acceptable score in the Eastern University Admission Test.")

    return {
        "program": program,
        "education_track": education_track,
        "eligible": eligible,
        "status_label": "Academically Eligible (Pending EU Admission Test)" if eligible else "Requirements Not Met / Incomplete",
        "met_requirements": met,
        "missing_requirements": missing,
        "notes": notes,
        "next_steps": [
            "Prepare attested copies of SSC/HSC/O-Level/A-Level/Bachelor transcripts and certificates, NID/Birth Certificate, and passport-size photos.",
            "Submit your application online or at the EU Admission Office (application form fee BDT 500).",
            "Sit for the Eastern University Admission Test (unless exempt under official policy).",
        ],
        "sources": [
            {"title": "Admission Eligibility", "url": ELIGIBILITY_SOURCE_URL},
            {"title": "How to Apply", "url": HOW_TO_APPLY_URL},
        ],
    }
