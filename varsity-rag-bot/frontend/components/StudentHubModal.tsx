"use client";

import {
  AlertTriangle,
  Bell,
  BookOpenCheck,
  Briefcase,
  CalendarDays,
  ExternalLink,
  HelpCircle,
  Languages,
  LoaderCircle,
  MapPin,
  Plus,
  Scale,
  Trash2,
  X,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import MarkdownAnswer from "@/components/MarkdownAnswer";
import {
  addTimetableEntryApi,
  createTicketApi,
  deleteTimetableEntryApi,
  getCampusLocations,
  getCampusNotices,
  getMyTickets,
  getTimetableApi,
  interpretRegulationApi,
  runCareerRoadmapApi,
  runExamPrepApi,
  runResearchApi,
  translateTextApi,
  type NoticeItem,
  type TicketItem,
  type TimetableItem,
} from "@/lib/api";

export type HubTab = "exam" | "timetable" | "career" | "translate" | "regulation" | "notices" | "tickets";

interface StudentHubModalProps {
  open: boolean;
  initialTab?: HubTab;
  accessToken: string | null;
  onClose: () => void;
}

const DAYS = ["Saturday", "Sunday", "Monday", "Tuesday", "Wednesday", "Thursday"] as const;

export default function StudentHubModal({
  open,
  initialTab = "exam",
  accessToken,
  onClose,
}: StudentHubModalProps) {
  const [tab, setTab] = useState<HubTab>(initialTab);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Exam prep
  const [examTopic, setExamTopic] = useState("");
  const [examMode, setExamMode] = useState<"mcq" | "short_questions" | "study_plan" | "explain">("mcq");
  const [examOutput, setExamOutput] = useState("");

  // Timetable
  const [timetable, setTimetable] = useState<TimetableItem[]>([]);
  const [conflicts, setConflicts] = useState<{ day_of_week: string; course_a: string; course_b: string }[]>([]);
  const [ttCode, setTtCode] = useState("");
  const [ttTitle, setTtTitle] = useState("");
  const [ttDay, setTtDay] = useState("Sunday");
  const [ttStart, setTtStart] = useState("09:00");
  const [ttEnd, setTtEnd] = useState("10:30");
  const [ttRoom, setTtRoom] = useState("");

  // Career
  const [careerDept, setCareerDept] = useState("CSE");
  const [careerRole, setCareerRole] = useState("Software Engineer");
  const [careerOutput, setCareerOutput] = useState("");

  // Translate & Research
  const [trText, setTrText] = useState("");
  const [trDir, setTrDir] = useState<"en_to_bn" | "bn_to_en">("en_to_bn");
  const [trOutput, setTrOutput] = useState("");
  const [resTopic, setResTopic] = useState("");
  const [resMode, setResMode] = useState<"explore" | "methodology" | "questions">("explore");
  const [resOutput, setResOutput] = useState("");

  // Notices & Campus
  const [notices, setNotices] = useState<NoticeItem[]>([]);
  const [officialLinks, setOfficialLinks] = useState<{ title: string; url: string }[]>([]);
  const [locations, setLocations] = useState<{ name: string; category: string; location: string; details: string; source_url: string }[]>([]);

  // Helpdesk Tickets
  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [tktCategory, setTktCategory] = useState("academic_advising");
  const [tktSubject, setTktSubject] = useState("");
  const [tktDesc, setTktDesc] = useState("");

  // Regulation Interpreter
  const [regQuery, setRegQuery] = useState("");
  const [regResult, setRegResult] = useState<{
    interpretation: string;
    sources: { citation_number: number; title: string; section: string | null; url: string | null; snippet: string }[];
    disclaimer: string;
  } | null>(null);

  useEffect(() => {
    if (open) setTab(initialTab);
  }, [initialTab, open]);

  const loadData = useCallback(async () => {
    if (!open) return;
    setError("");
    try {
      const [noticeData, locData] = await Promise.all([
        getCampusNotices(),
        getCampusLocations(),
      ]);
      setNotices(noticeData.notices);
      setOfficialLinks(noticeData.official_links);
      setLocations(locData.locations);
      if (accessToken) {
        const [ttData, ticketData] = await Promise.all([
          getTimetableApi(accessToken),
          getMyTickets(accessToken),
        ]);
        setTimetable(ttData.entries);
        setConflicts(ttData.conflicts);
        setTickets(ticketData);
      }
    } catch {
      // Non-fatal on background tab load
    }
  }, [accessToken, open]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  if (!open) return null;

  const tabs: { id: HubTab; label: string; Icon: typeof Bell }[] = [
    { id: "exam", label: "Exam Prep", Icon: BookOpenCheck },
    { id: "timetable", label: "Timetable", Icon: CalendarDays },
    { id: "career", label: "Career", Icon: Briefcase },
    { id: "translate", label: "Translate & Research", Icon: Languages },
    { id: "regulation", label: "Regulation Interpreter", Icon: Scale },
    { id: "notices", label: "Notices & Campus", Icon: Bell },
    { id: "tickets", label: "Helpdesk", Icon: HelpCircle },
  ];

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-xs">
      <div className="flex max-h-[90vh] w-full max-w-3xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div>
            <h2 className="text-base font-semibold text-ink">EU Student Services & AI Productivity Hub</h2>
            <p className="text-xs text-muted">Exam prep, timetable conflict checker, career roadmaps, translation, notices & helpdesk</p>
          </div>
          <button aria-label="Close" className="rounded-xl p-2 text-slate-500 hover:bg-slate-100" onClick={onClose} type="button">
            <X size={18} />
          </button>
        </div>

        <div className="flex flex-wrap gap-1.5 border-b border-slate-100 px-6 py-3">
          {tabs.map(({ id, label, Icon }) => (
            <button
              key={id}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                tab === id ? "bg-brand text-white" : "bg-slate-100 text-slate-600 hover:bg-slate-200"
              }`}
              onClick={() => {
                setTab(id);
                setError("");
              }}
              type="button"
            >
              <Icon size={13} /> {label}
            </button>
          ))}
        </div>

        <div className="overflow-y-auto p-6">
          {error && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-xs text-rose-800">{error}</p>}

          {tab === "exam" && (
            <div className="space-y-4">
              <form
                className="space-y-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!accessToken || !examTopic.trim()) return;
                  setBusy(true);
                  setError("");
                  try {
                    const res = await runExamPrepApi(accessToken, {
                      topic: examTopic.trim(),
                      mode: examMode,
                      difficulty: "intermediate",
                    });
                    setExamOutput(res.content);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Exam prep failed.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <div className="grid gap-3 sm:grid-cols-3">
                  <input
                    className="sm:col-span-2 rounded-xl border border-slate-200 px-3 py-2 text-sm"
                    onChange={(e) => setExamTopic(e.target.value)}
                    placeholder="Enter course topic (e.g. Data Structures: Binary Search Trees)"
                    value={examTopic}
                  />
                  <select className="rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setExamMode(e.target.value as typeof examMode)} value={examMode}>
                    <option value="mcq">Practice MCQs</option>
                    <option value="short_questions">Short Questions</option>
                    <option value="study_plan">7-Day Study Plan</option>
                    <option value="explain">Topic Explanation</option>
                  </select>
                </div>
                <button className="inline-flex items-center gap-2 rounded-xl bg-brand px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50" disabled={busy || !examTopic.trim()} type="submit">
                  {busy && <LoaderCircle className="animate-spin" size={15} />} Generate Study Material
                </button>
              </form>
              {examOutput && (
                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <MarkdownAnswer content={examOutput} />
                </div>
              )}
            </div>
          )}

          {tab === "timetable" && (
            <div className="space-y-4">
              {conflicts.length > 0 && (
                <div className="rounded-2xl border border-rose-200 bg-rose-50 p-3.5 text-xs text-rose-900">
                  <p className="flex items-center gap-1.5 font-semibold"><AlertTriangle size={14} /> Schedule conflicts detected:</p>
                  <ul className="mt-1 list-disc pl-5">
                    {conflicts.map((c, i) => (
                      <li key={i}>{c.day_of_week}: {c.course_a} overlaps with {c.course_b}</li>
                    ))}
                  </ul>
                </div>
              )}
              <form
                className="grid gap-2.5 sm:grid-cols-6"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!accessToken || !ttCode.trim() || !ttTitle.trim()) return;
                  setBusy(true);
                  setError("");
                  try {
                    await addTimetableEntryApi(accessToken, {
                      course_code: ttCode,
                      course_title: ttTitle,
                      day_of_week: ttDay,
                      start_time: ttStart,
                      end_time: ttEnd,
                      room: ttRoom || null,
                    });
                    setTtCode("");
                    setTtTitle("");
                    setTtRoom("");
                    await loadData();
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Could not add class.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <input className="rounded-xl border border-slate-200 px-2.5 py-2 text-xs" onChange={(e) => setTtCode(e.target.value)} placeholder="Code (CSE101)" value={ttCode} />
                <input className="sm:col-span-2 rounded-xl border border-slate-200 px-2.5 py-2 text-xs" onChange={(e) => setTtTitle(e.target.value)} placeholder="Course title" value={ttTitle} />
                <select className="rounded-xl border border-slate-200 px-2 py-2 text-xs" onChange={(e) => setTtDay(e.target.value)} value={ttDay}>
                  {DAYS.map((d) => <option key={d} value={d}>{d}</option>)}
                </select>
                <input className="rounded-xl border border-slate-200 px-2 py-2 text-xs" onChange={(e) => setTtStart(e.target.value)} type="time" value={ttStart} />
                <input className="rounded-xl border border-slate-200 px-2 py-2 text-xs" onChange={(e) => setTtEnd(e.target.value)} type="time" value={ttEnd} />
                <input className="sm:col-span-2 rounded-xl border border-slate-200 px-2.5 py-2 text-xs" onChange={(e) => setTtRoom(e.target.value)} placeholder="Room (optional)" value={ttRoom} />
                <button className="sm:col-span-4 inline-flex items-center justify-center gap-1.5 rounded-xl bg-brand px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50" disabled={busy} type="submit">
                  <Plus size={14} /> Add to Weekly Timetable
                </button>
              </form>
              {timetable.length === 0 ? (
                <p className="text-xs text-muted">No classes added yet.</p>
              ) : (
                <ul className="divide-y divide-slate-100 rounded-2xl border border-slate-200">
                  {timetable.map((item) => (
                    <li key={item.id} className="flex items-center justify-between px-4 py-3 text-xs">
                      <div>
                        <p className="font-semibold text-ink">{item.course_code} — {item.course_title}</p>
                        <p className="text-muted">{item.day_of_week} · {item.start_time}–{item.end_time}{item.room ? ` · Room ${item.room}` : ""}</p>
                      </div>
                      <button
                        className="text-slate-400 hover:text-rose-600"
                        onClick={async () => {
                          if (!accessToken) return;
                          await deleteTimetableEntryApi(accessToken, item.id);
                          await loadData();
                        }}
                        type="button"
                      >
                        <Trash2 size={14} />
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          )}

          {tab === "career" && (
            <div className="space-y-4">
              <form
                className="grid gap-3 sm:grid-cols-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!accessToken) return;
                  setBusy(true);
                  setError("");
                  try {
                    const res = await runCareerRoadmapApi(accessToken, {
                      department: careerDept,
                      target_role: careerRole,
                      current_semester: 4,
                    });
                    setCareerOutput(res.content);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Could not generate roadmap.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <input className="rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setCareerDept(e.target.value)} placeholder="Department (e.g. CSE)" value={careerDept} />
                <input className="rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setCareerRole(e.target.value)} placeholder="Target role (e.g. AI Engineer)" value={careerRole} />
                <button className="inline-flex items-center justify-center gap-2 rounded-xl bg-brand px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50" disabled={busy} type="submit">
                  {busy && <LoaderCircle className="animate-spin" size={15} />} Build Roadmap
                </button>
              </form>
              {careerOutput && (
                <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <MarkdownAnswer content={careerOutput} />
                </div>
              )}
            </div>
          )}

          {tab === "translate" && (
            <div className="space-y-6">
              <form
                className="space-y-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!accessToken || !trText.trim()) return;
                  setBusy(true);
                  setError("");
                  try {
                    const res = await translateTextApi(accessToken, trText.trim(), trDir, true);
                    setTrOutput(res.translated_text);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Translation failed.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <div className="flex items-center justify-between">
                  <p className="text-xs font-semibold text-ink">Academic Translation (English ↔ Bangla)</p>
                  <select className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs" onChange={(e) => setTrDir(e.target.value as typeof trDir)} value={trDir}>
                    <option value="en_to_bn">English → Bangla</option>
                    <option value="bn_to_en">Bangla → English</option>
                  </select>
                </div>
                <textarea className="w-full rounded-xl border border-slate-200 p-3 text-sm" onChange={(e) => setTrText(e.target.value)} placeholder="Paste a university notice or academic paragraph..." rows={3} value={trText} />
                <button className="rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50" disabled={busy || !trText.trim()} type="submit">
                  Translate & explain academic terms
                </button>
                {trOutput && <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><MarkdownAnswer content={trOutput} /></div>}
              </form>

              <form
                className="space-y-3 border-t border-slate-100 pt-5"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!accessToken || !resTopic.trim()) return;
                  setBusy(true);
                  setError("");
                  try {
                    const res = await runResearchApi(accessToken, resTopic.trim(), resMode);
                    setResOutput(res.content);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Research assistant failed.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <p className="text-xs font-semibold text-ink">Research Assistant (AI Guidance — Never Fabricates Citations)</p>
                <div className="grid gap-2 sm:grid-cols-3">
                  <input className="sm:col-span-2 rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setResTopic(e.target.value)} placeholder="Research topic (e.g. Bangla NLP for Education)" value={resTopic} />
                  <select className="rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setResMode(e.target.value as typeof resMode)} value={resMode}>
                    <option value="explore">Topic & Keywords</option>
                    <option value="questions">Research Questions</option>
                    <option value="methodology">Methodology Guide</option>
                  </select>
                </div>
                <button className="rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50" disabled={busy || !resTopic.trim()} type="submit">
                  Get Research Guidance
                </button>
                {resOutput && <div className="rounded-2xl border border-slate-200 bg-slate-50 p-4"><MarkdownAnswer content={resOutput} /></div>}
              </form>
            </div>
          )}

          {tab === "regulation" && (
            <div className="space-y-4">
              <form
                className="space-y-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!accessToken || regQuery.trim().length < 3) return;
                  setBusy(true);
                  setError("");
                  try {
                    const res = await interpretRegulationApi(accessToken, regQuery.trim(), "en");
                    setRegResult(res);
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Could not interpret regulation.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <p className="text-xs font-semibold text-ink">
                  University Regulation Interpreter (Grounded in Official EU Policies)
                </p>
                <input
                  className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm"
                  onChange={(e) => setRegQuery(e.target.value)}
                  placeholder="e.g. What happens if my GPA drops below 2.50? Or how does semester withdrawal work?"
                  value={regQuery}
                />
                <button
                  className="inline-flex items-center gap-2 rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
                  disabled={busy || regQuery.trim().length < 3}
                  type="submit"
                >
                  {busy && <LoaderCircle className="animate-spin" size={14} />} Interpret Official Policy
                </button>
              </form>
              {regResult && (
                <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50 p-4">
                  <MarkdownAnswer content={regResult.interpretation} />
                  {regResult.sources.length > 0 && (
                    <div className="border-t border-slate-200 pt-2.5 text-xs">
                      <p className="mb-1 font-semibold text-muted">Cited official policies:</p>
                      <ul className="space-y-1 text-slate-600">
                        {regResult.sources.map((s) => (
                          <li key={s.citation_number}>
                            <span className="font-mono font-semibold text-brand">[{s.citation_number}]</span>{" "}
                            {s.title}
                            {s.section ? ` (${s.section})` : ""}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                  <p className="text-[11px] text-muted">{regResult.disclaimer}</p>
                </div>
              )}
            </div>
          )}

          {tab === "notices" && (
            <div className="space-y-5">
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-muted">Verified Notices & Academic Calendar</h3>
                {notices.length === 0 ? (
                  <p className="mt-2 rounded-xl bg-slate-50 p-3 text-xs text-muted">
                    No admin-published notices or calendar dates yet. Check the official Eastern University portals below:
                  </p>
                ) : (
                  <ul className="mt-2 space-y-2">
                    {notices.map((n) => (
                      <li key={n.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-ink">{n.title}</span>
                          <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[10px] font-semibold uppercase text-brand">{n.category}</span>
                        </div>
                        <p className="mt-1 text-slate-600">{n.body}</p>
                        <p className="mt-1 text-[11px] text-muted">
                          {n.published_date ? `Published: ${n.published_date}` : ""}
                          {n.event_date ? ` · Event/Deadline: ${n.event_date}` : ""}
                        </p>
                      </li>
                    ))}
                  </ul>
                )}
                <div className="mt-2 flex flex-wrap gap-3 text-xs">
                  {officialLinks.map((l) => (
                    <a key={l.url} className="inline-flex items-center gap-1 font-medium text-brand hover:underline" href={l.url} rel="noopener noreferrer" target="_blank">
                      {l.title} <ExternalLink size={11} />
                    </a>
                  ))}
                </div>
              </div>

              <div className="border-t border-slate-100 pt-4">
                <h3 className="mb-2 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
                  <MapPin size={13} className="text-brand" /> Campus Navigation (Verified)
                </h3>
                <ul className="space-y-2">
                  {locations.map((loc) => (
                    <li key={loc.name} className="rounded-xl border border-slate-200 p-3 text-xs">
                      <p className="font-semibold text-ink">{loc.name} <span className="font-normal text-muted">({loc.category})</span></p>
                      <p className="mt-0.5 text-slate-700">{loc.location}</p>
                      <p className="mt-0.5 text-muted">{loc.details}</p>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}

          {tab === "tickets" && (
            <div className="space-y-5">
              <form
                className="space-y-3"
                onSubmit={async (e) => {
                  e.preventDefault();
                  if (!accessToken || !tktSubject.trim() || !tktDesc.trim()) return;
                  setBusy(true);
                  setError("");
                  try {
                    await createTicketApi(accessToken, {
                      category: tktCategory,
                      subject: tktSubject.trim(),
                      description: tktDesc.trim(),
                    });
                    setTktSubject("");
                    setTktDesc("");
                    await loadData();
                  } catch (err) {
                    setError(err instanceof Error ? err.message : "Could not submit ticket.");
                  } finally {
                    setBusy(false);
                  }
                }}
              >
                <div className="grid gap-3 sm:grid-cols-3">
                  <select className="rounded-xl border border-slate-200 px-3 py-2 text-xs" onChange={(e) => setTktCategory(e.target.value)} value={tktCategory}>
                    <option value="academic_advising">Academic Advising</option>
                    <option value="admission">Admission</option>
                    <option value="tuition_accounts">Tuition & Accounts</option>
                    <option value="exam_records">Exam & Records</option>
                    <option value="it_portal">IT / Portal</option>
                    <option value="student_services">Student Services</option>
                  </select>
                  <input className="sm:col-span-2 rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setTktSubject(e.target.value)} placeholder="Ticket subject" value={tktSubject} />
                </div>
                <textarea className="w-full rounded-xl border border-slate-200 p-3 text-sm" onChange={(e) => setTktDesc(e.target.value)} placeholder="Describe your issue (min 10 characters)..." rows={3} value={tktDesc} />
                <button className="rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50" disabled={busy || tktSubject.trim().length < 3 || tktDesc.trim().length < 10} type="submit">
                  Submit Helpdesk Ticket
                </button>
              </form>

              <div className="space-y-2">
                <p className="text-xs font-semibold text-ink">Your Submitted Tickets ({tickets.length})</p>
                {tickets.map((t) => (
                  <div key={t.id} className="rounded-xl border border-slate-200 p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-mono font-semibold text-brand">{t.ticket_code}</span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase">{t.status}</span>
                    </div>
                    <p className="mt-1 font-semibold text-ink">{t.subject}</p>
                    <p className="mt-0.5 text-slate-600">{t.description}</p>
                    {t.admin_response && (
                      <p className="mt-2 rounded-lg bg-emerald-50 p-2 text-emerald-900">
                        <strong>Admin response:</strong> {t.admin_response}
                      </p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
