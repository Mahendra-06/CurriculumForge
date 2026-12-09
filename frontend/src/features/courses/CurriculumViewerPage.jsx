import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Download,
  History,
  RefreshCw,
  Share2,
  Sparkles,
} from "lucide-react";
import { apiFetch, getApiBase, getStoredTokens } from "../../api/client";
import { useToast } from "../../components/ToastContext";

const TABS = [
  { id: "overview", label: "Overview" },
  { id: "units", label: "Units" },
  { id: "schedule", label: "Weekly Schedule" },
  { id: "outcomes", label: "Outcomes" },
  { id: "assessments", label: "Assessments" },
  { id: "projects", label: "Projects" },
  { id: "skills", label: "Skills & Resources" },
];

export function CurriculumViewerPage() {
  const { courseId } = useParams();
  const [activeTab, setActiveTab] = useState("overview");
  const [expandedUnits, setExpandedUnits] = useState({});
  const [regenModal, setRegenModal] = useState(null);
  const [regenInstruction, setRegenInstruction] = useState("");
  const [regenLoading, setRegenLoading] = useState(false);
  const [editingField, setEditingField] = useState(false);
  const [draftDescription, setDraftDescription] = useState("");
  const [shareUrl, setShareUrl] = useState(null);
  const [shareExpiryDays, setShareExpiryDays] = useState(30);
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const { data: course, isLoading: courseLoading } = useQuery({
    queryKey: ["course", courseId],
    queryFn: () => apiFetch(`/courses/${courseId}`),
    enabled: Boolean(courseId),
  });

  const latestVersionNo = course?.latest_version_no;

  const { data: version, isLoading: versionLoading } = useQuery({
    queryKey: ["curriculum-version", courseId, latestVersionNo],
    queryFn: () => apiFetch(`/courses/${courseId}/versions/${latestVersionNo}`),
    enabled: Boolean(courseId && latestVersionNo),
  });

  const toggleUnit = (id) => setExpandedUnits((prev) => ({ ...prev, [id]: !prev[id] }));

  const handleGenerate = async () => {
    try {
      const run = await apiFetch(`/courses/${courseId}/generate`, { method: "POST" });
      navigate(`/courses/${courseId}/generate/${run.run_id}`);
    } catch {
      showToast("Failed to start generation", "error");
    }
  };

  const handleSaveDescription = async () => {
    if (!version) return;
    const updated = {
      ...version.content_json,
      overview: { ...version.content_json.overview, description: draftDescription },
    };
    try {
      await apiFetch(`/courses/${courseId}/versions`, {
        method: "PUT",
        body: JSON.stringify({ content_json: updated }),
      });
      setEditingField(false);
      queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      queryClient.invalidateQueries({ queryKey: ["curriculum-version", courseId] });
      showToast("Saved as a new version", "success");
    } catch {
      showToast("Failed to save edits", "error");
    }
  };

  const handleRegenerateSection = async () => {
    if (!regenModal) return;
    setRegenLoading(true);
    try {
      await apiFetch(`/courses/${courseId}/regenerate`, {
        method: "POST",
        body: JSON.stringify({
          target_section: regenModal.section,
          target_id: regenModal.id || null,
          instruction: regenInstruction || "Improve clarity and practical depth.",
        }),
      });
      setRegenModal(null);
      setRegenInstruction("");
      queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      queryClient.invalidateQueries({ queryKey: ["curriculum-version", courseId] });
      showToast("Section regenerated and saved as new version", "success");
    } catch {
      showToast("Regeneration failed", "error");
    } finally {
      setRegenLoading(false);
    }
  };

  const handleExport = async (format) => {
    const { access } = getStoredTokens();
    try {
      const res = await fetch(`${getApiBase()}/courses/${courseId}/export?format=${format}`, {
        headers: access ? { Authorization: `Bearer ${access}` } : {},
      });
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${(course?.title || "curriculum").replace(/\s+/g, "_")}.${format}`;
      a.click();
      URL.revokeObjectURL(url);
    } catch {
      showToast(`Failed to export ${format.toUpperCase()}`, "error");
    }
  };

  const handleCreateShareLink = async (daysOverride = shareExpiryDays) => {
    try {
      const payload = daysOverride ? { expires_in_days: Number(daysOverride) } : { expires_in_days: null };
      const data = await apiFetch(`/courses/${courseId}/share`, {
        method: "POST",
        body: JSON.stringify(payload),
      });
      const full = data.share_url || `${window.location.origin}/share/${data.token}`;
      setShareUrl(full);
      navigator.clipboard?.writeText(full);
      showToast("Share link created and copied!", "success");
    } catch {
      showToast("Failed to create share link", "error");
    }
  };

  const handleRevokeShareLinks = async () => {
    try {
      await apiFetch(`/courses/${courseId}/share`, { method: "DELETE" });
      setShareUrl(null);
      showToast("Share link revoked", "success");
    } catch {
      showToast("Failed to revoke share link", "error");
    }
  };

  if (courseLoading || versionLoading) {
    return (
      <div className="space-y-4">
        <div className="h-10 w-1/3 animate-pulse rounded-lg bg-slate-200 dark:bg-slate-800" />
        <div className="h-64 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />
      </div>
    );
  }

  if (!course) {
    return (
      <div className="rounded-2xl border border-slate-200 bg-white p-8 text-center dark:border-slate-800 dark:bg-slate-900">
        <p className="text-sm text-slate-600 dark:text-slate-300">Course not found.</p>
        <Link to="/dashboard" className="mt-3 inline-block text-sm font-semibold text-indigo-600">
          Back to Dashboard
        </Link>
      </div>
    );
  }

  const content = version?.content_json;

  return (
    <div className="space-y-6">
      <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
        <div>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900 dark:hover:text-white"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Dashboard
          </Link>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">{course.title}</h1>
          <p className="text-sm text-slate-600 dark:text-slate-400 capitalize">
            {course.level} · {course.duration_weeks} weeks · {course.hours_per_week} hrs/week
            {version ? ` · Version ${version.version_no}` : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {content && (
            <>
              <button
                type="button"
                onClick={() => handleExport("pdf")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
              >
                <Download className="h-3.5 w-3.5" />
                PDF
              </button>
              <button
                type="button"
                onClick={() => handleExport("docx")}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
              >
                <Download className="h-3.5 w-3.5" />
                DOCX
              </button>
              <div className="inline-flex items-center rounded-lg border border-slate-300 bg-white overflow-hidden dark:border-slate-700 dark:bg-slate-900">
                <select
                  aria-label="Share link expiration"
                  value={shareExpiryDays}
                  onChange={(e) => setShareExpiryDays(Number(e.target.value))}
                  className="bg-transparent px-2 py-1.5 text-xs font-medium text-slate-600 focus:outline-none dark:text-slate-300"
                >
                  <option value={7}>7d</option>
                  <option value={30}>30d</option>
                  <option value={90}>90d</option>
                  <option value={0}>Never</option>
                </select>
                <button
                  type="button"
                  onClick={() => handleCreateShareLink(shareExpiryDays)}
                  className="inline-flex items-center gap-1.5 border-l border-slate-300 px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:hover:bg-slate-800"
                >
                  <Share2 className="h-3.5 w-3.5" />
                  Share
                </button>
              </div>
              <Link
                to={`/courses/${courseId}/versions`}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
              >
                <History className="h-3.5 w-3.5" />
                History
              </Link>
            </>
          )}
          <button
            type="button"
            onClick={handleGenerate}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Sparkles className="h-3.5 w-3.5" />
            {content ? "Regenerate All" : "Generate Curriculum"}
          </button>
        </div>
      </div>

      {shareUrl && (
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2.5 text-xs dark:border-indigo-800 dark:bg-indigo-950/50">
          <div className="flex flex-wrap items-center gap-2 min-w-0">
            <span className="font-medium text-indigo-900 dark:text-indigo-200">Read-only share link:</span>
            <a
              href={shareUrl}
              target="_blank"
              rel="noreferrer"
              className="font-mono text-indigo-700 underline break-all dark:text-indigo-300"
            >
              {shareUrl}
            </a>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => {
                navigator.clipboard?.writeText(shareUrl);
                showToast("Share link copied!", "success");
              }}
              className="rounded bg-white px-2.5 py-1 font-semibold text-indigo-700 border border-indigo-200 hover:bg-indigo-100 dark:bg-slate-900 dark:border-indigo-700 dark:text-indigo-300"
            >
              Copy
            </button>
            {typeof navigator !== "undefined" && typeof navigator.share === "function" && (
              <button
                type="button"
                onClick={() =>
                  navigator.share({
                    title: content?.overview?.title || course?.title || "Shared Curriculum",
                    url: shareUrl,
                  }).catch(() => {})
                }
                className="rounded bg-white px-2.5 py-1 font-semibold text-indigo-700 border border-indigo-200 hover:bg-indigo-100 dark:bg-slate-900 dark:border-indigo-700 dark:text-indigo-300"
              >
                Share...
              </button>
            )}
            <button
              type="button"
              onClick={handleRevokeShareLinks}
              className="rounded bg-white px-2.5 py-1 font-semibold text-rose-600 border border-rose-200 hover:bg-rose-50 dark:bg-slate-900 dark:border-rose-800 dark:text-rose-400"
            >
              Revoke
            </button>
            <button
              type="button"
              onClick={() => setShareUrl(null)}
              className="font-semibold text-indigo-700 dark:text-indigo-300"
            >
              Dismiss
            </button>
          </div>
        </div>
      )}

      {!content ? (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center dark:border-slate-700 dark:bg-slate-900">
          <AlertTriangle className="mx-auto h-8 w-8 text-amber-500" />
          <h2 className="mt-3 text-lg font-semibold">No generated curriculum yet</h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Click &ldquo;Generate Curriculum&rdquo; above to run the AI pipeline.
          </p>
        </div>
      ) : (
        <>
          <div className="flex gap-1 overflow-x-auto border-b border-slate-200 dark:border-slate-800" role="tablist">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                type="button"
                role="tab"
                aria-selected={activeTab === tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`whitespace-nowrap border-b-2 px-4 py-2.5 text-sm font-medium transition ${
                  activeTab === tab.id
                    ? "border-indigo-600 text-indigo-600 dark:border-indigo-400 dark:text-indigo-400"
                    : "border-transparent text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-slate-200"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>

          {activeTab === "overview" && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-start justify-between gap-4">
                <h2 className="text-lg font-semibold">Course Overview</h2>
                <button
                  type="button"
                  onClick={() => {
                    setDraftDescription(content.overview.description);
                    setEditingField((v) => !v);
                  }}
                  className="text-xs font-semibold text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  {editingField ? "Cancel edit" : "Edit description"}
                </button>
              </div>
              {editingField ? (
                <div className="space-y-2">
                  <textarea
                    rows={4}
                    value={draftDescription}
                    onChange={(e) => setDraftDescription(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white p-3 text-sm dark:border-slate-700 dark:bg-slate-950"
                  />
                  <button
                    type="button"
                    onClick={handleSaveDescription}
                    className="rounded-lg bg-indigo-600 px-4 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    Save as New Version
                  </button>
                </div>
              ) : (
                <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">
                  {content.overview.description}
                </p>
              )}
              <div className="grid gap-4 pt-2 sm:grid-cols-3 text-sm">
                <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/60">
                  <div className="text-xs text-slate-500">Target Audience</div>
                  <div className="mt-1 font-medium">{content.overview.target_audience}</div>
                </div>
                <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/60">
                  <div className="text-xs text-slate-500">Delivery Mode</div>
                  <div className="mt-1 font-medium">{content.overview.delivery_mode}</div>
                </div>
                <div className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/60">
                  <div className="text-xs text-slate-500">Total Hours</div>
                  <div className="mt-1 font-medium">{content.overview.total_hours} hours</div>
                </div>
              </div>
              {content.overview.prerequisites?.length > 0 && (
                <div>
                  <h3 className="text-sm font-semibold">Prerequisites</h3>
                  <ul className="mt-1 list-disc pl-5 text-sm text-slate-600 dark:text-slate-300">
                    {content.overview.prerequisites.map((p, i) => (
                      <li key={i}>{p}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}

          {activeTab === "units" && (
            <div className="space-y-3">
              {content.units.map((unit) => {
                const open = expandedUnits[unit.id] ?? true;
                return (
                  <div
                    key={unit.id}
                    className="rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900"
                  >
                    <div className="flex items-center justify-between p-4">
                      <button
                        type="button"
                        onClick={() => toggleUnit(unit.id)}
                        className="flex flex-1 items-center gap-3 text-left"
                      >
                        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
                        <div>
                          <div className="font-semibold">
                            {unit.id}: {unit.title}
                          </div>
                          <div className="text-xs text-slate-500">
                            {unit.hours} hours · Outcomes: {unit.outcome_ids.join(", ")}
                          </div>
                        </div>
                      </button>
                      <button
                        type="button"
                        onClick={() => setRegenModal({ section: "unit", id: unit.id })}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
                      >
                        <RefreshCw className="h-3 w-3" />
                        Regenerate
                      </button>
                    </div>
                    {open && (
                      <div className="border-t border-slate-100 px-5 py-4 text-sm space-y-3 dark:border-slate-800">
                        <p className="text-slate-600 dark:text-slate-300">{unit.summary}</p>
                        <div className="grid gap-3 sm:grid-cols-2">
                          {unit.topics.map((t, i) => (
                            <div key={i} className="rounded-xl bg-slate-50 p-3 dark:bg-slate-800/60">
                              <div className="font-medium">{t.title}</div>
                              <ul className="mt-1 list-disc pl-4 text-xs text-slate-600 dark:text-slate-300">
                                {t.subtopics.map((st, j) => (
                                  <li key={j}>{st}</li>
                                ))}
                              </ul>
                            </div>
                          ))}
                        </div>
                        {unit.cited_source_ids?.length > 0 && (
                          <div className="text-xs text-indigo-600 dark:text-indigo-400">
                            Cited library sources: {unit.cited_source_ids.join(", ")}
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}

          {activeTab === "schedule" && (
            <div className="grid gap-3 sm:grid-cols-2">
              {content.schedule.map((w) => (
                <div
                  key={w.week}
                  className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
                        Week {w.week}
                      </span>
                      {w.unit_id && (
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                          {w.unit_id}
                        </span>
                      )}
                    </div>
                    {w.assessment_due && (
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-200">
                        Due: {w.assessment_due}
                      </span>
                    )}
                  </div>
                  <h3 className="mt-1 font-semibold">{w.title}</h3>
                  <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
                    <strong>Topics:</strong> {w.topics.join(", ")}
                  </p>
                  {w.activities.length > 0 && (
                    <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                      <strong>Activities:</strong> {w.activities.join(", ")}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}

          {activeTab === "outcomes" && (
            <div className="rounded-2xl border border-slate-200 bg-white divide-y divide-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:divide-slate-800">
              {content.outcomes.map((o) => (
                <div key={o.id} className="flex items-start justify-between gap-4 p-4 text-sm">
                  <div>
                    <span className="font-semibold text-indigo-600 dark:text-indigo-400">{o.id}</span>{" "}
                    <span>{o.statement}</span>
                  </div>
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium capitalize dark:bg-slate-800">
                    {o.bloom_level}
                  </span>
                </div>
              ))}
            </div>
          )}

          {activeTab === "assessments" && (
            <div className="space-y-3">
              {content.assessments.map((a) => (
                <div
                  key={a.id}
                  className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex items-center justify-between">
                    <h3 className="font-semibold">
                      {a.id}: {a.title}
                    </h3>
                    <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                      {a.weight}% · {a.type}
                    </span>
                  </div>
                  <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{a.description}</p>
                  {a.rubric_criteria.length > 0 && (
                    <p className="mt-2 text-xs text-slate-500">
                      Rubric: {a.rubric_criteria.join(" · ")}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}

          {activeTab === "projects" && (
            <div className="grid gap-4 sm:grid-cols-2">
              {content.exercises_and_projects.map((ep) => (
                <div
                  key={ep.id}
                  className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
                >
                  <div className="flex items-center justify-between text-xs">
                    <span className="uppercase font-semibold text-indigo-600 dark:text-indigo-400">
                      {ep.kind}
                    </span>
                    <span className="text-slate-500">{ep.estimated_hours} hrs</span>
                  </div>
                  <h3 className="mt-1 font-semibold">{ep.title}</h3>
                  <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{ep.description}</p>
                  {ep.deliverables.length > 0 && (
                    <p className="mt-2 text-xs text-slate-500">
                      Deliverables: {ep.deliverables.join(", ")}
                    </p>
                  )}
                </div>
              ))}
            </div>
          )}

          {activeTab === "skills" && (
            <div className="grid gap-6 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="font-semibold">Industry Skills</h2>
                {content.skills.map((s, i) => (
                  <div key={i} className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-800/60">
                    <div className="flex items-center justify-between">
                      <span className="font-medium">{s.name}</span>
                      <span className="text-xs text-slate-500">
                        {s.source_id ? `Source: ${s.source_id}` : "Model suggestion"}
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{s.why_it_matters}</p>
                  </div>
                ))}
              </div>
              <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
                <h2 className="font-semibold">Recommended Resources</h2>
                {content.resources.map((r, i) => (
                  <div key={i} className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-800/60">
                    <div className="flex items-center justify-between">
                      <span className="font-medium">{r.title}</span>
                      <span className="text-xs capitalize text-slate-500">{r.type}</span>
                    </div>
                    <p className="mt-1 text-xs text-slate-500">
                      {r.library_source_id ? `Library ID: ${r.library_source_id}` : "Model suggestion"}
                    </p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}

      {regenModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-md rounded-2xl bg-white p-6 shadow-xl dark:bg-slate-900">
            <h2 className="text-lg font-semibold">
              Regenerate {regenModal.section} {regenModal.id}
            </h2>
            <p className="mt-1 text-xs text-slate-500">
              Provide optional instructions (e.g., &ldquo;more practical labs, less theory&rdquo;).
            </p>
            <textarea
              rows={3}
              value={regenInstruction}
              onChange={(e) => setRegenInstruction(e.target.value)}
              placeholder="Optional instruction..."
              className="mt-3 w-full rounded-lg border border-slate-300 bg-white p-2.5 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <div className="mt-4 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setRegenModal(null)}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm dark:border-slate-700"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={regenLoading}
                onClick={handleRegenerateSection}
                className="rounded-lg bg-indigo-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
              >
                {regenLoading ? "Regenerating..." : "Regenerate"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
