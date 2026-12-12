import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Download, FileQuestion, Loader2, RefreshCw, Sparkles, Trash2 } from "lucide-react";
import { apiFetch, ApiError, getApiBase, getStoredTokens } from "../../api/client";
import { useToast } from "../../components/ToastContext";

const QUESTION_TYPES = [
  { id: "mcq", label: "MCQs" },
  { id: "short_answer", label: "Short Answer (Part A · 2M)" },
  { id: "scenario", label: "Descriptive / Scenario (Part B · 10M)" },
];

const ROMAN = ["I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII"];

function unitRoman(unitId, idx) {
  const digits = String(unitId || "").replace(/\D/g, "");
  const n = digits ? Number(digits) : idx + 1;
  return ROMAN[n - 1] || String(n);
}

export function QuestionBankPage() {
  const [courseId, setCourseId] = useState("");
  const [unitId, setUnitId] = useState("all");
  const [selectedTypes, setSelectedTypes] = useState(["short_answer", "scenario"]);
  const [countPerUnit, setCountPerUnit] = useState(6);
  const [generating, setGenerating] = useState(false);
  const [showAnswers, setShowAnswers] = useState(false);
  const [result, setResult] = useState(null);
  const [busyQbId, setBusyQbId] = useState("");
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const { data: savedQuestionBanks = [] } = useQuery({
    queryKey: ["saved-question-banks"],
    queryFn: () => apiFetch("/tools/question-banks"),
  });

  const { data: courseList } = useQuery({
    queryKey: ["courses-for-tools"],
    queryFn: () => apiFetch("/courses?page_size=50"),
  });

  const readyCourses = (courseList?.items || []).filter((c) => c.latest_version_no || c.status === "ready");
  const activeCourseId = courseId || readyCourses[0]?.id || "";

  const { data: versions } = useQuery({
    queryKey: ["course-versions-tool", activeCourseId],
    queryFn: () => apiFetch(`/courses/${activeCourseId}/versions`),
    enabled: Boolean(activeCourseId),
  });

  const units = versions?.[0]?.content_json?.units || [];

  const toggleType = (id) => {
    setSelectedTypes((prev) =>
      prev.includes(id) ? (prev.length > 1 ? prev.filter((x) => x !== id) : prev) : [...prev, id]
    );
  };

  const handleGenerate = async (e) => {
    e.preventDefault();
    if (!activeCourseId) {
      showToast("Generate a course curriculum first", "error");
      return;
    }
    setGenerating(true);
    try {
      const data = await apiFetch("/tools/question-bank", {
        method: "POST",
        body: JSON.stringify({
          course_id: activeCourseId,
          unit_id: unitId,
          question_types: selectedTypes,
          count_per_unit: Number(countPerUnit),
        }),
      });
      setResult(data);
      queryClient.invalidateQueries({ queryKey: ["saved-question-banks"] });
      showToast(`Generated and saved ${data.questions.length} questions!`, "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to generate questions", "error");
    } finally {
      setGenerating(false);
    }
  };

  const handleRegenerateSaved = async (qbId) => {
    if (!qbId) return;
    setBusyQbId(qbId);
    try {
      const updated = await apiFetch(`/tools/question-banks/${qbId}/regenerate`, {
        method: "POST",
      });
      if (!result || result.id === qbId) {
        setResult(updated);
      }
      queryClient.invalidateQueries({ queryKey: ["saved-question-banks"] });
      showToast(`Regenerated ${updated.questions.length} questions!`, "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to regenerate question bank", "error");
    } finally {
      setBusyQbId("");
    }
  };

  const handleDeleteSaved = async (qbId) => {
    if (!qbId) return;
    setBusyQbId(qbId);
    try {
      await apiFetch(`/tools/question-banks/${qbId}`, { method: "DELETE" });
      if (result?.id === qbId) {
        setResult(null);
      }
      queryClient.invalidateQueries({ queryKey: ["saved-question-banks"] });
      showToast("Question bank deleted", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to delete question bank", "error");
    } finally {
      setBusyQbId("");
    }
  };

  const handleExport = async (format) => {
    if (!result?.questions?.length) return;
    const { access } = getStoredTokens();
    try {
      const res = await fetch(`${getApiBase()}/tools/question-bank/export`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(access ? { Authorization: `Bearer ${access}` } : {}),
        },
        body: JSON.stringify({
          course_title: result.course_title,
          branch: result.branch,
          regulation: result.regulation,
          programme: result.programme,
          subject_code: result.subject_code,
          year_semester: result.year_semester,
          include_answers: showAnswers,
          questions: result.questions,
          format,
        }),
      });
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${result.course_title.replace(/\s+/g, "_")}_question_bank.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      showToast("Failed to export question bank", "error");
    }
  };

  // Group questions by unit
  const groupedUnits = (() => {
    if (!result?.questions) return [];
    const order = [];
    const map = {};
    for (const q of result.questions) {
      if (!map[q.unit_id]) {
        order.push(q.unit_id);
        map[q.unit_id] = [];
      }
      map[q.unit_id].push(q);
    }
    return order.map((id, idx) => ({
      unitId: id,
      roman: unitRoman(id, idx),
      partA: map[id].filter((q) => q.part === "A"),
      partB: map[id].filter((q) => q.part === "B"),
    }));
  })();

  return (
    <div className="space-y-6 animate-fade-up">
      <div>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">AI Question Bank &amp; Quiz Generator</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Generate unit-wise Part A (2M) &amp; Part B (10M) university question banks tagged by Bloom&apos;s level (L1–L6) and Course Outcomes.
        </p>
      </div>

      <form
        onSubmit={handleGenerate}
        className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900"
      >
        <div className="flex items-center gap-2.5">
          <span className="icon-badge-glass">
            <FileQuestion className="h-4 w-4" />
          </span>
          <h2 className="font-semibold">Configure Question Bank</h2>
        </div>

        {readyCourses.length === 0 ? (
          <p className="text-sm text-slate-500">
            No generated courses found yet. Create and generate a course first to build a question bank.
          </p>
        ) : (
          <>
            <div className="grid gap-4 sm:grid-cols-3">
              <div>
                <label htmlFor="qb-course" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                  Course
                </label>
                <select
                  id="qb-course"
                  value={activeCourseId}
                  onChange={(e) => {
                    setCourseId(e.target.value);
                    setUnitId("all");
                  }}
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
                <label htmlFor="qb-unit" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                  Unit
                </label>
                <select
                  id="qb-unit"
                  value={unitId}
                  onChange={(e) => setUnitId(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                >
                  <option value="all">All Units ({units.length})</option>
                  {units.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.id}: {u.title}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label htmlFor="qb-count" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                  Questions per unit
                </label>
                <input
                  id="qb-count"
                  type="number"
                  min={2}
                  max={10}
                  value={countPerUnit}
                  onChange={(e) => setCountPerUnit(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-medium text-slate-600 dark:text-slate-400">Types:</span>
                {QUESTION_TYPES.map((t) => {
                  const active = selectedTypes.includes(t.id);
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() => toggleType(t.id)}
                      className={`rounded-full px-3 py-1 font-medium border transition ${
                        active
                          ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-200"
                          : "border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300"
                      }`}
                    >
                      {t.label}
                    </button>
                  );
                })}
              </div>

              <button
                type="submit"
                disabled={generating}
                className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
              >
                {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
                {generating ? "Generating..." : "Generate Question Bank"}
              </button>
            </div>
          </>
        )}
      </form>

      {savedQuestionBanks.length > 0 && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold">
              Stored Question Banks ({savedQuestionBanks.length})
            </h2>
            <span className="text-xs text-slate-500">
              Click any bank to open, regenerate, or delete
            </span>
          </div>
          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {savedQuestionBanks.map((qb) => {
              const isSelected = result?.id === qb.id;
              const isBusy = busyQbId === qb.id;
              return (
                <div
                  key={qb.id}
                  onClick={() => setResult(qb)}
                  className={`cursor-pointer rounded-xl border p-3 transition flex items-start justify-between gap-2 ${
                    isSelected
                      ? "border-indigo-500 bg-indigo-50/70 dark:border-blue-400 dark:bg-indigo-950/40"
                      : "border-slate-200 bg-slate-50/60 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-800/40"
                  }`}
                >
                  <div className="min-w-0">
                    <div className="text-xs font-semibold truncate">{qb.course_title}</div>
                    <div className="text-[11px] text-slate-500 truncate">
                      {qb.unit_label} · {qb.questions?.length || 0} Qs
                    </div>
                  </div>
                  <div className="flex items-center gap-1 shrink-0" onClick={(e) => e.stopPropagation()}>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleRegenerateSaved(qb.id)}
                      title="Regenerate question bank"
                      className="rounded p-1.5 text-slate-500 hover:bg-indigo-100 hover:text-indigo-700 disabled:opacity-50 dark:hover:bg-indigo-950 dark:hover:text-blue-300"
                    >
                      <RefreshCw className={`h-3.5 w-3.5 ${isBusy ? "animate-spin" : ""}`} />
                    </button>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleDeleteSaved(qb.id)}
                      title="Delete question bank"
                      className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50 dark:hover:bg-rose-950/50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {result && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-6 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <span className="text-xs font-medium text-slate-500">
              {result.questions.length} questions across {groupedUnits.length} unit(s)
            </span>
            <div className="flex flex-wrap items-center gap-2">
              {result.id && (
                <>
                  <button
                    type="button"
                    disabled={busyQbId === result.id}
                    onClick={() => handleRegenerateSaved(result.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 disabled:opacity-60 dark:border-slate-700 dark:hover:bg-slate-800"
                  >
                    <RefreshCw className={`h-3.5 w-3.5 ${busyQbId === result.id ? "animate-spin" : ""}`} />
                    Regenerate
                  </button>
                  <button
                    type="button"
                    disabled={busyQbId === result.id}
                    onClick={() => handleDeleteSaved(result.id)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 px-3 py-1.5 text-xs font-semibold text-rose-600 hover:bg-rose-50 disabled:opacity-60 dark:border-rose-900/60 dark:text-rose-400 dark:hover:bg-rose-950/40"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                    Delete
                  </button>
                </>
              )}
              <button
                type="button"
                onClick={() => setShowAnswers((v) => !v)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                {showAnswers ? "Hide Answer Keys" : "Include Answer Keys"}
              </button>
              <button
                type="button"
                onClick={() => handleExport("pdf")}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
              >
                <Download className="h-3.5 w-3.5" />
                Export PDF
              </button>
              <button
                type="button"
                onClick={() => handleExport("md")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
              >
                <Download className="h-3.5 w-3.5" />
                Markdown
              </button>
            </div>
          </div>

          {/* University Header Box */}
          <div className="overflow-x-auto">
            <table className="w-full border-collapse border border-slate-400 text-xs text-center dark:border-slate-600">
              <tbody>
                <tr className="font-bold bg-slate-50/80 dark:bg-slate-800/60">
                  <td colSpan={2} className="border border-slate-400 px-3 py-2 dark:border-slate-600">
                    CURRICULUMFORGE INSTITUTE OF TECHNOLOGY
                  </td>
                </tr>
                <tr className="font-semibold">
                  <td className="border border-slate-400 px-3 py-1.5 w-1/2 dark:border-slate-600">
                    BRANCH : {result.branch}
                  </td>
                  <td className="border border-slate-400 px-3 py-1.5 w-1/2 dark:border-slate-600">
                    REGULATION : {result.regulation}
                  </td>
                </tr>
                <tr className="font-semibold">
                  <td className="border border-slate-400 px-3 py-1.5 dark:border-slate-600">
                    Course: {result.programme}
                  </td>
                  <td className="border border-slate-400 px-3 py-1.5 uppercase dark:border-slate-600">
                    SUBJECT: {result.course_title}
                  </td>
                </tr>
                <tr className="font-semibold">
                  <td className="border border-slate-400 px-3 py-1.5 dark:border-slate-600">
                    Subject Code: {result.subject_code}
                  </td>
                  <td className="border border-slate-400 px-3 py-1.5 dark:border-slate-600">
                    Year and Semester: {result.year_semester}
                  </td>
                </tr>
                <tr className="font-bold bg-slate-50/80 dark:bg-slate-800/60">
                  <td colSpan={2} className="border border-slate-400 px-3 py-1.5 tracking-wide dark:border-slate-600">
                    QUESTION BANK
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          {/* Unit Tables */}
          {groupedUnits.map((grp) => {
            let counter = 1;
            const coLabel = (raw) => String(raw || "1").replace(/^CO|^LO/i, "") || "1";
            return (
              <div key={grp.unitId} className="space-y-2">
                <h3 className="text-center text-sm font-bold tracking-wide">
                  UNIT {grp.roman}
                </h3>
                <div className="overflow-x-auto">
                  <table className="w-full border-collapse border border-slate-400 text-xs dark:border-slate-600">
                    <thead>
                      <tr className="bg-slate-100 font-bold text-center dark:bg-slate-800">
                        <th className="border border-slate-400 px-2 py-2 w-14 dark:border-slate-600">Q.NO</th>
                        <th className="border border-slate-400 px-3 py-2 dark:border-slate-600">PART A</th>
                        <th className="border border-slate-400 px-2 py-2 w-14 dark:border-slate-600">CO</th>
                        <th className="border border-slate-400 px-2 py-2 w-16 dark:border-slate-600">LEVEL</th>
                        <th className="border border-slate-400 px-2 py-2 w-16 dark:border-slate-600">MARKS</th>
                      </tr>
                    </thead>
                    <tbody>
                      {grp.partA.map((q) => {
                        const num = counter++;
                        return (
                          <tr key={q.id}>
                            <td className="border border-slate-400 px-2 py-2 text-center font-medium dark:border-slate-600">
                              {num}
                            </td>
                            <td className="border border-slate-400 px-3 py-2 space-y-1 dark:border-slate-600">
                              <div>{q.question}</div>
                              {q.options?.length > 0 && (
                                <div className="text-[11px] text-slate-600 dark:text-slate-300">
                                  {q.options.join("   ")}
                                </div>
                              )}
                              {showAnswers && (
                                <div className="flex items-start gap-1 text-[11px] text-emerald-700 dark:text-emerald-300 pt-1">
                                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                                  <span>
                                    <strong>Ans:</strong> {q.answer_key}
                                  </span>
                                </div>
                              )}
                            </td>
                            <td className="border border-slate-400 px-2 py-2 text-center dark:border-slate-600">
                              {coLabel(q.outcome_id)}
                            </td>
                            <td className="border border-slate-400 px-2 py-2 text-center dark:border-slate-600">
                              {q.bloom_level}
                            </td>
                            <td className="border border-slate-400 px-2 py-2 text-center dark:border-slate-600">
                              {q.marks || "2M"}
                            </td>
                          </tr>
                        );
                      })}

                      {grp.partB.length > 0 && (
                        <tr className="bg-slate-100 font-bold text-center dark:bg-slate-800">
                          <td className="border border-slate-400 px-2 py-1.5 dark:border-slate-600" />
                          <td className="border border-slate-400 px-3 py-1.5 dark:border-slate-600">PART B</td>
                          <td className="border border-slate-400 px-2 py-1.5 dark:border-slate-600" />
                          <td className="border border-slate-400 px-2 py-1.5 dark:border-slate-600" />
                          <td className="border border-slate-400 px-2 py-1.5 dark:border-slate-600" />
                        </tr>
                      )}

                      {grp.partB.map((q) => {
                        const num = counter++;
                        return (
                          <tr key={q.id}>
                            <td className="border border-slate-400 px-2 py-2 text-center font-medium dark:border-slate-600">
                              {num}
                            </td>
                            <td className="border border-slate-400 px-3 py-2 space-y-1 dark:border-slate-600">
                              <div className="whitespace-pre-line">{q.question}</div>
                              {showAnswers && (
                                <div className="flex items-start gap-1 text-[11px] text-emerald-700 dark:text-emerald-300 pt-1">
                                  <CheckCircle2 className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                                  <span>
                                    <strong>Key:</strong> {q.answer_key}
                                  </span>
                                </div>
                              )}
                            </td>
                            <td className="border border-slate-400 px-2 py-2 text-center dark:border-slate-600">
                              {coLabel(q.outcome_id)}
                            </td>
                            <td className="border border-slate-400 px-2 py-2 text-center dark:border-slate-600">
                              {q.bloom_level}
                            </td>
                            <td className="border border-slate-400 px-2 py-2 text-center dark:border-slate-600">
                              {q.marks || "10M"}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
