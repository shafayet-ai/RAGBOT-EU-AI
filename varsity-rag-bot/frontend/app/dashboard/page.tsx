"use client";

import {
  AlertTriangle,
  ArrowLeft,
  Bell,
  CalendarDays,
  FileText,
  GraduationCap,
  HelpCircle,
  LoaderCircle,
} from "lucide-react";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { useAuth } from "@/components/AuthProvider";
import {
  ApiError,
  getStudentDashboardApi,
  type StudentDashboardData,
} from "@/lib/api";

export default function StudentDashboardPage() {
  const router = useRouter();
  const { accessToken } = useAuth();
  const [data, setData] = useState<StudentDashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!accessToken) {
      router.replace("/login");
      return;
    }
    void getStudentDashboardApi(accessToken)
      .then((res) => setData(res))
      .catch((caught) => {
        if (caught instanceof ApiError && caught.status === 401) {
          router.replace("/login");
          return;
        }
        setError(caught instanceof Error ? caught.message : "Unable to load student dashboard.");
      })
      .finally(() => setLoading(false));
  }, [accessToken, router]);

  return (
    <main className="min-h-screen bg-canvas px-4 py-8 text-ink sm:px-8">
      <div className="mx-auto max-w-6xl">
        <button
          className="mb-6 inline-flex items-center gap-2 text-sm font-medium text-muted hover:text-ink"
          onClick={() => router.push("/")}
          type="button"
        >
          <ArrowLeft size={16} /> Back to EU-AI Assistant
        </button>

        <header className="mb-8">
          <p className="text-xs font-semibold uppercase tracking-[0.16em] text-brand">
            EU-AI · Personalized Student Workspace
          </p>
          <h1 className="mt-1 text-3xl font-semibold tracking-tight">
            {data ? `Welcome, ${data.student.full_name}` : "Student Dashboard"}
          </h1>
          <p className="mt-1.5 text-sm text-muted">
            {data?.student.student_id ? `Student ID: ${data.student.student_id} · ` : ""}
            {data?.disclaimer ?? "Self-reported academic workspace (not connected to EU ERP)."}
          </p>
        </header>

        {loading ? (
          <div className="flex items-center gap-2 text-sm text-muted">
            <LoaderCircle className="animate-spin text-brand" size={16} /> Loading your dashboard…
          </div>
        ) : error ? (
          <p className="rounded-xl bg-rose-50 p-4 text-sm text-rose-800">{error}</p>
        ) : data ? (
          <div className="space-y-6">
            <section className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="flex items-center gap-2 text-xs font-semibold uppercase text-muted">
                  <GraduationCap size={14} className="text-brand" /> Program
                </p>
                <p className="mt-2 text-lg font-semibold">{data.profile.program ?? "Not set yet"}</p>
                <p className="mt-0.5 text-xs text-muted">
                  {data.profile.current_semester ? `Semester ${data.profile.current_semester}` : "Set in Academic Planner"}
                </p>
              </article>
              <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="text-xs font-semibold uppercase text-muted">CGPA & Standing</p>
                <p className="mt-2 text-2xl font-bold text-brand">
                  {data.profile.current_cgpa !== null ? data.profile.current_cgpa.toFixed(2) : "—"}
                </p>
                <p className="mt-0.5 text-xs text-muted">
                  {data.academic_plan?.standing.status === "probation_risk"
                    ? "Below 2.50 standing threshold"
                    : data.academic_plan?.standing.status === "good_standing"
                      ? "Good standing (>= 2.50)"
                      : "EU minimum: 2.50"}
                </p>
              </article>
              <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="flex items-center gap-2 text-xs font-semibold uppercase text-muted">
                  <FileText size={14} className="text-brand" /> Uploaded Docs
                </p>
                <p className="mt-2 text-2xl font-bold">{data.uploaded_document_count}</p>
                <p className="mt-0.5 text-xs text-muted">Available in Ask Your Document</p>
              </article>
              <article className="rounded-2xl border border-slate-200 bg-white p-5 shadow-sm">
                <p className="flex items-center gap-2 text-xs font-semibold uppercase text-muted">
                  <HelpCircle size={14} className="text-brand" /> Helpdesk Tickets
                </p>
                <p className="mt-2 text-2xl font-bold">{data.open_ticket_count} open</p>
                <p className="mt-0.5 text-xs text-muted">{data.total_ticket_count} total submitted</p>
              </article>
            </section>

            {data.academic_plan && (
              <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h2 className="font-semibold">Graduation Progress — {data.academic_plan.program}</h2>
                  <span className="font-mono text-xs font-semibold text-brand">
                    {data.academic_plan.completed_credits} / {data.academic_plan.required_credits} credits ({data.academic_plan.progress_percent}%)
                  </span>
                </div>
                <div className="mt-3 h-3 w-full overflow-hidden rounded-full bg-emerald-100">
                  <div
                    className="h-full rounded-full bg-brand"
                    style={{ width: `${Math.min(100, data.academic_plan.progress_percent)}%` }}
                  />
                </div>
                <p className="mt-3 text-xs text-slate-600">
                  Remaining: <strong>{data.academic_plan.remaining_credits} credits</strong> (~{data.academic_plan.estimated_semesters_remaining} semesters at {data.academic_plan.credits_per_semester} credits/semester). {data.academic_plan.standing.summary}
                </p>
              </section>
            )}

            <div className="grid gap-6 lg:grid-cols-2">
              <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <h2 className="flex items-center gap-2 font-semibold">
                  <CalendarDays size={17} className="text-brand" /> Weekly Timetable ({data.timetable.length})
                </h2>
                {data.timetable_conflicts.length > 0 && (
                  <div className="mt-3 rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800">
                    <p className="flex items-center gap-1.5 font-semibold">
                      <AlertTriangle size={13} /> {data.timetable_conflicts.length} schedule conflict(s) detected
                    </p>
                  </div>
                )}
                {data.timetable.length === 0 ? (
                  <p className="mt-3 text-xs text-muted">No classes added yet. Use Exam Prep & Hub → Timetable from the chat sidebar.</p>
                ) : (
                  <ul className="mt-3 divide-y divide-slate-100 text-xs">
                    {data.timetable.map((item) => (
                      <li key={item.id} className="py-2.5">
                        <p className="font-semibold text-ink">{item.course_code} — {item.course_title}</p>
                        <p className="text-muted">{item.day_of_week} · {item.start_time}–{item.end_time}{item.room ? ` · Room ${item.room}` : ""}</p>
                      </li>
                    ))}
                  </ul>
                )}
              </section>

              <section className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm">
                <h2 className="flex items-center gap-2 font-semibold">
                  <Bell size={17} className="text-brand" /> Recent Verified Notices & Deadlines
                </h2>
                {data.recent_notices.length === 0 ? (
                  <p className="mt-3 text-xs text-muted">No admin-published notices yet.</p>
                ) : (
                  <ul className="mt-3 divide-y divide-slate-100 text-xs">
                    {data.recent_notices.map((n) => (
                      <li key={n.id} className="py-2.5">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-ink">{n.title}</span>
                          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase text-brand">{n.category}</span>
                        </div>
                        <p className="mt-0.5 text-muted">
                          {n.published_date ? `Published ${n.published_date}` : ""}
                          {n.event_date ? ` · Event/Deadline: ${n.event_date}` : ""}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
              </section>
            </div>
          </div>
        ) : null}
      </div>
    </main>
  );
}
