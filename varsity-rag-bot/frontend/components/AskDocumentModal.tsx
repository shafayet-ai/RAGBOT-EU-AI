"use client";

import { FileText, FileUp, LoaderCircle, Send, Trash2, X } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import MarkdownAnswer from "@/components/MarkdownAnswer";
import {
  askUserDocumentApi,
  deleteUserDocumentApi,
  listUserDocuments,
  uploadUserDocumentApi,
  type UserDocumentItem,
} from "@/lib/api";

interface AskDocumentModalProps {
  open: boolean;
  accessToken: string | null;
  onClose: () => void;
}

export default function AskDocumentModal({
  open,
  accessToken,
  onClose,
}: AskDocumentModalProps) {
  const [docs, setDocs] = useState<UserDocumentItem[]>([]);
  const [selectedId, setSelectedId] = useState<string>("");
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [citations, setCitations] = useState<{ page: number; snippet: string }[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const refresh = useCallback(async () => {
    if (!accessToken) return;
    try {
      const list = await listUserDocuments(accessToken);
      setDocs(list);
      if (list.length > 0 && !list.some((d) => d.id === selectedId)) {
        setSelectedId(list[0].id);
      }
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not load your documents.");
    }
  }, [accessToken, selectedId]);

  useEffect(() => {
    if (open) void refresh();
  }, [open, refresh]);

  if (!open) return null;

  const upload = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0];
    if (!accessToken || !file) return;
    setBusy(true);
    setError("");
    try {
      const created = await uploadUserDocumentApi(accessToken, file);
      await refresh();
      setSelectedId(created.id);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Upload failed.");
    } finally {
      setBusy(false);
      event.target.value = "";
    }
  };

  const remove = async (id: string) => {
    if (!accessToken) return;
    setBusy(true);
    setError("");
    try {
      await deleteUserDocumentApi(accessToken, id);
      if (selectedId === id) {
        setSelectedId("");
        setAnswer("");
        setCitations([]);
      }
      await refresh();
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Delete failed.");
    } finally {
      setBusy(false);
    }
  };

  const ask = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!accessToken || !selectedId || !question.trim()) return;
    setBusy(true);
    setError("");
    try {
      const res = await askUserDocumentApi(accessToken, selectedId, question.trim(), "en");
      setAnswer(res.answer);
      setCitations(res.citations);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not answer from document.");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-xs">
      <div className="flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-emerald-50 text-brand">
              <FileText size={18} />
            </div>
            <div>
              <h2 className="text-base font-semibold text-ink">Ask Your Document</h2>
              <p className="text-xs text-muted">Private PDF, DOCX, Markdown, or TXT (max 10 MiB) with page citations</p>
            </div>
          </div>
          <button aria-label="Close" className="rounded-xl p-2 text-slate-500 hover:bg-slate-100" onClick={onClose} type="button">
            <X size={18} />
          </button>
        </div>

        <div className="space-y-4 overflow-y-auto p-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-xs font-semibold text-ink">Your uploaded documents ({docs.length})</p>
            <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl bg-brand px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-900">
              <FileUp size={14} /> Upload PDF / DOCX / TXT
              <input accept=".pdf,.docx,.md,.txt" className="sr-only" disabled={busy} onChange={(e) => void upload(e)} type="file" />
            </label>
          </div>

          {docs.length === 0 ? (
            <p className="rounded-2xl border border-dashed border-slate-200 p-5 text-center text-xs text-muted">
              Upload a course outline, syllabus, assignment brief, or notice to start asking questions.
            </p>
          ) : (
            <div className="flex flex-wrap gap-2">
              {docs.map((doc) => (
                <div
                  key={doc.id}
                  className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs ${
                    selectedId === doc.id
                      ? "border-emerald-300 bg-emerald-50 text-brand"
                      : "border-slate-200 bg-white text-slate-700"
                  }`}
                >
                  <button className="font-medium" onClick={() => setSelectedId(doc.id)} type="button">
                    {doc.filename} ({doc.page_count}p)
                  </button>
                  <button aria-label="Delete" className="text-slate-400 hover:text-rose-600" onClick={() => void remove(doc.id)} type="button">
                    <Trash2 size={13} />
                  </button>
                </div>
              ))}
            </div>
          )}

          {selectedId && (
            <form className="flex gap-2" onSubmit={(e) => void ask(e)}>
              <input
                className="flex-1 rounded-xl border border-slate-200 px-3 py-2.5 text-sm text-ink outline-none focus:border-brand"
                disabled={busy}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask a question about this document..."
                value={question}
              />
              <button
                className="inline-flex items-center gap-1.5 rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
                disabled={busy || !question.trim()}
                type="submit"
              >
                {busy ? <LoaderCircle className="animate-spin" size={16} /> : <Send size={15} />}
                Ask
              </button>
            </form>
          )}

          {error && <p className="rounded-xl bg-rose-50 p-3 text-xs text-rose-800">{error}</p>}

          {answer && (
            <div className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
              <MarkdownAnswer content={answer} />
              {citations.length > 0 && (
                <div className="border-t border-slate-200 pt-3">
                  <p className="mb-1.5 text-[11px] font-semibold uppercase tracking-wide text-muted">
                    Document references
                  </p>
                  <ul className="space-y-1.5 text-xs text-slate-600">
                    {citations.map((c, idx) => (
                      <li key={idx} className="rounded-lg bg-white p-2.5">
                        <span className="font-mono font-semibold text-brand">[Page {c.page}]</span> {c.snippet}…
                      </li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
