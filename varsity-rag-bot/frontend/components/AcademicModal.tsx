"use client";

import { GraduationCap, LoaderCircle, Plus, Trash2, X } from "lucide-react";
import { useEffect, useState } from "react";
import {
  calculateCgpaApi,
  getAcademicPlanApi,
  getStudentProfile,
  getTuitionPrograms,
  saveStudentProfile,
  type AcademicPlanResult,
  type CgpaResult,
  type TuitionProgramItem,
} from "@/lib/api";

interface AcademicModalProps {
  open: boolean;
  accessToken: string | null;
  onClose: () => void;
}

export default function AcademicModal({
  open,
  accessToken,
  onClose,
}: AcademicModalProps) {
  const [tab, setTab] = useState<"plan" | "cgpa">("plan");
  const [programs, setPrograms] = useState<TuitionProgramItem[]>([]);
  const [program, setProgram] = useState("B.Sc. in CSE");
  const [department, setDepartment] = useState("CSE");
  const [currentSemester, setCurrentSemester] = useState("1");
  const [completedCredits, setCompletedCredits] = useState("0");
  const [creditsPerSemester, setCreditsPerSemester] = useState("12");
  const [currentCgpa, setCurrentCgpa] = useState("");
  const [plan, setPlan] = useState<AcademicPlanResult | null>(null);
  const [profileNotice, setProfileNotice] = useState("");

  const [courses, setCourses] = useState([
    { course_code: "Course 1", credits: "3", grade_point: "3.75" },
    { course_code: "Course 2", credits: "3", grade_point: "3.50" },
  ]);
  const [priorCredits, setPriorCredits] = useState("0");
  const [priorCgpa, setPriorCgpa] = useState("");
  const [cgpaResult, setCgpaResult] = useState<CgpaResult | null>(null);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    setProfileNotice("");
    void getTuitionPrograms()
      .then((data) => setPrograms(data.programs))
      .catch(() => {});
    if (accessToken) {
      void getStudentProfile(accessToken)
        .then((profile) => {
          if (profile.program) setProgram(profile.program);
          if (profile.department) setDepartment(profile.department);
          if (profile.current_semester) setCurrentSemester(String(profile.current_semester));
          if (profile.completed_credits !== null) {
            setCompletedCredits(String(profile.completed_credits));
            setPriorCredits(String(profile.completed_credits));
          }
          if (profile.current_cgpa !== null) {
            setCurrentCgpa(String(profile.current_cgpa));
            setPriorCgpa(String(profile.current_cgpa));
          }
        })
        .catch(() => {});
    }
  }, [accessToken, open]);

  if (!open) return null;

  const generatePlan = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    setProfileNotice("");
    try {
      const parsedCompleted = Number(completedCredits) || 0;
      const parsedSemester = Number(currentSemester) || 1;
      const parsedPace = Number(creditsPerSemester) || 12;
      const parsedCgpa = currentCgpa.trim() ? Number(currentCgpa) : null;

      if (accessToken) {
        await saveStudentProfile(accessToken, {
          department: department.trim() || null,
          program,
          current_semester: parsedSemester,
          completed_credits: parsedCompleted,
          completed_courses: [],
          current_cgpa: Number.isFinite(parsedCgpa) ? parsedCgpa : null,
        });
        setProfileNotice("Optional self-reported student profile saved.");
      }

      const result = await getAcademicPlanApi({
        program,
        completed_credits: parsedCompleted,
        current_semester: parsedSemester,
        credits_per_semester: parsedPace,
        current_cgpa: Number.isFinite(parsedCgpa) ? parsedCgpa : null,
      });
      setPlan(result);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not build academic plan.");
    } finally {
      setLoading(false);
    }
  };

  const runCgpa = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const result = await calculateCgpaApi({
        courses: courses.map((c) => ({
          course_code: c.course_code,
          credits: Math.max(0.5, Number(c.credits) || 3),
          grade_point: Math.min(4, Math.max(0, Number(c.grade_point) || 0)),
        })),
        prior_credits: Math.max(0, Number(priorCredits) || 0),
        prior_cgpa: priorCgpa.trim() ? Number(priorCgpa) : null,
      });
      setCgpaResult(result);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not calculate CGPA.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-xs">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-brand">
              <GraduationCap size={18} />
            </div>
            <div>
              <h2 className="text-base font-semibold text-ink">Academic Planning & CGPA</h2>
              <p className="text-xs text-muted">Self-reported progress tracker · EU 2.50 standing policy (no ERP access)</p>
            </div>
          </div>
          <button
            aria-label="Close academic planner"
            className="rounded-xl p-2 text-slate-500 hover:bg-slate-100"
            onClick={onClose}
            type="button"
          >
            <X size={18} />
          </button>
        </div>

        <div className="flex gap-2 border-b border-slate-100 px-6 py-3">
          <button
            className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
              tab === "plan" ? "bg-brand text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            }`}
            onClick={() => setTab("plan")}
            type="button"
          >
            Graduation & Profile
          </button>
          <button
            className={`rounded-xl px-3.5 py-2 text-xs font-semibold transition ${
              tab === "cgpa" ? "bg-brand text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
            }`}
            onClick={() => setTab("cgpa")}
            type="button"
          >
            CGPA & SGPA Waiver
          </button>
        </div>

        <div className="overflow-y-auto p-6">
          {tab === "plan" ? (
            <>
              <form className="space-y-4" onSubmit={(e) => void generatePlan(e)}>
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Program</label>
                    <select
                      className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-ink"
                      onChange={(e) => setProgram(e.target.value)}
                      value={program}
                    >
                      {programs.map((p) => (
                        <option key={p.name} value={p.name}>
                          {p.name} ({p.credit_hours} cr)
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Department</label>
                    <input
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-ink"
                      onChange={(e) => setDepartment(e.target.value)}
                      placeholder="e.g. CSE"
                      value={department}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Completed Credits</label>
                    <input
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-ink"
                      min={0}
                      onChange={(e) => setCompletedCredits(e.target.value)}
                      step="0.5"
                      type="number"
                      value={completedCredits}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Current Semester</label>
                    <input
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-ink"
                      min={1}
                      onChange={(e) => setCurrentSemester(e.target.value)}
                      type="number"
                      value={currentSemester}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Planned Credits / Semester</label>
                    <input
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-ink"
                      max={24}
                      min={3}
                      onChange={(e) => setCreditsPerSemester(e.target.value)}
                      step="0.5"
                      type="number"
                      value={creditsPerSemester}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Current CGPA (optional)</label>
                    <input
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-ink"
                      max={4}
                      min={0}
                      onChange={(e) => setCurrentCgpa(e.target.value)}
                      placeholder="e.g. 3.45"
                      step="0.01"
                      type="number"
                      value={currentCgpa}
                    />
                  </div>
                </div>
                <button
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
                  disabled={loading}
                  type="submit"
                >
                  {loading && <LoaderCircle className="animate-spin" size={16} />}
                  Save profile & calculate graduation plan
                </button>
              </form>

              {profileNotice && (
                <p className="mt-3 text-xs font-medium text-emerald-700">{profileNotice}</p>
              )}

              {plan && (
                <div className="mt-5 space-y-3 rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5 text-xs">
                  <div className="flex items-center justify-between">
                    <span className="font-semibold text-ink">
                      {plan.program} — {plan.progress_percent}% complete
                    </span>
                    <span className="font-mono text-brand">
                      {plan.completed_credits} / {plan.required_credits} credits
                    </span>
                  </div>
                  <div className="h-2.5 w-full overflow-hidden rounded-full bg-emerald-100">
                    <div
                      className="h-full rounded-full bg-brand"
                      style={{ width: `${Math.min(100, plan.progress_percent)}%` }}
                    />
                  </div>
                  <div className="grid gap-2 pt-1 sm:grid-cols-2">
                    <div className="rounded-xl bg-white p-3">
                      <p className="text-muted">Remaining Credits</p>
                      <p className="mt-0.5 text-lg font-bold text-ink">{plan.remaining_credits}</p>
                    </div>
                    <div className="rounded-xl bg-white p-3">
                      <p className="text-muted">Est. Semesters Left (@ {plan.credits_per_semester} cr/sem)</p>
                      <p className="mt-0.5 text-lg font-bold text-ink">{plan.estimated_semesters_remaining}</p>
                    </div>
                  </div>
                  <p className={plan.standing.status === "probation_risk" ? "font-medium text-rose-700" : "text-slate-700"}>
                    {plan.standing.summary}
                  </p>
                  {plan.standing.sgpa_waiver_tier && (
                    <p className="font-medium text-emerald-800">
                      Merit waiver reference: {plan.standing.sgpa_waiver_tier}
                    </p>
                  )}
                  <p className="text-[11px] text-slate-600">{plan.course_catalog_note}</p>
                  <p className="text-[11px] text-slate-500">{plan.disclaimer}</p>
                </div>
              )}
            </>
          ) : (
            <>
              <form className="space-y-4" onSubmit={(e) => void runCgpa(e)}>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Prior Completed Credits</label>
                    <input
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-ink"
                      min={0}
                      onChange={(e) => setPriorCredits(e.target.value)}
                      step="0.5"
                      type="number"
                      value={priorCredits}
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Prior CGPA</label>
                    <input
                      className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm text-ink"
                      max={4}
                      min={0}
                      onChange={(e) => setPriorCgpa(e.target.value)}
                      placeholder="e.g. 3.40"
                      step="0.01"
                      type="number"
                      value={priorCgpa}
                    />
                  </div>
                </div>

                <div className="space-y-2">
                  <div className="flex items-center justify-between">
                    <p className="text-xs font-semibold text-ink">Current Semester Courses</p>
                    <button
                      className="inline-flex items-center gap-1 text-xs font-semibold text-brand hover:underline"
                      onClick={() =>
                        setCourses((prev) => [
                          ...prev,
                          { course_code: `Course ${prev.length + 1}`, credits: "3", grade_point: "3.50" },
                        ])
                      }
                      type="button"
                    >
                      <Plus size={13} /> Add course
                    </button>
                  </div>
                  {courses.map((course, idx) => (
                    <div key={idx} className="grid grid-cols-12 gap-2">
                      <input
                        className="col-span-5 rounded-xl border border-slate-200 px-2.5 py-2 text-xs text-ink"
                        onChange={(e) =>
                          setCourses((prev) =>
                            prev.map((c, i) => (i === idx ? { ...c, course_code: e.target.value } : c)),
                          )
                        }
                        placeholder="Course code"
                        value={course.course_code}
                      />
                      <input
                        className="col-span-3 rounded-xl border border-slate-200 px-2.5 py-2 text-xs text-ink"
                        min={0.5}
                        onChange={(e) =>
                          setCourses((prev) =>
                            prev.map((c, i) => (i === idx ? { ...c, credits: e.target.value } : c)),
                          )
                        }
                        placeholder="Credits"
                        step="0.5"
                        type="number"
                        value={course.credits}
                      />
                      <input
                        className="col-span-3 rounded-xl border border-slate-200 px-2.5 py-2 text-xs text-ink"
                        max={4}
                        min={0}
                        onChange={(e) =>
                          setCourses((prev) =>
                            prev.map((c, i) => (i === idx ? { ...c, grade_point: e.target.value } : c)),
                          )
                        }
                        placeholder="GPA"
                        step="0.01"
                        type="number"
                        value={course.grade_point}
                      />
                      <button
                        aria-label="Remove course"
                        className="col-span-1 flex items-center justify-center rounded-xl text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-30"
                        disabled={courses.length <= 1}
                        onClick={() => setCourses((prev) => prev.filter((_, i) => i !== idx))}
                        type="button"
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))}
                </div>

                <button
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
                  disabled={loading}
                  type="submit"
                >
                  {loading && <LoaderCircle className="animate-spin" size={16} />}
                  Calculate SGPA & CGPA
                </button>
              </form>

              {cgpaResult && (
                <div className="mt-5 space-y-2 rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5 text-xs">
                  <div className="grid gap-2 sm:grid-cols-2">
                    <div className="rounded-xl bg-white p-3">
                      <p className="text-muted">Semester GPA ({cgpaResult.semester_credits} cr)</p>
                      <p className="mt-0.5 text-xl font-bold text-ink">{cgpaResult.semester_gpa.toFixed(2)}</p>
                    </div>
                    <div className="rounded-xl bg-white p-3">
                      <p className="text-muted">Cumulative CGPA ({cgpaResult.total_credits} cr)</p>
                      <p className="mt-0.5 text-xl font-bold text-brand">{cgpaResult.cumulative_cgpa.toFixed(2)}</p>
                    </div>
                  </div>
                  <p className={cgpaResult.standing.status === "probation_risk" ? "font-medium text-rose-700" : "text-slate-700"}>
                    {cgpaResult.standing.summary}
                  </p>
                  {cgpaResult.standing.sgpa_waiver_tier && (
                    <p className="font-medium text-emerald-800">{cgpaResult.standing.sgpa_waiver_tier}</p>
                  )}
                </div>
              )}
            </>
          )}

          {error && (
            <p className="mt-4 rounded-xl bg-rose-50 p-3 text-xs text-rose-800" role="alert">
              {error}
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
