import { useState } from "react";
import { Lock, RefreshCw, Sparkles, Unlock, AlertTriangle, Check, Edit3, Loader2, Plus, Trash2 } from "lucide-react";
import { apiFetch, ApiError } from "../../api/client";
import { useToast } from "../../components/ToastContext";

const SOURCE_LABELS = {
  user: { label: "You", cls: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300" },
  extracted: { label: "From syllabus", cls: "bg-sky-50 text-sky-700 dark:bg-sky-950 dark:text-sky-300" },
  ai_inferred: { label: "AI suggested", cls: "bg-amber-50 text-amber-800 dark:bg-amber-950 dark:text-amber-300" },
};

function ProvenanceBadge({ field }) {
  const meta = SOURCE_LABELS[field?.source] || SOURCE_LABELS.ai_inferred;
  const pct = Math.round((field?.confidence ?? 0.8) * 100);
  const tooltip = `${field?.rationale || "Proposed by AI"} (Confidence: ${pct}%)`;
  return (
    <span
      title={tooltip}
      className={`inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-medium cursor-help ${meta.cls}`}
    >
      {meta.label}
    </span>
  );
}

function BriefFieldRow({
  label,
  field,
  onChangeValue,
  onToggleLock,
  onRegenerate,
  multiline = false,
  isList = false,
  isNumber = false,
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const [regenOpen, setRegenOpen] = useState(false);
  const [regenPrompt, setRegenPrompt] = useState("");

  const startEdit = () => {
    if (isList) {
      setDraft((field.value || []).join("\n"));
    } else {
      setDraft(String(field.value ?? ""));
    }
    setEditing(true);
  };

  const commitEdit = () => {
    let nextVal = draft;
    if (isList) {
      nextVal = draft
        .split("\n")
        .map((s) => s.trim())
        .filter(Boolean);
    } else if (isNumber) {
      nextVal = Number(draft) || 0;
    }
    onChangeValue(nextVal);
    setEditing(false);
  };

  const displayVal = isList
    ? (field.value || []).join(" · ") || "None"
    : String(field.value ?? "");

  return (
    <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-800/40">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-slate-700 dark:text-slate-200">{label}</span>
          <ProvenanceBadge field={field} />
        </div>
        <div className="flex items-center gap-1">
          <button
            type="button"
            onClick={startEdit}
            aria-label={`Edit ${label}`}
            className="rounded p-1 text-slate-500 hover:bg-slate-200/70 dark:hover:bg-slate-700"
          >
            <Edit3 className="h-3.5 w-3.5" />
          </button>
          <button
            type="button"
            onClick={onToggleLock}
            aria-label={field.locked ? `Unlock ${label}` : `Lock ${label}`}
            title={field.locked ? "Locked (protected from AI)" : "Lock field"}
            className={`rounded p-1 ${
              field.locked
                ? "bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                : "text-slate-500 hover:bg-slate-200/70 dark:hover:bg-slate-700"
            }`}
          >
            {field.locked ? <Lock className="h-3.5 w-3.5" /> : <Unlock className="h-3.5 w-3.5" />}
          </button>
          <button
            type="button"
            onClick={() => setRegenOpen((v) => !v)}
            aria-label={`Regenerate ${label}`}
            title="Regenerate this field"
            className="rounded p-1 text-slate-500 hover:bg-slate-200/70 dark:hover:bg-slate-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
          </button>
        </div>
      </div>

      {editing ? (
        <div className="mt-2 space-y-2">
          {multiline || isList ? (
            <textarea
              rows={isList ? 3 : 2}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              placeholder={isList ? "One item per line" : ""}
              className="w-full rounded-lg border border-slate-300 bg-white p-2 text-xs dark:border-slate-700 dark:bg-slate-950"
            />
          ) : (
            <input
              type={isNumber ? "number" : "text"}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              className="w-full rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
            />
          )}
          <div className="flex gap-2">
            <button
              type="button"
              onClick={commitEdit}
              className="inline-flex items-center gap-1 rounded-md bg-indigo-600 px-2.5 py-1 text-xs font-medium text-white"
            >
              <Check className="h-3 w-3" /> Save
            </button>
            <button
              type="button"
              onClick={() => setEditing(false)}
              className="rounded-md border border-slate-300 px-2.5 py-1 text-xs dark:border-slate-700"
            >
              Cancel
            </button>
          </div>
        </div>
      ) : (
        <p className="mt-1 text-sm text-slate-800 dark:text-slate-200">{displayVal}</p>
      )}

      {regenOpen && (
        <div className="mt-2 flex gap-2">
          <input
            type="text"
            value={regenPrompt}
            onChange={(e) => setRegenPrompt(e.target.value)}
            placeholder="Instruction (e.g., more practical)"
            className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs dark:border-slate-700 dark:bg-slate-950"
          />
          <button
            type="button"
            onClick={() => {
              onRegenerate(regenPrompt || "Improve clarity and practical relevance");
              setRegenOpen(false);
              setRegenPrompt("");
            }}
            className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-medium text-white"
          >
            Go
          </button>
        </div>
      )}
    </div>
  );
}

export function DesignBriefStage({
  brief,
  setBrief,
  questions,
  setQuestions,
  warnings,
  setWarnings,
  onBack,
  onAcceptAndReview,
}) {
  const [refinePrompt, setRefinePrompt] = useState("");
  const [refining, setRefining] = useState(false);
  const [diffItems, setDiffItems] = useState([]);
  const { showToast } = useToast();

  const updateCardField = (cardName, fieldName, newValue) => {
    setBrief((prev) => ({
      ...prev,
      [cardName]: {
        ...prev[cardName],
        [fieldName]: {
          ...prev[cardName][fieldName],
          value: newValue,
          source: "user",
          confidence: 1.0,
          rationale: "Edited by educator.",
        },
      },
    }));
  };

  const toggleCardLock = (cardName, fieldName) => {
    setBrief((prev) => ({
      ...prev,
      [cardName]: {
        ...prev[cardName],
        [fieldName]: {
          ...prev[cardName][fieldName],
          locked: !prev[cardName][fieldName].locked,
        },
      },
    }));
  };

  const runRefine = async ({ instruction, targetCard = null, targetField = null }) => {
    setRefining(true);
    try {
      const res = await apiFetch("/courses/brief/refine", {
        method: "POST",
        body: JSON.stringify({
          brief,
          instruction,
          target_card: targetCard,
          target_field: targetField,
        }),
      });
      setBrief(res.brief);
      setDiffItems(res.diff || []);
      setWarnings(res.warnings || []);
      showToast(
        res.diff?.length ? `Updated ${res.diff.length} field(s)` : "Brief updated",
        "success"
      );
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Refinement failed", "error");
    } finally {
      setRefining(false);
    }
  };

  const answerQuestion = async (q, answer) => {
    setQuestions((prev) => prev.filter((item) => item.id !== q.id));
    await runRefine({ instruction: `Clarification for "${q.question}": ${answer}` });
  };

  const hideAcademicFields = brief.preset === "corporate" || brief.preset === "bootcamp";

  return (
    <div className="space-y-6">
      {/* Clarifying Questions */}
      {questions.length > 0 && (
        <div className="rounded-2xl border border-indigo-200 bg-indigo-50/70 p-4 space-y-3 dark:border-indigo-800 dark:bg-indigo-950/40">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-indigo-900 dark:text-indigo-200">
              Quick Clarifying Questions (optional)
            </h2>
            <button
              type="button"
              onClick={() => setQuestions([])}
              className="text-xs font-medium text-indigo-700 hover:underline dark:text-indigo-300"
            >
              Skip, use your best guess
            </button>
          </div>
          <div className="space-y-2.5">
            {questions.map((q) => (
              <div key={q.id} className="rounded-xl bg-white p-3 text-sm dark:bg-slate-900">
                <p className="font-medium">{q.question}</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(q.options || []).map((opt) => (
                    <button
                      key={opt}
                      type="button"
                      disabled={refining}
                      onClick={() => answerQuestion(q, opt)}
                      className="rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 hover:bg-indigo-100 dark:border-indigo-800 dark:bg-indigo-950 dark:text-indigo-300"
                    >
                      {opt}
                    </button>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Consistency Warnings */}
      {warnings.length > 0 && (
        <div className="rounded-2xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200">
          <div className="flex items-center gap-2 font-semibold">
            <AlertTriangle className="h-4 w-4" />
            Consistency Checks
          </div>
          <ul className="mt-1.5 list-disc pl-5 text-xs space-y-1">
            {warnings.map((w, i) => (
              <li key={i}>{w.message}</li>
            ))}
          </ul>
        </div>
      )}

      {/* Global Refine with a prompt */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!refinePrompt.trim()) return;
            runRefine({ instruction: refinePrompt.trim() });
            setRefinePrompt("");
          }}
          className="flex flex-col gap-2 sm:flex-row"
        >
          <input
            type="text"
            value={refinePrompt}
            onChange={(e) => setRefinePrompt(e.target.value)}
            placeholder="Refine with a prompt (e.g., make it suitable for a 30-hour crash course)..."
            className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <button
            type="submit"
            disabled={refining}
            className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            <Sparkles className="h-4 w-4" />
            {refining ? "Refining..." : "Refine Brief"}
          </button>
        </form>

        {diffItems.length > 0 && (
          <div className="mt-3 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
            <div className="font-semibold mb-1">Changed fields (unlocked only):</div>
            <ul className="space-y-1">
              {diffItems.map((d, i) => (
                <li key={i}>
                  <code className="font-mono text-indigo-600 dark:text-indigo-400">{d.field}</code>:{" "}
                  <span className="line-through opacity-60">{JSON.stringify(d.old_value)}</span> →{" "}
                  <span className="font-medium">{JSON.stringify(d.new_value)}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* 7 Grouped Editable Cards */}
      <div className="grid gap-5 lg:grid-cols-2">
        {/* Card A: Course Identity */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">a. Course Identity</h3>
            <button
              type="button"
              disabled={refining}
              onClick={() => runRefine({ instruction: "Improve course identity metadata", targetCard: "identity" })}
              className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Regenerate card
            </button>
          </div>
          <BriefFieldRow
            label="Normalized Title"
            field={brief.identity.normalized_title}
            onChangeValue={(v) => updateCardField("identity", "normalized_title", v)}
            onToggleLock={() => toggleCardLock("identity", "normalized_title")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "identity", targetField: "normalized_title" })}
          />
          <BriefFieldRow
            label="Course Code"
            field={brief.identity.course_code}
            onChangeValue={(v) => updateCardField("identity", "course_code", v)}
            onToggleLock={() => toggleCardLock("identity", "course_code")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "identity", targetField: "course_code" })}
          />
          <BriefFieldRow
            label="Programme"
            field={brief.identity.programme}
            onChangeValue={(v) => updateCardField("identity", "programme", v)}
            onToggleLock={() => toggleCardLock("identity", "programme")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "identity", targetField: "programme" })}
          />
          {!hideAcademicFields && (
            <BriefFieldRow
              label="Year / Semester"
              field={brief.identity.year_semester}
              onChangeValue={(v) => updateCardField("identity", "year_semester", v)}
              onToggleLock={() => toggleCardLock("identity", "year_semester")}
              onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "identity", targetField: "year_semester" })}
            />
          )}
          <BriefFieldRow
            label="Delivery Mode"
            field={brief.identity.delivery_mode}
            onChangeValue={(v) => updateCardField("identity", "delivery_mode", v)}
            onToggleLock={() => toggleCardLock("identity", "delivery_mode")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "identity", targetField: "delivery_mode" })}
          />
        </section>

        {/* Card B: Credits & Contact Hours */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">b. Credits & Contact Hours</h3>
            <button
              type="button"
              disabled={refining}
              onClick={() => runRefine({ instruction: "Refine credits and hours", targetCard: "credits_hours" })}
              className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Regenerate card
            </button>
          </div>
          {!hideAcademicFields && (
            <>
              <BriefFieldRow
                label="Credits"
                field={brief.credits_hours.credits}
                isNumber
                onChangeValue={(v) => updateCardField("credits_hours", "credits", v)}
                onToggleLock={() => toggleCardLock("credits_hours", "credits")}
                onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "credits_hours", targetField: "credits" })}
              />
              <BriefFieldRow
                label="L-T-P"
                field={brief.credits_hours.ltp}
                onChangeValue={(v) => updateCardField("credits_hours", "ltp", v)}
                onToggleLock={() => toggleCardLock("credits_hours", "ltp")}
                onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "credits_hours", targetField: "ltp" })}
              />
            </>
          )}
          <BriefFieldRow
            label="Duration (Weeks)"
            field={brief.credits_hours.duration_weeks}
            isNumber
            onChangeValue={(v) => updateCardField("credits_hours", "duration_weeks", v)}
            onToggleLock={() => toggleCardLock("credits_hours", "duration_weeks")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "credits_hours", targetField: "duration_weeks" })}
          />
          <BriefFieldRow
            label="Hours per Week"
            field={brief.credits_hours.hours_per_week}
            isNumber
            onChangeValue={(v) => updateCardField("credits_hours", "hours_per_week", v)}
            onToggleLock={() => toggleCardLock("credits_hours", "hours_per_week")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "credits_hours", targetField: "hours_per_week" })}
          />
        </section>

        {/* Card C: Learners */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">c. Learners & Prerequisites</h3>
            <button
              type="button"
              disabled={refining}
              onClick={() => runRefine({ instruction: "Refine learner profile and prerequisites", targetCard: "learners" })}
              className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Regenerate card
            </button>
          </div>
          <BriefFieldRow
            label="Target Learners"
            field={brief.learners.target_learners}
            multiline
            onChangeValue={(v) => updateCardField("learners", "target_learners", v)}
            onToggleLock={() => toggleCardLock("learners", "target_learners")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "learners", targetField: "target_learners" })}
          />
          <BriefFieldRow
            label="Prerequisites"
            field={brief.learners.prerequisites}
            isList
            onChangeValue={(v) => updateCardField("learners", "prerequisites", v)}
            onToggleLock={() => toggleCardLock("learners", "prerequisites")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "learners", targetField: "prerequisites" })}
          />
          <BriefFieldRow
            label="Estimated Class Size"
            field={brief.learners.class_size}
            isNumber
            onChangeValue={(v) => updateCardField("learners", "class_size", v)}
            onToggleLock={() => toggleCardLock("learners", "class_size")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "learners", targetField: "class_size" })}
          />
        </section>

        {/* Card D: Objectives & Outcomes */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h3 className="font-semibold">d. Objectives & Outcomes</h3>
            <button
              type="button"
              disabled={refining}
              onClick={() => runRefine({ instruction: "Improve objectives and Bloom outcomes", targetCard: "outcomes_section" })}
              className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
            >
              Regenerate card
            </button>
          </div>
          <BriefFieldRow
            label="Objectives"
            field={brief.outcomes_section.objectives}
            isList
            onChangeValue={(v) => updateCardField("outcomes_section", "objectives", v)}
            onToggleLock={() => toggleCardLock("outcomes_section", "objectives")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "outcomes_section", targetField: "objectives" })}
          />
          <BriefFieldRow
            label="Industry Focus"
            field={brief.outcomes_section.industry_focus}
            onChangeValue={(v) => updateCardField("outcomes_section", "industry_focus", v)}
            onToggleLock={() => toggleCardLock("outcomes_section", "industry_focus")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "outcomes_section", targetField: "industry_focus" })}
          />
          <BriefFieldRow
            label="Target Skills"
            field={brief.outcomes_section.target_skills}
            isList
            onChangeValue={(v) => updateCardField("outcomes_section", "target_skills", v)}
            onToggleLock={() => toggleCardLock("outcomes_section", "target_skills")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "outcomes_section", targetField: "target_skills" })}
          />
          <BriefFieldRow
            label="Accreditation / Standards Alignment"
            field={brief.outcomes_section.standards_alignment}
            isList
            onChangeValue={(v) => updateCardField("outcomes_section", "standards_alignment", v)}
            onToggleLock={() => toggleCardLock("outcomes_section", "standards_alignment")}
            onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "outcomes_section", targetField: "standards_alignment" })}
          />
          <div className="rounded-xl border border-slate-100 bg-slate-50/70 p-3 dark:border-slate-800 dark:bg-slate-800/40">
            <div className="flex items-center gap-2 mb-1.5">
              <span className="text-xs font-semibold">Course Outcomes</span>
              <ProvenanceBadge field={brief.outcomes_section.outcomes} />
            </div>
            <ul className="space-y-1 text-xs">
              {brief.outcomes_section.outcomes.value.map((o) => (
                <li key={o.id}>
                  <strong>{o.id}</strong> [{o.bloom_level}]: {o.statement}
                </li>
              ))}
            </ul>
          </div>
        </section>

        {/* Card E: Unit Skeleton */}
        <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <h3 className="font-semibold">e. Unit Skeleton</h3>
              <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                {brief.units.value.length} units
              </span>
              <ProvenanceBadge field={brief.units} />
            </div>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() =>
                  setBrief((prev) => ({
                    ...prev,
                    units: { ...prev.units, locked: !prev.units.locked },
                  }))
                }
                aria-label="Lock units"
                className="rounded p-1 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                {brief.units.locked ? <Lock className="h-3.5 w-3.5 text-indigo-600" /> : <Unlock className="h-3.5 w-3.5" />}
              </button>
              <button
                type="button"
                disabled={refining}
                onClick={() => runRefine({ instruction: "Refine unit skeleton", targetCard: "units" })}
                className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Regenerate card
              </button>
            </div>
          </div>
          <div className="space-y-2">
            {brief.units.value.map((u, idx) => (
              <div key={u.id} className="flex items-start justify-between gap-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
                <div className="min-w-0 flex-1">
                  <div className="font-semibold">
                    {u.id}: {u.title} ({u.hours}h)
                  </div>
                  <div className="mt-1 text-slate-600 dark:text-slate-300">
                    Topics: {(u.topics || []).join(", ")}
                  </div>
                </div>
                <button
                  type="button"
                  disabled={brief.units.locked || brief.units.value.length <= 2}
                  onClick={() =>
                    setBrief((prev) => {
                      const remaining = prev.units.value.filter((_, i) => i !== idx);
                      const totalHours =
                        (prev.credits_hours?.duration_weeks?.value || 12) *
                        (prev.credits_hours?.hours_per_week?.value || 4);
                      const perUnit = Number(Math.max(1, totalHours / remaining.length).toFixed(1));
                      const renumbered = remaining.map((item, i) => ({
                        ...item,
                        id: `U${i + 1}`,
                        hours: perUnit,
                      }));
                      return {
                        ...prev,
                        units: { ...prev.units, source: "user", value: renumbered },
                      };
                    })
                  }
                  title={
                    brief.units.locked
                      ? "Unlock units to remove"
                      : brief.units.value.length <= 2
                      ? "Minimum 2 units required"
                      : `Remove ${u.id}`
                  }
                  aria-label={`Remove ${u.id}`}
                  className="rounded p-1 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 disabled:opacity-40 disabled:hover:bg-transparent disabled:hover:text-slate-400 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </button>
              </div>
            ))}
          </div>
          <button
            type="button"
            disabled={refining || brief.units.locked || brief.units.value.length >= 12}
            onClick={() => {
              const nextCount = brief.units.value.length + 1;
              const existingSummary = brief.units.value
                .map((u) => `${u.id} (${u.title}: ${(u.topics || []).join(", ")})`)
                .join("; ");
              runRefine({
                targetCard: "units",
                instruction: `Add 1 new unit (U${nextCount}) to the units list for this course. Keep all existing ${brief.units.value.length} units intact, and generate a new unit title and 3-4 industry-aligned topics that do NOT match, repeat, or overlap with any existing unit titles or topics (${existingSummary}). Balance hours across all ${nextCount} units.`,
              });
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-dashed border-indigo-300 px-3 py-1.5 text-xs font-medium text-indigo-700 transition hover:bg-indigo-50 disabled:opacity-40 dark:border-indigo-700 dark:text-indigo-300 dark:hover:bg-indigo-950/50"
          >
            {refining ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Plus className="h-3.5 w-3.5" />
            )}
            {refining ? "Generating unique unit..." : `Add Unit (${brief.units.value.length}/12)`}
          </button>
        </section>

        {/* Card F & G: Evaluation + Resources */}
        <div className="space-y-5">
          <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <h3 className="font-semibold">f. Evaluation</h3>
              <button
                type="button"
                disabled={refining}
                onClick={() => runRefine({ instruction: "Refine evaluation weights", targetCard: "evaluation" })}
                className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Regenerate card
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <BriefFieldRow
                label="Internal (%)"
                field={brief.evaluation.internal_weight}
                isNumber
                onChangeValue={(v) => updateCardField("evaluation", "internal_weight", v)}
                onToggleLock={() => toggleCardLock("evaluation", "internal_weight")}
                onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "evaluation", targetField: "internal_weight" })}
              />
              <BriefFieldRow
                label="End-Sem / Final (%)"
                field={brief.evaluation.external_weight}
                isNumber
                onChangeValue={(v) => updateCardField("evaluation", "external_weight", v)}
                onToggleLock={() => toggleCardLock("evaluation", "external_weight")}
                onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "evaluation", targetField: "external_weight" })}
              />
            </div>
            <BriefFieldRow
              label="Assessment Types"
              field={brief.evaluation.assessment_types}
              isList
              onChangeValue={(v) => updateCardField("evaluation", "assessment_types", v)}
              onToggleLock={() => toggleCardLock("evaluation", "assessment_types")}
              onRegenerate={(inst) => runRefine({ instruction: inst, targetCard: "evaluation", targetField: "assessment_types" })}
            />
          </section>

          <section className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2">
                <h3 className="font-semibold">g. Resources</h3>
                <ProvenanceBadge field={brief.resources} />
              </div>
              <button
                type="button"
                disabled={refining}
                onClick={() => runRefine({ instruction: "Suggest better textbooks and references", targetCard: "resources" })}
                className="text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
              >
                Regenerate card
              </button>
            </div>
            <ul className="space-y-2 text-xs">
              {brief.resources.value.map((r, i) => (
                <li key={i} className="rounded-xl bg-slate-50 p-2.5 dark:bg-slate-800/60">
                  <div className="font-medium">{r.title}</div>
                  <div className="text-slate-500">
                    {r.kind} ·{" "}
                    {r.library_source_id
                      ? `Library ID: ${r.library_source_id}`
                      : r.source_type === "provided_by_educator"
                        ? "Provided by educator"
                        : "AI suggestion"}
                  </div>
                </li>
              ))}
            </ul>
          </section>
        </div>
      </div>

      <div className="flex items-center justify-between border-t border-slate-200 pt-4 dark:border-slate-800">
        <button
          type="button"
          onClick={onBack}
          className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium dark:border-slate-700"
        >
          Back to Quick Brief
        </button>
        <button
          type="button"
          onClick={onAcceptAndReview}
          className="rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Accept All &amp; Review
        </button>
      </div>
    </div>
  );
}
