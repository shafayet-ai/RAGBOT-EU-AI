"use client";

import { CheckCircle2, ClipboardCheck, ExternalLink, LoaderCircle, X, XCircle } from "lucide-react";
import { useState } from "react";
import {
  checkAdmissionEligibilityApi,
  type AdmissionCheckResult,
} from "@/lib/api";

interface AdmissionModalProps {
  open: boolean;
  onClose: () => void;
}

const PROGRAMS = [
  "B.Sc. in CSE",
  "B.Sc. in EEE",
  "B.Sc. in Civil Engineering",
  "Bachelor of Pharmacy",
  "BBA",
  "BBA in IFBI",
  "B.A. (Hons.) in English",
  "LL.B. (Hons.)",
  "MBA (Regular)",
  "EMBA",
  "LL.M. (LL.B Graduates)",
  "M.A. in ELL (English Graduate)",
];

export default function AdmissionModal({ open, onClose }: AdmissionModalProps) {
  const [program, setProgram] = useState("B.Sc. in CSE");
  const [track, setTrack] = useState<"ssc_hsc" | "english_medium" | "diploma" | "graduate">("ssc_hsc");
  const [sscGpa, setSscGpa] = useState("");
  const [hscGpa, setHscGpa] = useState("");
  const [diplomaCgpa, setDiplomaCgpa] = useState("");
  const [bachelorCgpa, setBachelorCgpa] = useState("");
  const [workYears, setWorkYears] = useState("0");
  const [hasHonors, setHasHonors] = useState(false);
  const [hasPhysMath, setHasPhysMath] = useState(true);
  const [scienceBg, setScienceBg] = useState(true);
  const [ffWard, setFfWard] = useState(false);
  const [result, setResult] = useState<AdmissionCheckResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  if (!open) return null;

  const isGraduate =
    track === "graduate" ||
    ["MBA (Regular)", "EMBA", "LL.M. (LL.B Graduates)", "M.A. in ELL (English Graduate)"].includes(program);
  const isEngineering = ["B.Sc. in CSE", "B.Sc. in EEE", "B.Sc. in Civil Engineering"].includes(program);
  const isPharmacy = program === "Bachelor of Pharmacy";

  const submit = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const res = await checkAdmissionEligibilityApi({
        program,
        education_track: isGraduate ? "graduate" : track,
        ssc_gpa: sscGpa.trim() ? Number(sscGpa) : null,
        hsc_gpa: hscGpa.trim() ? Number(hscGpa) : null,
        diploma_cgpa: diplomaCgpa.trim() ? Number(diplomaCgpa) : null,
        bachelor_cgpa: bachelorCgpa.trim() ? Number(bachelorCgpa) : null,
        work_experience_years: Number(workYears) || 0,
        has_four_year_honors: hasHonors,
        has_physics_and_math: hasPhysMath,
        science_background: scienceBg,
        freedom_fighter_ward: ffWard,
      });
      setResult(res);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Could not check eligibility.");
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
              <ClipboardCheck size={18} />
            </div>
            <div>
              <h2 className="text-base font-semibold text-ink">Admission Eligibility Checker</h2>
              <p className="text-xs text-muted">Checked against verified Eastern University admission criteria</p>
            </div>
          </div>
          <button aria-label="Close" className="rounded-xl p-2 text-slate-500 hover:bg-slate-100" onClick={onClose} type="button">
            <X size={18} />
          </button>
        </div>

        <div className="overflow-y-auto p-6">
          <form className="space-y-4" onSubmit={(e) => void submit(e)}>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1 block text-xs font-semibold text-ink">Target Program</label>
                <select
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-ink"
                  onChange={(e) => {
                    setProgram(e.target.value);
                    setResult(null);
                  }}
                  value={program}
                >
                  {PROGRAMS.map((p) => (
                    <option key={p} value={p}>{p}</option>
                  ))}
                </select>
              </div>
              {!isGraduate && (
                <div>
                  <label className="mb-1 block text-xs font-semibold text-ink">Education Track</label>
                  <select
                    className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-ink"
                    onChange={(e) => setTrack(e.target.value as typeof track)}
                    value={track}
                  >
                    <option value="ssc_hsc">SSC & HSC (National)</option>
                    <option value="english_medium">English Medium (O / A-Level)</option>
                    <option value="diploma">4-Year Diploma</option>
                  </select>
                </div>
              )}
            </div>

            {isGraduate ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-ink">Bachelor CGPA (out of 4.00)</label>
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" max={4} min={0} onChange={(e) => setBachelorCgpa(e.target.value)} placeholder="e.g. 3.00" step="0.01" type="number" value={bachelorCgpa} />
                </div>
                {program === "EMBA" && (
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-ink">Work Experience (years)</label>
                    <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" min={0} onChange={(e) => setWorkYears(e.target.value)} step="0.5" type="number" value={workYears} />
                  </div>
                )}
                {program === "EMBA" && (
                  <label className="col-span-2 flex items-center gap-2 text-xs text-slate-700">
                    <input checked={hasHonors} onChange={(e) => setHasHonors(e.target.checked)} type="checkbox" />
                    I hold a 4-year Bachelor (Honors) degree
                  </label>
                )}
              </div>
            ) : track === "diploma" ? (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-ink">SSC GPA (out of 5.00)</label>
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" max={5} min={0} onChange={(e) => setSscGpa(e.target.value)} step="0.01" type="number" value={sscGpa} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-ink">4-Year Diploma CGPA (out of 4.00)</label>
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" max={4} min={0} onChange={(e) => setDiplomaCgpa(e.target.value)} step="0.01" type="number" value={diplomaCgpa} />
                </div>
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-semibold text-ink">SSC GPA (out of 5.00)</label>
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" max={5} min={0} onChange={(e) => setSscGpa(e.target.value)} placeholder="e.g. 4.50" step="0.01" type="number" value={sscGpa} />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-semibold text-ink">HSC GPA (out of 5.00)</label>
                  <input className="w-full rounded-xl border border-slate-200 px-3 py-2 text-sm" max={5} min={0} onChange={(e) => setHscGpa(e.target.value)} placeholder="e.g. 4.25" step="0.01" type="number" value={hscGpa} />
                </div>
              </div>
            )}

            <div className="space-y-1.5 text-xs text-slate-700">
              {isEngineering && (
                <label className="flex items-center gap-2">
                  <input checked={hasPhysMath} onChange={(e) => setHasPhysMath(e.target.checked)} type="checkbox" />
                  Completed Physics & Mathematics in HSC / A-Level / Equivalent
                </label>
              )}
              {isPharmacy && (
                <label className="flex items-center gap-2">
                  <input checked={scienceBg} onChange={(e) => setScienceBg(e.target.checked)} type="checkbox" />
                  Science background in SSC & HSC
                </label>
              )}
              {!isGraduate && (
                <label className="flex items-center gap-2">
                  <input checked={ffWard} onChange={(e) => setFfWard(e.target.checked)} type="checkbox" />
                  Ward of Freedom Fighter (min 5.00 combined GPA criterion)
                </label>
              )}
            </div>

            <button
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
              disabled={loading}
              type="submit"
            >
              {loading && <LoaderCircle className="animate-spin" size={16} />}
              Check eligibility
            </button>
          </form>

          {error && <p className="mt-4 rounded-xl bg-rose-50 p-3 text-xs text-rose-800">{error}</p>}

          {result && (
            <div className={`mt-5 space-y-3 rounded-2xl border p-5 text-xs ${result.eligible ? "border-emerald-200 bg-emerald-50/50" : "border-rose-200 bg-rose-50/50"}`}>
              <div className="flex items-center gap-2 font-semibold text-sm">
                {result.eligible ? (
                  <CheckCircle2 size={18} className="text-emerald-700" />
                ) : (
                  <XCircle size={18} className="text-rose-700" />
                )}
                <span>{result.status_label}</span>
              </div>
              {result.met_requirements.length > 0 && (
                <div>
                  <p className="font-semibold text-emerald-900">Criteria met:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-700">
                    {result.met_requirements.map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
              )}
              {result.missing_requirements.length > 0 && (
                <div>
                  <p className="font-semibold text-rose-900">Missing / unmet requirements:</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4 text-rose-800">
                    {result.missing_requirements.map((m, i) => <li key={i}>{m}</li>)}
                  </ul>
                </div>
              )}
              <div>
                <p className="font-semibold text-ink">Next steps:</p>
                <ul className="mt-1 list-disc space-y-0.5 pl-4 text-slate-700">
                  {result.next_steps.map((s, i) => <li key={i}>{s}</li>)}
                </ul>
              </div>
              <div className="flex flex-wrap gap-3 pt-1 text-[11px]">
                {result.sources.map((src) => (
                  <a key={src.url} className="inline-flex items-center gap-1 font-medium text-brand hover:underline" href={src.url} rel="noopener noreferrer" target="_blank">
                    {src.title} <ExternalLink size={11} />
                  </a>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
