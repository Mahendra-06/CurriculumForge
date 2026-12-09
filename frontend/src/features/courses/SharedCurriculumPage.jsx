import { useState } from "react";
import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { BookOpen, Calendar, CheckCircle2, ClipboardList, Download, Layers, Sparkles } from "lucide-react";
import { apiFetch, getApiBase } from "../../api/client";

const TABS = [
  { id: "overview", label: "Overview & Outcomes", icon: BookOpen },
  { id: "units", label: "Units & Topics", icon: Layers },
  { id: "schedule", label: "Weekly Schedule", icon: Calendar },
  { id: "assessments", label: "Assessments & Projects", icon: ClipboardList },
  { id: "skills", label: "Skills & Resources", icon: Sparkles },
];

export function SharedCurriculumPage() {
  const { token } = useParams();
  const [activeTab, setActiveTab] = useState("overview");

  const { data, isLoading, isError } = useQuery({
    queryKey: ["shared-curriculum", token],
    queryFn: () => apiFetch(`/public/share/${token}`),
    enabled: Boolean(token),
  });

  if (isLoading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading shared curriculum...</div>;
  }

  if (isError || !data) {
    return (
      <div className="mx-auto max-w-lg py-12 text-center">
        <h1 className="text-xl font-bold">Link unavailable</h1>
        <p className="mt-2 text-sm text-slate-500">
          This share link has expired or been revoked by the course owner.
        </p>
      </div>
    );
  }

  const content = data.content_json;
  const ov = content.overview || {};

  return (
    <div className="mx-auto max-w-5xl space-y-6 py-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
              Read-only Shared Curriculum · Version {data.version_no}
            </div>
            <h1 className="text-2xl font-bold">{ov.title || data.course_title}</h1>
            <p className="text-sm text-slate-600 dark:text-slate-300">{ov.description}</p>
            <div className="pt-2 flex flex-wrap gap-2 text-xs text-slate-500">
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 dark:bg-slate-800">
                {ov.duration_weeks} weeks · {ov.hours_per_week} hrs/wk ({ov.total_hours} total hrs)
              </span>
              {ov.delivery_mode && (
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 dark:bg-slate-800">
                  {ov.delivery_mode}
                </span>
              )}
              {ov.target_audience && (
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 dark:bg-slate-800">
                  {ov.target_audience}
                </span>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2">
            <a
              href={`${getApiBase()}/public/share/${token}/export?format=pdf`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950"
            >
              <Download className="h-3.5 w-3.5" />
              PDF
            </a>
            <a
              href={`${getApiBase()}/public/share/${token}/export?format=docx`}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950"
            >
              <Download className="h-3.5 w-3.5" />
              DOCX
            </a>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-2 dark:border-slate-800">
        {TABS.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                active
                  ? "bg-indigo-600 text-white"
                  : "text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {t.label}
            </button>
          );
        })}
      </div>

      {activeTab === "overview" && (
        <div className="space-y-4">
          {ov.prerequisites?.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold text-sm mb-2">Prerequisites</h2>
              <div className="flex flex-wrap gap-2">
                {ov.prerequisites.map((p, i) => (
                  <span key={i} className="rounded-full bg-slate-100 px-3 py-1 text-xs dark:bg-slate-800">
                    {p}
                  </span>
                ))}
              </div>
            </div>
          )}

          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="font-semibold">Learning Outcomes ({(content.outcomes || []).length})</h2>
            <div className="space-y-2">
              {(content.outcomes || []).map((o) => (
                <div
                  key={o.id}
                  className="flex items-start justify-between gap-3 rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-800/60"
                >
                  <div className="flex items-start gap-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-600 mt-0.5 shrink-0" />
                    <span>
                      <strong>{o.id}:</strong> {o.statement}
                    </span>
                  </div>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-700 capitalize dark:bg-indigo-950 dark:text-indigo-300">
                    {o.bloom_level}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === "units" && (
        <div className="space-y-3">
          {(content.units || []).map((u) => (
            <div
              key={u.id}
              className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2.5 dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="font-semibold">
                  {u.id}: {u.title}
                </h3>
                <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium dark:bg-slate-800">
                  {u.hours}h · COs: {(u.outcome_ids || []).join(", ")}
                </span>
              </div>
              <p className="text-sm text-slate-600 dark:text-slate-300">{u.summary}</p>
              {u.topics?.length > 0 && (
                <ul className="space-y-1.5 pt-1 text-xs">
                  {u.topics.map((t, idx) => (
                    <li key={idx} className="rounded-lg bg-slate-50 px-3 py-2 dark:bg-slate-800/60">
                      <span className="font-semibold">{t.title}</span>
                      {t.subtopics?.length > 0 && (
                        <span className="text-slate-600 dark:text-slate-300"> — {t.subtopics.join(", ")}</span>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          ))}
        </div>
      )}

      {activeTab === "schedule" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-2 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="font-semibold mb-2">Weekly Schedule ({(content.schedule || []).length} weeks)</h2>
          {(content.schedule || []).map((w) => (
            <div key={w.week} className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-800/60">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <strong>
                  Week {w.week}: {w.title}
                </strong>
                {w.assessment_due && (
                  <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800 dark:bg-amber-950 dark:text-amber-300">
                    Due: {w.assessment_due}
                  </span>
                )}
              </div>
              {w.topics?.length > 0 && (
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">
                  Topics: {w.topics.join(", ")}
                </p>
              )}
              {w.activities?.length > 0 && (
                <p className="mt-0.5 text-xs text-slate-500">Activities: {w.activities.join(", ")}</p>
              )}
            </div>
          ))}
        </div>
      )}

      {activeTab === "assessments" && (
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="font-semibold">Assessments</h2>
            {(content.assessments || []).map((a) => (
              <div key={a.id} className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-800/60">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-semibold">
                    {a.id}: {a.title} ({a.type})
                  </span>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                    {a.weight}%
                  </span>
                </div>
                <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{a.description}</p>
              </div>
            ))}
          </div>

          {content.exercises_and_projects?.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold">Exercises &amp; Mini-Projects</h2>
              {content.exercises_and_projects.map((ep) => (
                <div key={ep.id} className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-800/60">
                  <div className="font-semibold">
                    {ep.id} [{ep.kind}]: {ep.title} ({ep.estimated_hours}h)
                  </div>
                  <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{ep.description}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === "skills" && (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="font-semibold">Industry Skills</h2>
            {(content.skills || []).map((s, i) => (
              <div key={i} className="rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
                <div className="font-semibold text-sm">{s.name}</div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{s.why_it_matters}</p>
              </div>
            ))}
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="font-semibold">Recommended Resources</h2>
            {(content.resources || []).map((r, i) => (
              <div key={i} className="rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
                <div className="font-semibold text-sm">{r.title}</div>
                <div className="mt-0.5 text-slate-500 capitalize">{r.type}</div>
                {r.link && (
                  <a
                    href={r.link}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-1 inline-block text-indigo-600 hover:underline dark:text-indigo-400 break-all"
                  >
                    {r.link}
                  </a>
                )}
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
