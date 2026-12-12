import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate } from "react-router-dom";
import { Loader2, Sparkles, Upload, X } from "lucide-react";
import { apiFetch, ApiError, getApiBase, getStoredTokens } from "../../api/client";
import { useToast } from "../../components/ToastContext";
import { useAuth } from "../auth/AuthContext";
import { DesignBriefStage } from "./DesignBriefStage";

const PRESETS = [
  { id: "university", label: "University course", weeks: 16, hours: 3 },
  { id: "corporate", label: "Corporate training", weeks: 4, hours: 6 },
  { id: "bootcamp", label: "Skills bootcamp", weeks: 12, hours: 10 },
  { id: "school", label: "School", weeks: 12, hours: 4 },
];

const DRAFT_MESSAGES = [
  "Fixing spelling and normalizing requirements...",
  "Inferring learning outcomes and prerequisites...",
  "Proposing units, evaluation split, and resources...",
];

const stage1Schema = z.object({
  title: z.string().trim().min(2, "Course title must be at least 2 characters"),
  description: z.string().max(3000).optional().default(""),
  preset: z.enum(["university", "corporate", "bootcamp", "school"]).default("university"),
  level: z.enum(["beginner", "intermediate", "advanced"]).default("intermediate"),
  duration_weeks: z.coerce.number().int().min(1, "Min 1 week").max(52, "Max 52 weeks"),
  hours_per_week: z.coerce.number().int().min(1, "Min 1 hr/wk").max(60, "Max 60 hrs/wk"),
  num_units: z.coerce.number().int().min(2, "Min 2 units").max(12, "Max 12 units"),
  accreditation_standard: z.string().max(120).optional().default("NEP 2020"),
  syllabus_text: z.string().max(30000).optional().default(""),
  syllabus_url: z.string().max(1024).optional().default(""),
});

export function NewCoursePage() {
  const { user } = useAuth();
  const draftStorageKey = `cf_brief_draft_${user?.id || "anon"}`;

  const [stage, setStage] = useState(1);
  const [syllabusFile, setSyllabusFile] = useState(null);
  const syllabusInputRef = useRef(null);
  const [drafting, setDrafting] = useState(false);
  const [draftMsgIdx, setDraftMsgIdx] = useState(0);
  const [draftError, setDraftError] = useState(null);
  const [brief, setBrief] = useState(null);
  const [questions, setQuestions] = useState([]);
  const [warnings, setWarnings] = useState([]);
  const [submitting, setSubmitting] = useState(false);

  const navigate = useNavigate();
  const { showToast } = useToast();

  const savedDraft = (() => {
    try {
      const raw = localStorage.getItem(draftStorageKey);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  })();

  const form = useForm({
    resolver: zodResolver(stage1Schema),
    mode: "onBlur",
    defaultValues: savedDraft?.stage1 || {
      title: "",
      description: "",
      preset: "university",
      level: "intermediate",
      duration_weeks: 12,
      hours_per_week: 4,
      num_units: 5,
      accreditation_standard: "NEP 2020",
      syllabus_text: "",
      syllabus_url: "",
    },
  });

  useEffect(() => {
    if (savedDraft?.brief && !brief) {
      setBrief(savedDraft.brief);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const watchedStage1 = form.watch();
  useEffect(() => {
    localStorage.setItem(draftStorageKey, JSON.stringify({ stage1: watchedStage1, brief }));
  }, [watchedStage1, brief, draftStorageKey]);

  useEffect(() => {
    if (!drafting) return;
    const timer = setInterval(() => {
      setDraftMsgIdx((i) => (i + 1) % DRAFT_MESSAGES.length);
    }, 1800);
    return () => clearInterval(timer);
  }, [drafting]);

  const applyPreset = (p) => {
    form.setValue("preset", p.id);
    form.setValue("duration_weeks", p.weeks);
    form.setValue("hours_per_week", p.hours);
  };

  const handleDraftBrief = async (values) => {
    setDraftError(null);
    setDrafting(true);
    try {
      let data;
      if (syllabusFile) {
        const fd = new FormData();
        fd.append("title", values.title);
        fd.append("description", values.description || "");
        fd.append("preset", values.preset);
        fd.append("level", values.level);
        fd.append("duration_weeks", String(values.duration_weeks));
        fd.append("hours_per_week", String(values.hours_per_week));
        fd.append("num_units", String(values.num_units));
        fd.append("accreditation_standard", values.accreditation_standard || "NEP 2020");
        fd.append("syllabus_text", values.syllabus_text || "");
        fd.append("syllabus_url", values.syllabus_url || "");
        fd.append("syllabus_file", syllabusFile);
        const { access } = getStoredTokens();
        const res = await fetch(`${getApiBase()}/courses/brief/draft`, {
          method: "POST",
          headers: access ? { Authorization: `Bearer ${access}` } : {},
          body: fd,
        });
        if (!res.ok) throw new Error("Failed to draft brief");
        data = await res.json();
      } else {
        data = await apiFetch("/courses/brief/draft", {
          method: "POST",
          body: JSON.stringify(values),
        });
      }
      setBrief(data.brief);
      setQuestions(data.clarifying_questions || []);
      setWarnings(data.warnings || []);
      if (data.fallback_used) {
        showToast("AI was unavailable; loaded preset defaults so you can continue.", "info");
      }
      setStage(2);
    } catch (err) {
      setDraftError(err instanceof ApiError ? err.message : "Could not draft brief. Please retry.");
    } finally {
      setDrafting(false);
    }
  };

  const handleGenerateCurriculum = async () => {
    if (!brief) return;
    setSubmitting(true);
    try {
      const s1 = form.getValues();
      const course = await apiFetch("/courses", {
        method: "POST",
        body: JSON.stringify({
          title: brief.identity.normalized_title.value,
          level: s1.level,
          duration_weeks: brief.credits_hours.duration_weeks.value,
          hours_per_week: brief.credits_hours.hours_per_week.value,
          audience: brief.learners.target_learners.value,
          objectives: brief.outcomes_section.objectives.value.length
            ? brief.outcomes_section.objectives.value
            : [`Master ${brief.identity.normalized_title.value}`],
          industry_focus: brief.outcomes_section.industry_focus.value,
        }),
      });
      await apiFetch(`/courses/${course.id}/brief`, {
        method: "PUT",
        body: JSON.stringify({ brief }),
      });
      const run = await apiFetch(`/courses/${course.id}/generate`, { method: "POST" });
      localStorage.removeItem(draftStorageKey);
      showToast("Generation started!", "success");
      navigate(`/courses/${course.id}/generate/${run.run_id}`);
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to start generation", "error");
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-2">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">Design a New Curriculum</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Stage {stage} of 3 —{" "}
            {stage === 1
              ? "Quick brief (enter a title and let AI draft the rest)"
              : stage === 2
                ? "Review & refine the AI Design Brief"
                : "Final review & generate curriculum"}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-3 gap-2.5" aria-label="Wizard progress">
        {[
          { n: 1, title: "1. Requirements" },
          { n: 2, title: "2. Design Brief" },
          { n: 3, title: "3. Generate" },
        ].map((step) => {
          const active = step.n === stage;
          const done = step.n < stage;
          return (
            <div key={step.n} className="space-y-1.5">
              <div
                className={`h-2 rounded-full transition-colors ${
                  done || active ? "bg-indigo-600" : "bg-slate-200 dark:bg-slate-800"
                }`}
              />
              <div
                className={`text-[11px] font-semibold ${
                  active
                    ? "text-blue-800 dark:text-blue-300"
                    : done
                      ? "text-slate-700 dark:text-slate-300"
                      : "text-slate-400 dark:text-slate-500"
                }`}
              >
                {step.title}
              </div>
            </div>
          );
        })}
      </div>

      {stage === 1 && (
        <form
          onSubmit={form.handleSubmit(handleDraftBrief)}
          className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-5 dark:border-slate-800 dark:bg-slate-900"
        >
          <div>
            <span className="block text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Preset (optional)
            </span>
            <div className="flex flex-wrap gap-2">
              {PRESETS.map((p) => {
                const active = watchedStage1.preset === p.id;
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => applyPreset(p)}
                    className={`rounded-full px-3.5 py-1.5 text-xs font-medium border transition ${
                      active
                        ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                        : "border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                    }`}
                  >
                    {p.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label htmlFor="course-title" className="block text-sm font-medium">
              Course title <span className="text-rose-600">*</span>
            </label>
            <input
              id="course-title"
              type="text"
              {...form.register("title")}
              placeholder="e.g., Spoken English for Engineering Students"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            {form.formState.errors.title && (
              <p className="mt-1 text-xs text-rose-600">{form.formState.errors.title.message}</p>
            )}
          </div>

          <div>
            <label htmlFor="course-desc" className="block text-sm font-medium">
              Describe the course in your own words (optional)
            </label>
            <textarea
              id="course-desc"
              rows={3}
              {...form.register("description")}
              placeholder="e.g., Focus on technical interviews, presentations, and workplace communication"
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="course-level" className="block text-sm font-medium">
                Level
              </label>
              <select
                id="course-level"
                {...form.register("level")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>
            <div>
              <label htmlFor="course-weeks" className="block text-sm font-medium">
                Duration (weeks)
              </label>
              <input
                id="course-weeks"
                type="number"
                {...form.register("duration_weeks")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {form.formState.errors.duration_weeks && (
                <p className="mt-1 text-xs text-rose-600">
                  {form.formState.errors.duration_weeks.message}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="course-hours" className="block text-sm font-medium">
                Hours per week
              </label>
              <input
                id="course-hours"
                type="number"
                {...form.register("hours_per_week")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {form.formState.errors.hours_per_week && (
                <p className="mt-1 text-xs text-rose-600">
                  {form.formState.errors.hours_per_week.message}
                </p>
              )}
            </div>
            <div>
              <label htmlFor="course-units" className="block text-sm font-medium">
                Number of units
              </label>
              <input
                id="course-units"
                type="number"
                min={2}
                max={12}
                {...form.register("num_units")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              {form.formState.errors.num_units && (
                <p className="mt-1 text-xs text-rose-600">
                  {form.formState.errors.num_units.message}
                </p>
              )}
            </div>
          </div>

          <div>
            <label htmlFor="course-accreditation" className="block text-sm font-medium">
              Accreditation / Standard Alignment
            </label>
            <select
              id="course-accreditation"
              {...form.register("accreditation_standard")}
              className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="NEP 2020">NEP 2020</option>
              <option value="AICTE">AICTE</option>
              <option value="ABET">ABET</option>
              <option value="Industry Competency Framework">Industry Competency Framework</option>
              <option value="AWS Cloud Certification">AWS Cloud Certification</option>
              <option value="GCP Cloud Certification">GCP Cloud Certification</option>
            </select>
          </div>

          <div className="rounded-xl border border-dashed border-slate-300 p-4 space-y-3 dark:border-slate-700">
            <div className="flex items-center gap-2 text-sm font-medium">
              <Upload className="h-4 w-4 text-indigo-600" />
              Optional: Upload or paste an existing syllabus
            </div>
            <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-200 bg-slate-50/70 p-2.5 dark:border-slate-800 dark:bg-slate-950/50">
              <label
                htmlFor="syllabus-file-input"
                className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-indigo-200 bg-white px-3.5 py-1.5 text-xs font-semibold text-indigo-700 shadow-sm transition hover:bg-indigo-50 dark:border-indigo-700 dark:bg-slate-900 dark:text-indigo-300 dark:hover:bg-indigo-950"
              >
                <Upload className="h-3.5 w-3.5" />
                Choose File
              </label>
              <input
                ref={syllabusInputRef}
                id="syllabus-file-input"
                type="file"
                aria-label="Upload syllabus file"
                accept=".pdf,.docx,.txt,.md"
                onChange={(e) => setSyllabusFile(e.target.files?.[0] || null)}
                className="sr-only"
              />
              {syllabusFile ? (
                <div className="flex flex-1 items-center justify-between gap-2 rounded-md border border-slate-200 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-900">
                  <span className="truncate font-medium text-slate-700 dark:text-slate-200">
                    {syllabusFile.name}
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setSyllabusFile(null);
                      if (syllabusInputRef.current) syllabusInputRef.current.value = "";
                    }}
                    className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
                    aria-label="Clear syllabus file"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              ) : (
                <span className="text-xs text-slate-500">No file chosen · PDF, DOCX, TXT, or MD</span>
              )}
            </div>
            <textarea
              rows={2}
              aria-label="Paste syllabus text"
              {...form.register("syllabus_text")}
              placeholder="Or paste syllabus text here..."
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="url"
              aria-label="Syllabus URL"
              {...form.register("syllabus_url")}
              placeholder="Or paste syllabus URL (https://...)"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          {draftError && (
            <div
              role="alert"
              className="rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
            >
              {draftError}
            </div>
          )}

          <div className="flex items-center justify-between pt-2">
            {drafting ? (
              <div className="flex items-center gap-2 text-sm text-indigo-600 dark:text-indigo-400">
                <Loader2 className="h-4 w-4 animate-spin" />
                <span>{DRAFT_MESSAGES[draftMsgIdx]}</span>
              </div>
            ) : (
              <span className="text-xs text-slate-500">Draft autosaved per user</span>
            )}
            <button
              type="submit"
              disabled={drafting}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              <Sparkles className="h-4 w-4" />
              {drafting ? "Drafting brief..." : "Let AI draft the design brief"}
            </button>
          </div>
        </form>
      )}

      {stage === 2 && brief && (
        <DesignBriefStage
          brief={brief}
          setBrief={setBrief}
          questions={questions}
          setQuestions={setQuestions}
          warnings={warnings}
          setWarnings={setWarnings}
          onBack={() => setStage(1)}
          onAcceptAndReview={() => setStage(3)}
        />
      )}

      {stage === 3 && brief && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-5 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-semibold">Review Design Brief</h2>
            <button
              type="button"
              onClick={() => setStage(2)}
              className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Edit Brief
            </button>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 text-sm">
            {[
              {
                title: "Course Identity",
                body: `${brief.identity.normalized_title.value} (${brief.identity.course_code.value}) · ${brief.identity.programme.value}`,
              },
              {
                title: "Duration & Credits",
                body: `${brief.credits_hours.duration_weeks.value} weeks · ${brief.credits_hours.hours_per_week.value} hrs/wk · Credits: ${brief.credits_hours.credits.value}`,
              },
              {
                title: "Learners & Prerequisites",
                body: `${brief.learners.target_learners.value} | Prerequisites: ${(brief.learners.prerequisites.value || []).join(", ") || "None"}`,
              },
              {
                title: "Outcomes & Units",
                body: `${brief.outcomes_section.outcomes.value.length} outcomes mapped to ${brief.units.value.length} units`,
              },
              {
                title: "Evaluation",
                body: `Internal ${brief.evaluation.internal_weight.value}% / Final ${brief.evaluation.external_weight.value}%`,
              },
              {
                title: "Resources",
                body: `${brief.resources.value.length} resource(s) listed`,
              },
            ].map((grp) => (
              <div key={grp.title} className="rounded-xl bg-slate-50 p-4 dark:bg-slate-800/60">
                <div className="flex items-center justify-between">
                  <span className="font-semibold text-xs uppercase text-slate-500">{grp.title}</span>
                  <button
                    type="button"
                    onClick={() => setStage(2)}
                    className="text-xs text-indigo-600 hover:underline dark:text-indigo-400"
                  >
                    Edit
                  </button>
                </div>
                <p className="mt-1.5 text-sm">{grp.body}</p>
              </div>
            ))}
          </div>

          <div className="flex items-center justify-between border-t border-slate-100 pt-4 dark:border-slate-800">
            <button
              type="button"
              onClick={() => setStage(2)}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700"
            >
              Back to Brief
            </button>
            <button
              type="button"
              disabled={submitting}
              onClick={handleGenerateCurriculum}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              <Sparkles className="h-4 w-4" />
              {submitting ? "Starting..." : "Generate Curriculum"}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
