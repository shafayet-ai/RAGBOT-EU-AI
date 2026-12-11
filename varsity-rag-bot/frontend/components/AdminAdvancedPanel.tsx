"use client";

import {
  Activity,
  BarChart3,
  BellPlus,
  CheckCircle2,
  FlaskConical,
  GitCompareArrows,
  HelpCircle,
  LoaderCircle,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import {
  compareAdminDocumentsApi,
  createAdminNoticeApi,
  getAdminKnowledgeAnalytics,
  getAdminObservability,
  getAdminReviewTasks,
  getAdminSourceReliability,
  getAdminTicketsApi,
  listAdminEvals,
  resolveAdminReviewTask,
  triggerAdminEval,
  updateAdminTicketApi,
  type AdminDocument,
  type EvalRunItem,
  type KnowledgeAnalyticsData,
  type ObservabilityMetrics,
  type PolicyDiffResult,
  type ReviewTaskItem,
  type SourceReliabilityResponse,
  type TicketItem,
} from "@/lib/api";

interface AdminAdvancedPanelProps {
  accessToken: string;
  documents: AdminDocument[];
}

export default function AdminAdvancedPanel({
  accessToken,
  documents,
}: AdminAdvancedPanelProps) {
  const [tab, setTab] = useState<
    "observability" | "analytics" | "evals" | "reliability" | "diff" | "review" | "notices" | "tickets"
  >("observability");
  const [observability, setObservability] = useState<ObservabilityMetrics | null>(null);
  const [analytics, setAnalytics] = useState<KnowledgeAnalyticsData | null>(null);
  const [evalRuns, setEvalRuns] = useState<EvalRunItem[]>([]);
  const [reliability, setReliability] = useState<SourceReliabilityResponse | null>(null);
  const [reviewTasks, setReviewTasks] = useState<ReviewTaskItem[]>([]);
  const [tickets, setTickets] = useState<TicketItem[]>([]);
  const [leftDoc, setLeftDoc] = useState("");
  const [rightDoc, setRightDoc] = useState("");
  const [diffResult, setDiffResult] = useState<PolicyDiffResult | null>(null);
  const [noticeTitle, setNoticeTitle] = useState("");
  const [noticeCategory, setNoticeCategory] = useState("academic");
  const [noticeBody, setNoticeBody] = useState("");
  const [noticeEventDate, setNoticeEventDate] = useState("");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (documents.length >= 2 && !leftDoc && !rightDoc) {
      setLeftDoc(documents[0].filename);
      setRightDoc(documents[1].filename);
    }
  }, [documents, leftDoc, rightDoc]);

  const load = useCallback(async () => {
    try {
      const [obs, ana, evs, rel, rev, tkt] = await Promise.all([
        getAdminObservability(accessToken),
        getAdminKnowledgeAnalytics(accessToken),
        listAdminEvals(accessToken),
        getAdminSourceReliability(accessToken),
        getAdminReviewTasks(accessToken),
        getAdminTicketsApi(accessToken),
      ]);
      setObservability(obs);
      setAnalytics(ana);
      setEvalRuns(evs);
      setReliability(rel);
      setReviewTasks(rev.tasks);
      setTickets(tkt);
    } catch {
      // ignore
    }
  }, [accessToken]);

  useEffect(() => {
    void load();
  }, [load]);

  const tabs = [
    { id: "observability" as const, label: "Observability", Icon: Activity },
    { id: "analytics" as const, label: "Knowledge Analytics", Icon: BarChart3 },
    { id: "evals" as const, label: "RAG Eval Lab", Icon: FlaskConical },
    { id: "reliability" as const, label: "Source Reliability", Icon: ShieldAlert },
    { id: "diff" as const, label: "Policy Change Detector", Icon: GitCompareArrows },
    { id: "review" as const, label: `Review Loop (${reviewTasks.filter((t) => t.status === "open").length})`, Icon: Wrench },
    { id: "notices" as const, label: "Publish Notice / Calendar", Icon: BellPlus },
    { id: "tickets" as const, label: `Helpdesk Tickets (${tickets.filter((t) => t.status !== "resolved").length})`, Icon: HelpCircle },
  ];

  return (
    <section className="mt-8 overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm">
      <div className="border-b border-slate-100 p-5">
        <h2 className="font-semibold text-ink">Advanced Administrative Intelligence</h2>
        <p className="mt-1 text-sm text-muted">
          Source health monitoring, policy version comparison, feedback review queue, official notices, and student helpdesk.
        </p>
        <div className="mt-4 flex flex-wrap gap-2">
          {tabs.map(({ id, label, Icon }) => (
            <button
              key={id}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition ${
                tab === id ? "bg-brand text-white" : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
              }`}
              onClick={() => {
                setTab(id);
                setMessage("");
                setError("");
              }}
              type="button"
            >
              <Icon size={14} /> {label}
            </button>
          ))}
        </div>
      </div>

      <div className="p-5">
        {error && <p className="mb-4 rounded-xl bg-rose-50 p-3 text-xs text-rose-800">{error}</p>}
        {message && <p className="mb-4 rounded-xl bg-emerald-50 p-3 text-xs text-emerald-900">{message}</p>}

        {tab === "observability" && observability && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 text-xs">
              <div className="rounded-xl bg-slate-50 p-3.5"><p className="text-muted">Avg Latency</p><p className="mt-1 text-xl font-bold text-ink">{observability.avg_latency_ms !== null ? `${observability.avg_latency_ms} ms` : "—"}</p></div>
              <div className="rounded-xl bg-slate-50 p-3.5"><p className="text-muted">p50 / p95 Latency</p><p className="mt-1 text-lg font-bold text-ink">{observability.p50_latency_ms ?? "—"} / {observability.p95_latency_ms ?? "—"} ms</p></div>
              <div className="rounded-xl bg-emerald-50 p-3.5"><p className="text-emerald-800">Grounding Rate</p><p className="mt-1 text-xl font-bold text-emerald-900">{observability.grounding_rate}%</p></div>
              <div className="rounded-xl bg-amber-50 p-3.5"><p className="text-amber-800">Abstention Rate</p><p className="mt-1 text-xl font-bold text-amber-900">{observability.abstention_rate}%</p></div>
              <div className="rounded-xl bg-slate-50 p-3.5"><p className="text-muted">Sample Size</p><p className="mt-1 text-xl font-bold text-ink">{observability.sample_size}</p></div>
            </div>
            <div className="flex flex-wrap gap-2 text-xs">
              {Object.entries(observability.language_breakdown).map(([lang, count]) => (
                <span key={lang} className="rounded-full border border-slate-200 bg-white px-3 py-1 font-medium">
                  Language <strong className="uppercase">{lang}</strong>: {count}
                </span>
              ))}
            </div>
          </div>
        )}

        {tab === "analytics" && analytics && (
          <div className="grid gap-6 lg:grid-cols-2 text-xs">
            <div>
              <h3 className="mb-2.5 font-semibold uppercase tracking-wide text-muted">Most-Cited University Documents</h3>
              {analytics.most_cited_documents.length === 0 ? (
                <p className="text-muted">No citation data recorded yet.</p>
              ) : (
                <ul className="space-y-1.5">
                  {analytics.most_cited_documents.map((doc) => (
                    <li key={doc.title} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2">
                      <span className="truncate font-medium text-ink">{doc.title}</span>
                      <span className="ml-2 font-mono font-semibold text-brand">{doc.citations}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <h3 className="mb-2.5 font-semibold uppercase tracking-wide text-muted">Topic Grounding & Abstention Matrix</h3>
              <div className="overflow-x-auto rounded-xl border border-slate-200">
                <table className="w-full text-left">
                  <thead className="bg-slate-50 text-muted">
                    <tr>
                      <th className="px-3 py-2">Topic</th>
                      <th className="px-3 py-2">Total</th>
                      <th className="px-3 py-2">Grounded</th>
                      <th className="px-3 py-2">Abstained %</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {analytics.topic_matrix.map((row) => (
                      <tr key={row.topic}>
                        <td className="px-3 py-2 font-medium">{row.topic}</td>
                        <td className="px-3 py-2">{row.total}</td>
                        <td className="px-3 py-2 text-emerald-700">{row.grounded}</td>
                        <td className="px-3 py-2 text-amber-700">{row.abstention_rate}%</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        )}

        {tab === "evals" && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <p className="text-xs text-muted">
                Benchmark <code>dense</code> vs <code>hybrid</code> vs <code>final</code> retrieval across the multilingual evaluation suite (uses local retriever, zero Groq quota).
              </p>
              <button
                className="inline-flex items-center gap-2 rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
                disabled={busy}
                onClick={async () => {
                  setBusy(true);
                  setError("");
                  setMessage("Running multilingual retrieval evaluation (30 queries)…");
                  try {
                    await triggerAdminEval(accessToken, 30);
                    setMessage("RAG evaluation run completed and saved.");
                    await load();
                  } catch (err) {
                    setMessage("");
                    setError(err instanceof Error ? err.message : "Evaluation failed.");
                  } finally {
                    setBusy(false);
                  }
                }}
                type="button"
              >
                {busy && <LoaderCircle className="animate-spin" size={14} />}
                Run Retrieval Benchmark (30 queries)
              </button>
            </div>
            {evalRuns.length === 0 ? (
              <p className="text-xs text-muted">No evaluation runs recorded yet. Click above to run your first benchmark.</p>
            ) : (
              <div className="space-y-3">
                {evalRuns.map((run) => (
                  <div key={run.id} className="rounded-xl border border-slate-200 p-4 text-xs">
                    <p className="mb-2 font-semibold text-ink">
                      Run {new Date(run.created_at).toLocaleString()} · {run.case_count} queries
                    </p>
                    <div className="grid gap-2 sm:grid-cols-3">
                      {Object.entries(run.results).map(([mode, stats]) => (
                        <div key={mode} className="rounded-lg bg-slate-50 p-3">
                          <p className="font-mono font-semibold uppercase text-brand">{mode}</p>
                          <p className="mt-1">Source Recall@6: <strong>{stats.source_recall_at_6}%</strong></p>
                          <p>Section Recall@6: <strong>{stats.section_recall_at_6}%</strong></p>
                          <p>MRR: <strong>{stats.mrr}</strong> · p95: <strong>{stats.p95_latency_ms} ms</strong></p>
                        </div>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === "reliability" && reliability && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-4 text-xs">
              <div className="rounded-xl bg-emerald-50 p-3"><p className="text-emerald-800">Healthy</p><p className="mt-1 text-xl font-bold text-emerald-900">{reliability.healthy_count}</p></div>
              <div className="rounded-xl bg-rose-50 p-3"><p className="text-rose-800">Degraded</p><p className="mt-1 text-xl font-bold text-rose-900">{reliability.degraded_count}</p></div>
              <div className="rounded-xl bg-amber-50 p-3"><p className="text-amber-800">Warnings</p><p className="mt-1 text-xl font-bold text-amber-900">{reliability.warning_count}</p></div>
              <div className="rounded-xl bg-slate-100 p-3"><p className="text-slate-700">Archived</p><p className="mt-1 text-xl font-bold text-slate-900">{reliability.archived_count}</p></div>
            </div>
            <div className="max-h-72 overflow-y-auto rounded-xl border border-slate-200">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 text-muted">
                  <tr>
                    <th className="px-4 py-2.5">Source file</th>
                    <th className="px-4 py-2.5">Health</th>
                    <th className="px-4 py-2.5">Last verified</th>
                    <th className="px-4 py-2.5">Issue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {reliability.sources.map((s) => (
                    <tr key={s.filename}>
                      <td className="px-4 py-2 font-mono text-[11px]">{s.filename}</td>
                      <td className="px-4 py-2 capitalize font-semibold">{s.health}</td>
                      <td className="px-4 py-2 text-muted">{s.last_verified?.slice(0, 10)}</td>
                      <td className="px-4 py-2 text-slate-600">{s.issue ?? "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {tab === "diff" && (
          <div className="space-y-4">
            <div className="grid gap-3 sm:grid-cols-2">
              <select className="rounded-xl border border-slate-200 px-3 py-2 text-xs" onChange={(e) => setLeftDoc(e.target.value)} value={leftDoc}>
                {documents.map((d) => <option key={d.filename} value={d.filename}>{d.filename}</option>)}
              </select>
              <select className="rounded-xl border border-slate-200 px-3 py-2 text-xs" onChange={(e) => setRightDoc(e.target.value)} value={rightDoc}>
                {documents.map((d) => <option key={d.filename} value={d.filename}>{d.filename}</option>)}
              </select>
            </div>
            <button
              className="inline-flex items-center gap-2 rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
              disabled={busy || !leftDoc || !rightDoc}
              onClick={async () => {
                setBusy(true);
                setError("");
                try {
                  const res = await compareAdminDocumentsApi(accessToken, leftDoc, rightDoc);
                  setDiffResult(res);
                } catch (err) {
                  setError(err instanceof Error ? err.message : "Comparison failed.");
                } finally {
                  setBusy(false);
                }
              }}
              type="button"
            >
              {busy && <LoaderCircle className="animate-spin" size={14} />} Compare Versions
            </button>
            {diffResult && (
              <div className="space-y-2 rounded-xl border border-slate-200 bg-slate-50 p-4 text-xs">
                <p className="font-semibold">
                  Similarity: {(diffResult.similarity_ratio * 100).toFixed(1)}% · +{diffResult.added_count} added · −{diffResult.removed_count} removed · ~{diffResult.modified_count} modified
                </p>
                {diffResult.modified.slice(0, 6).map((m, i) => (
                  <div key={i} className="rounded-lg bg-white p-2.5">
                    <p className="text-rose-700">− {m.before}</p>
                    <p className="text-emerald-700">+ {m.after}</p>
                  </div>
                ))}
                <p className="text-[11px] text-muted">{diffResult.note}</p>
              </div>
            )}
          </div>
        )}

        {tab === "review" && (
          <div className="space-y-3">
            {reviewTasks.length === 0 ? (
              <p className="text-xs text-muted">No flagged or abstained answers awaiting review.</p>
            ) : (
              reviewTasks.map((task) => (
                <div key={task.chat_log_id} className="rounded-xl border border-slate-200 p-3.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-semibold text-ink">Q: {task.message}</span>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase ${task.status === "resolved" ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-800"}`}>
                      {task.issue_type} · {task.status}
                    </span>
                  </div>
                  <p className="mt-1 text-slate-600">A: {task.answer}</p>
                  {task.status === "open" && (
                    <button
                      className="mt-2 inline-flex items-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-800 hover:bg-emerald-100"
                      onClick={async () => {
                        await resolveAdminReviewTask(accessToken, task.chat_log_id, "resolved", "Reviewed by admin.");
                        setMessage("Marked review task resolved.");
                        await load();
                      }}
                      type="button"
                    >
                      <CheckCircle2 size={12} /> Mark Reviewed
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {tab === "notices" && (
          <form
            className="space-y-3"
            onSubmit={async (e) => {
              e.preventDefault();
              if (!noticeTitle.trim() || !noticeBody.trim()) return;
              setBusy(true);
              setError("");
              try {
                await createAdminNoticeApi(accessToken, {
                  title: noticeTitle.trim(),
                  category: noticeCategory,
                  body: noticeBody.trim(),
                  event_date: noticeEventDate || null,
                });
                setNoticeTitle("");
                setNoticeBody("");
                setNoticeEventDate("");
                setMessage("Verified notice / calendar item published.");
              } catch (err) {
                setError(err instanceof Error ? err.message : "Could not publish notice.");
              } finally {
                setBusy(false);
              }
            }}
          >
            <div className="grid gap-3 sm:grid-cols-3">
              <input className="sm:col-span-2 rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setNoticeTitle(e.target.value)} placeholder="Notice or Calendar Event Title" value={noticeTitle} />
              <select className="rounded-xl border border-slate-200 px-3 py-2 text-sm" onChange={(e) => setNoticeCategory(e.target.value)} value={noticeCategory}>
                <option value="academic">Academic Notice</option>
                <option value="admission">Admission Notice</option>
                <option value="exam">Examination Notice</option>
                <option value="calendar">Academic Calendar Date</option>
                <option value="event">University Event</option>
                <option value="administrative">Administrative</option>
              </select>
            </div>
            <input className="rounded-xl border border-slate-200 px-3 py-2 text-xs" onChange={(e) => setNoticeEventDate(e.target.value)} placeholder="Optional Event / Deadline Date (YYYY-MM-DD)" value={noticeEventDate} />
            <textarea className="w-full rounded-xl border border-slate-200 p-3 text-sm" onChange={(e) => setNoticeBody(e.target.value)} placeholder="Verified notice details..." rows={3} value={noticeBody} />
            <button className="rounded-xl bg-brand px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-900 disabled:opacity-50" disabled={busy} type="submit">
              Publish Verified Notice
            </button>
          </form>
        )}

        {tab === "tickets" && (
          <div className="space-y-3">
            {tickets.length === 0 ? (
              <p className="text-xs text-muted">No student helpdesk tickets submitted yet.</p>
            ) : (
              tickets.map((t) => (
                <div key={t.id} className="rounded-xl border border-slate-200 p-3.5 text-xs">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono font-semibold text-brand">{t.ticket_code} · {t.subject}</span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-semibold uppercase">{t.status}</span>
                  </div>
                  <p className="mt-1 text-muted">{t.user_name} ({t.student_id ?? t.user_email}) · {t.category}</p>
                  <p className="mt-1 text-slate-700">{t.description}</p>
                  {t.status !== "resolved" && (
                    <button
                      className="mt-2 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-800 hover:bg-emerald-100"
                      onClick={async () => {
                        await updateAdminTicketApi(accessToken, t.id, "resolved", "Resolved by EU-AI Admin.");
                        setMessage(`Ticket ${t.ticket_code} marked resolved.`);
                        await load();
                      }}
                      type="button"
                    >
                      Mark Resolved
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </section>
  );
}
