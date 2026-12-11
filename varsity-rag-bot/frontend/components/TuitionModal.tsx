"use client";

import { Calculator, ExternalLink, LoaderCircle, X } from "lucide-react";
import { useEffect, useState } from "react";
import {
  estimateTuitionApi,
  getTuitionPrograms,
  type ExtraWaiverOption,
  type TuitionEstimate,
  type TuitionProgramItem,
} from "@/lib/api";

interface TuitionModalProps {
  open: boolean;
  onClose: () => void;
}

const formatBdt = (amount: number) => `BDT ${amount.toLocaleString()}`;

export default function TuitionModal({ open, onClose }: TuitionModalProps) {
  const [programs, setPrograms] = useState<TuitionProgramItem[]>([]);
  const [extraWaivers, setExtraWaivers] = useState<ExtraWaiverOption[]>([]);
  const [selectedProgram, setSelectedProgram] = useState("B.Sc. in CSE");
  const [combinedGpa, setCombinedGpa] = useState("");
  const [withoutFourth, setWithoutFourth] = useState(false);
  const [selectedWaivers, setSelectedWaivers] = useState<string[]>([]);
  const [estimate, setEstimate] = useState<TuitionEstimate | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open) return;
    setError("");
    void getTuitionPrograms()
      .then((data) => {
        setPrograms(data.programs);
        setExtraWaivers(data.extra_waivers);
        if (data.programs.length > 0 && !data.programs.some((p) => p.name === selectedProgram)) {
          setSelectedProgram(data.programs[0].name);
        }
      })
      .catch((caught) => {
        setError(caught instanceof Error ? caught.message : "Could not load fee schedule.");
      });
  }, [open, selectedProgram]);

  if (!open) return null;

  const currentProgramObj = programs.find((p) => p.name === selectedProgram);
  const visibleWaivers = extraWaivers.filter(
    (w) => w.level === "both" || w.level === currentProgramObj?.level,
  );

  const toggleWaiver = (code: string) => {
    setSelectedWaivers((prev) =>
      prev.includes(code) ? prev.filter((item) => item !== code) : [...prev, code],
    );
  };

  const calculate = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError("");
    try {
      const parsedGpa = combinedGpa.trim() ? Number(combinedGpa) : null;
      const result = await estimateTuitionApi({
        program: selectedProgram,
        combined_gpa: Number.isFinite(parsedGpa) ? parsedGpa : null,
        without_fourth_subject: withoutFourth,
        extra_waivers: selectedWaivers,
      });
      setEstimate(result);
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Failed to calculate estimate.");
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
              <Calculator size={18} />
            </div>
            <div>
              <h2 className="text-base font-semibold text-ink">EU Tuition Estimator</h2>
              <p className="text-xs text-muted">Verified Spring 2027 native student fee schedule (BDT)</p>
            </div>
          </div>
          <button
            aria-label="Close tuition estimator"
            className="rounded-xl p-2 text-slate-500 hover:bg-slate-100"
            onClick={onClose}
            type="button"
          >
            <X size={18} />
          </button>
        </div>

        <div className="overflow-y-auto p-6">
          <form className="space-y-4" onSubmit={(e) => void calculate(e)}>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-ink" htmlFor="tuition-program">
                  Academic Program
                </label>
                <select
                  className="w-full rounded-xl border border-slate-200 bg-white px-3 py-2.5 text-sm text-ink outline-none focus:border-brand"
                  id="tuition-program"
                  onChange={(e) => {
                    setSelectedProgram(e.target.value);
                    setEstimate(null);
                  }}
                  value={selectedProgram}
                >
                  {programs.map((prog) => (
                    <option key={prog.name} value={prog.name}>
                      {prog.name} ({prog.credit_hours} cr)
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="mb-1.5 block text-xs font-semibold text-ink" htmlFor="tuition-gpa">
                  Combined GPA ({currentProgramObj?.level === "graduate" ? "SSC+HSC+Bachelor, max 14" : "SSC+HSC, max 10"})
                </label>
                <input
                  className="w-full rounded-xl border border-slate-200 px-3 py-2.5 text-sm text-ink outline-none focus:border-brand"
                  id="tuition-gpa"
                  max={currentProgramObj?.level === "graduate" ? 15 : 10}
                  min={0}
                  onChange={(e) => setCombinedGpa(e.target.value)}
                  placeholder="e.g. 9.50"
                  step="0.01"
                  type="number"
                  value={combinedGpa}
                />
              </div>
            </div>

            {currentProgramObj?.level !== "graduate" && (
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  checked={withoutFourth}
                  onChange={(e) => setWithoutFourth(e.target.checked)}
                  type="checkbox"
                />
                GPA 10.00 achieved <strong>without 4th subject</strong> (eligible for 100% tuition waiver)
              </label>
            )}

            <div>
              <p className="mb-2 text-xs font-semibold text-ink">Additional Waiver Categories (optional)</p>
              <div className="grid gap-2 sm:grid-cols-2">
                {visibleWaivers.map((waiver) => (
                  <label
                    key={waiver.code}
                    className="flex cursor-pointer items-center gap-2 rounded-xl border border-slate-200 px-3 py-2 text-xs text-slate-700 hover:bg-slate-50"
                  >
                    <input
                      checked={selectedWaivers.includes(waiver.code)}
                      onChange={() => toggleWaiver(waiver.code)}
                      type="checkbox"
                    />
                    <span className="flex-1">{waiver.label}</span>
                    <span className="font-mono text-[11px] font-semibold text-brand">{waiver.percent}%</span>
                  </label>
                ))}
              </div>
            </div>

            <button
              className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-brand px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-emerald-900 disabled:opacity-50"
              disabled={loading || !selectedProgram}
              type="submit"
            >
              {loading && <LoaderCircle className="animate-spin" size={16} />}
              Calculate transparent breakdown
            </button>
          </form>

          {error && (
            <p className="mt-4 rounded-xl bg-rose-50 p-3 text-xs text-rose-800" role="alert">
              {error}
            </p>
          )}

          {estimate && (
            <div className="mt-5 rounded-2xl border border-emerald-200 bg-emerald-50/40 p-5">
              <div className="flex flex-wrap items-baseline justify-between gap-2 border-b border-emerald-100 pb-3">
                <div>
                  <p className="text-xs font-semibold uppercase tracking-wide text-brand">
                    {estimate.program} · {estimate.effective_term}
                  </p>
                  <p className="mt-1 text-2xl font-bold text-ink">
                    {formatBdt(estimate.estimated_total_cost)}
                  </p>
                </div>
                <span className="rounded-full bg-emerald-100 px-3 py-1 text-xs font-semibold text-emerald-900">
                  {estimate.applied_waiver_percent}% waiver applied
                </span>
              </div>

              <dl className="mt-3 space-y-1.5 text-xs text-slate-700">
                <div className="flex justify-between">
                  <dt>Base tuition ({estimate.credit_hours} credits × {formatBdt(estimate.credit_rate)})</dt>
                  <dd className="font-mono font-medium">{formatBdt(estimate.base_tuition)}</dd>
                </div>
                <div className="flex justify-between text-emerald-800">
                  <dt>Tuition waiver discount ({estimate.applied_waiver_percent}%)</dt>
                  <dd className="font-mono font-medium">− {formatBdt(estimate.waiver_discount)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt>Net tuition after waiver</dt>
                  <dd className="font-mono font-medium">{formatBdt(estimate.net_tuition)}</dd>
                </div>
                <div className="flex justify-between">
                  <dt>Registration, admission & other fixed fees</dt>
                  <dd className="font-mono font-medium">{formatBdt(estimate.non_tuition_fees)}</dd>
                </div>
                {estimate.payable_at_admission !== null && (
                  <div className="flex justify-between border-t border-emerald-100 pt-2 font-semibold text-ink">
                    <dt>Payable during admission</dt>
                    <dd className="font-mono">{formatBdt(estimate.payable_at_admission)}</dd>
                  </div>
                )}
                {estimate.special_package_cost !== null && (
                  <div className="flex justify-between text-brand">
                    <dt>Published Special Package total</dt>
                    <dd className="font-mono font-semibold">{formatBdt(estimate.special_package_cost)}</dd>
                  </div>
                )}
              </dl>

              <ul className="mt-4 space-y-1 border-t border-emerald-100 pt-3 text-[11px] leading-5 text-slate-600">
                {estimate.disclaimers.map((note, idx) => (
                  <li key={idx}>• {note}</li>
                ))}
              </ul>
              <div className="mt-3 flex flex-wrap gap-3 text-[11px]">
                <a
                  className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
                  href={estimate.source_url}
                  rel="noopener noreferrer"
                  target="_blank"
                >
                  Official Tuition Page <ExternalLink size={11} />
                </a>
                <a
                  className="inline-flex items-center gap-1 font-medium text-brand hover:underline"
                  href={estimate.waiver_source_url}
                  rel="noopener noreferrer"
                  target="_blank"
                >
                  Official Waivers Page <ExternalLink size={11} />
                </a>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
