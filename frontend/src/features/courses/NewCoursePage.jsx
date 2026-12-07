import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowLeft, ArrowRight, Plus, Sparkles, X } from "lucide-react";
import { apiFetch, ApiError } from "../../api/client";
import { useToast } from "../../components/ToastContext";

const DRAFT_KEY = "cf_new_course_draft";

const INITIAL_STATE = {
  title: "",
  level: "intermediate",
  duration_weeks: 12,
  hours_per_week: 6,
  audience: "",
  objectives: [""],
  industry_focus: "",
};

export function NewCoursePage() {
  const [step, setStep] = useState(1);
  const [form, setForm] = useState(() => {
    try {
      const saved = localStorage.getItem(DRAFT_KEY);
      return saved ? { ...INITIAL_STATE, ...JSON.parse(saved) } : INITIAL_STATE;
    } catch {
      return INITIAL_STATE;
    }
  });
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState(null);
  const navigate = useNavigate();
  const { showToast } = useToast();

  useEffect(() => {
    localStorage.setItem(DRAFT_KEY, JSON.stringify(form));
  }, [form]);

  const validateStep = (s) => {
    if (s === 1) {
      if (form.title.trim().length < 3) return "Course title must be at least 3 characters.";
      if (form.duration_weeks < 1 || form.duration_weeks > 52) return "Duration must be 1 to 52 weeks.";
      if (form.hours_per_week < 1 || form.hours_per_week > 60) return "Hours per week must be 1 to 60.";
    }
    if (s === 2) {
      if (form.audience.trim().length < 3) return "Target learners description is required.";
    }
    if (s === 3) {
      const validObjs = form.objectives.filter((o) => o.trim().length > 0);
      if (validObjs.length === 0) return "Add at least one learning objective.";
    }
    return null;
  };

  const handleNext = () => {
    const err = validateStep(step);
    if (err) {
      setError(err);
      return;
    }
    setError(null);
    setStep((prev) => Math.min(4, prev + 1));
  };

  const handleGenerate = async () => {
    const cleanObjectives = form.objectives.map((o) => o.trim()).filter(Boolean);
    if (cleanObjectives.length === 0) {
      setError("Add at least one learning objective.");
      return;
    }
    setError(null);
    setSubmitting(true);
    try {
      const course = await apiFetch("/courses", {
        method: "POST",
        body: JSON.stringify({ ...form, objectives: cleanObjectives }),
      });
      const run = await apiFetch(`/courses/${course.id}/generate`, { method: "POST" });
      localStorage.removeItem(DRAFT_KEY);
      showToast("Generation started!", "success");
      navigate(`/courses/${course.id}/generate/${run.run_id}`);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to start generation");
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight">Design a New Curriculum</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Step {step} of 4 — your draft is saved automatically.
        </p>
      </div>

      <div className="flex gap-2" aria-label="Form progress">
        {[1, 2, 3, 4].map((n) => (
          <div
            key={n}
            className={`h-2 flex-1 rounded-full ${
              n <= step ? "bg-indigo-600" : "bg-slate-200 dark:bg-slate-800"
            }`}
          />
        ))}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        {error && (
          <div
            role="alert"
            className="mb-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
          >
            {error}
          </div>
        )}

        {step === 1 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold">1. Course Basics</h2>
            <div>
              <label htmlFor="course-title" className="block text-sm font-medium">
                Course title
              </label>
              <input
                id="course-title"
                type="text"
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g., Applied Machine Learning for Software Engineers"
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label htmlFor="course-weeks" className="block text-sm font-medium">
                  Duration (weeks)
                </label>
                <input
                  id="course-weeks"
                  type="number"
                  min={1}
                  max={52}
                  value={form.duration_weeks}
                  onChange={(e) => setForm({ ...form, duration_weeks: Number(e.target.value) })}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
              <div>
                <label htmlFor="course-hours" className="block text-sm font-medium">
                  Hours per week
                </label>
                <input
                  id="course-hours"
                  type="number"
                  min={1}
                  max={60}
                  value={form.hours_per_week}
                  onChange={(e) => setForm({ ...form, hours_per_week: Number(e.target.value) })}
                  className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
              </div>
            </div>
          </div>
        )}

        {step === 2 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold">2. Target Learners & Level</h2>
            <div>
              <label htmlFor="course-level" className="block text-sm font-medium">
                Academic level
              </label>
              <select
                id="course-level"
                value={form.level}
                onChange={(e) => setForm({ ...form, level: e.target.value })}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>
            <div>
              <label htmlFor="course-audience" className="block text-sm font-medium">
                Target learners & prerequisites
              </label>
              <textarea
                id="course-audience"
                rows={4}
                value={form.audience}
                onChange={(e) => setForm({ ...form, audience: e.target.value })}
                placeholder="e.g., Backend software engineers with 1+ year of Python experience"
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          </div>
        )}

        {step === 3 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold">3. Objectives & Industry Focus</h2>
            <div>
              <label className="block text-sm font-medium">Learning objectives</label>
              <div className="mt-2 space-y-2">
                {form.objectives.map((obj, idx) => (
                  <div key={idx} className="flex gap-2">
                    <input
                      type="text"
                      aria-label={`Objective ${idx + 1}`}
                      value={obj}
                      onChange={(e) => {
                        const copy = [...form.objectives];
                        copy[idx] = e.target.value;
                        setForm({ ...form, objectives: copy });
                      }}
                      placeholder={`Objective ${idx + 1}`}
                      className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                    />
                    {form.objectives.length > 1 && (
                      <button
                        type="button"
                        aria-label={`Remove objective ${idx + 1}`}
                        onClick={() =>
                          setForm({
                            ...form,
                            objectives: form.objectives.filter((_, i) => i !== idx),
                          })
                        }
                        className="rounded-lg border border-slate-200 px-2.5 text-slate-500 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
              <button
                type="button"
                onClick={() => setForm({ ...form, objectives: [...form.objectives, ""] })}
                className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
              >
                <Plus className="h-3.5 w-3.5" />
                Add objective
              </button>
            </div>
            <div>
              <label htmlFor="industry-focus" className="block text-sm font-medium">
                Industry focus (optional)
              </label>
              <input
                id="industry-focus"
                type="text"
                value={form.industry_focus}
                onChange={(e) => setForm({ ...form, industry_focus: e.target.value })}
                placeholder="e.g., SaaS & Production ML Systems"
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          </div>
        )}

        {step === 4 && (
          <div className="space-y-4">
            <h2 className="text-lg font-semibold">4. Review & Generate</h2>
            <dl className="divide-y divide-slate-100 text-sm dark:divide-slate-800">
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-500">Title</dt>
                <dd className="font-medium text-right">{form.title}</dd>
              </div>
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-500">Level & Duration</dt>
                <dd className="font-medium capitalize text-right">
                  {form.level} · {form.duration_weeks} weeks ({form.hours_per_week} hrs/wk)
                </dd>
              </div>
              <div className="py-2 flex justify-between gap-4">
                <dt className="text-slate-500">Target Learners</dt>
                <dd className="font-medium text-right max-w-sm">{form.audience}</dd>
              </div>
              <div className="py-2">
                <dt className="text-slate-500">Objectives</dt>
                <ul className="mt-1 list-disc pl-5 space-y-1">
                  {form.objectives.filter(Boolean).map((o, i) => (
                    <li key={i}>{o}</li>
                  ))}
                </ul>
              </div>
            </dl>
          </div>
        )}

        <div className="mt-6 flex items-center justify-between border-t border-slate-100 pt-4 dark:border-slate-800">
          <button
            type="button"
            disabled={step === 1 || submitting}
            onClick={() => setStep((s) => Math.max(1, s - 1))}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium disabled:opacity-40 dark:border-slate-700"
          >
            <ArrowLeft className="h-4 w-4" />
            Back
          </button>

          {step < 4 ? (
            <button
              type="button"
              onClick={handleNext}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Next
              <ArrowRight className="h-4 w-4" />
            </button>
          ) : (
            <button
              type="button"
              disabled={submitting}
              onClick={handleGenerate}
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              <Sparkles className="h-4 w-4" />
              {submitting ? "Starting..." : "Generate Curriculum"}
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
