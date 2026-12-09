import { useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Loader2, ShieldCheck, Upload, X } from "lucide-react";
import { apiFetch, getApiBase, getStoredTokens } from "../../api/client";
import { useToast } from "../../components/ToastContext";

const STANDARDS = [
  "NEP 2020",
  "AICTE",
  "ABET",
  "AWS Cloud Certification",
  "GCP Cloud Certification",
  "Custom Uploaded Syllabus",
];

export function GapAnalyzerPage() {
  const [courseId, setCourseId] = useState("");
  const [standard, setStandard] = useState("NEP 2020");
  const [referenceText, setReferenceText] = useState("");
  const [file, setFile] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [report, setReport] = useState(null);
  const fileRef = useRef(null);
  const { showToast } = useToast();

  const { data: courseList } = useQuery({
    queryKey: ["courses-for-gap"],
    queryFn: () => apiFetch("/courses?page_size=50"),
  });

  const readyCourses = (courseList?.items || []).filter((c) => c.latest_version_no || c.status === "ready");
  const activeCourseId = courseId || readyCourses[0]?.id || "";

  const handleAnalyze = async (e) => {
    e.preventDefault();
    if (!activeCourseId) {
      showToast("Generate a course curriculum first", "error");
      return;
    }
    setAnalyzing(true);
    try {
      const fd = new FormData();
      fd.append("course_id", activeCourseId);
      fd.append("standard", standard);
      fd.append("reference_text", referenceText);
      if (file) fd.append("syllabus_file", file);

      const { access } = getStoredTokens();
      const res = await fetch(`${getApiBase()}/tools/gap-analyzer`, {
        method: "POST",
        headers: access ? { Authorization: `Bearer ${access}` } : {},
        body: fd,
      });
      if (!res.ok) throw new Error("Gap analysis failed");
      const data = await res.json();
      setReport(data);
      showToast("Gap analysis complete!", "success");
    } catch {
      showToast("Failed to run gap analysis", "error");
    } finally {
      setAnalyzing(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Industry &amp; Accreditation Gap Analyzer</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Compare a generated course against accreditation standards (NEP 2020, AICTE, ABET, AWS/GCP) or an uploaded syllabus.
        </p>
      </div>

      <form
        onSubmit={handleAnalyze}
        className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex items-center gap-2.5">
          <span className="icon-badge-glass">
            <ShieldCheck className="h-4 w-4" />
          </span>
          <h2 className="font-semibold">Audit Configuration</h2>
        </div>

        {readyCourses.length === 0 ? (
          <p className="text-sm text-slate-500">
            No generated courses found yet. Create and generate a course first to audit it.
          </p>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="gap-course" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                  Generated Course
                </label>
                <select
                  id="gap-course"
                  value={activeCourseId}
                  onChange={(e) => setCourseId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  {readyCourses.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.title}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label htmlFor="gap-standard" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                  Benchmark / Standard
                </label>
                <select
                  id="gap-standard"
                  value={standard}
                  onChange={(e) => setStandard(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  {STANDARDS.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>
            </div>

            <div className="space-y-2">
              <span className="block text-xs font-medium text-slate-600 dark:text-slate-400">
                Optional: Upload reference syllabus or paste benchmark topics
              </span>
              <div className="flex flex-wrap items-center gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-950/50">
                <label
                  htmlFor="gap-file-input"
                  className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-indigo-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-indigo-700 shadow-sm hover:bg-indigo-50 dark:border-indigo-700 dark:bg-slate-900 dark:text-indigo-300"
                >
                  <Upload className="h-3.5 w-3.5" />
                  Choose File
                </label>
                <input
                  ref={fileRef}
                  id="gap-file-input"
                  type="file"
                  accept=".pdf,.docx,.txt,.md"
                  onChange={(e) => setFile(e.target.files?.[0] || null)}
                  className="sr-only"
                />
                {file ? (
                  <div className="flex flex-1 items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-900">
                    <span className="truncate font-medium">{file.name}</span>
                    <button
                      type="button"
                      onClick={() => {
                        setFile(null);
                        if (fileRef.current) fileRef.current.value = "";
                      }}
                      className="rounded p-0.5 text-slate-400 hover:text-slate-600"
                    >
                      <X className="h-3.5 w-3.5" />
                    </button>
                  </div>
                ) : (
                  <span className="text-xs text-slate-500">No file chosen · PDF, DOCX, TXT, MD</span>
                )}
              </div>
              <textarea
                rows={2}
                value={referenceText}
                onChange={(e) => setReferenceText(e.target.value)}
                placeholder="Or paste target syllabus / certification objectives here..."
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
            </div>

            <button
              type="submit"
              disabled={analyzing}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            >
              {analyzing ? <Loader2 className="h-4 w-4 animate-spin" /> : <ShieldCheck className="h-4 w-4" />}
              {analyzing ? "Analyzing..." : "Run Gap Analysis"}
            </button>
          </>
        )}
      </form>

      {report && (
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-6 flex flex-wrap items-center justify-between gap-4 dark:border-slate-800 dark:bg-slate-900">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                Benchmark: {report.standard}
              </div>
              <h2 className="text-xl font-bold mt-0.5">{report.course_title}</h2>
            </div>
            <div className="text-right">
              <div className="text-3xl font-bold text-indigo-600 dark:text-blue-300">{report.coverage_score}%</div>
              <div className="text-xs text-slate-500">Alignment Score</div>
            </div>
          </div>

          <div className="grid gap-4 md:grid-cols-2">
            {[
              { title: "Missing Topics", items: report.missing_topics, tone: "amber" },
              { title: "Industry Skill Gaps", items: report.skill_gaps, tone: "rose" },
              { title: "Bloom's Level Imbalances", items: report.bloom_imbalances, tone: "indigo" },
              { title: "Strengths", items: report.strengths, tone: "emerald" },
            ].map((sec) => (
              <div
                key={sec.title}
                className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2.5 dark:border-slate-800 dark:bg-slate-900"
              >
                <h3 className="font-semibold flex items-center gap-2 text-sm">
                  {sec.tone === "emerald" ? (
                    <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  ) : (
                    <AlertTriangle className="h-4 w-4 text-amber-600" />
                  )}
                  {sec.title}
                </h3>
                <ul className="space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                  {(sec.items || []).map((item, i) => (
                    <li key={i} className="rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
                      {item}
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </div>

          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2 dark:border-slate-800 dark:bg-slate-900">
            <h3 className="font-semibold text-sm">Recommended Improvements</h3>
            <ul className="space-y-1.5 text-xs text-slate-700 dark:text-slate-300">
              {(report.recommendations || []).map((rec, i) => (
                <li key={i} className="rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
                  {i + 1}. {rec}
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
