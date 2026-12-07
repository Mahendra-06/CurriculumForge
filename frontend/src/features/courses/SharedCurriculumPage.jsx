import { useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "../../api/client";

export function SharedCurriculumPage() {
  const { token } = useParams();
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

  return (
    <div className="mx-auto max-w-4xl space-y-6 py-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 dark:border-slate-800 dark:bg-slate-900">
        <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-indigo-400">
          Read-only Shared Curriculum · Version {data.version_no}
        </div>
        <h1 className="mt-1 text-2xl font-bold">{content.overview.title}</h1>
        <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{content.overview.description}</p>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-semibold">Units</h2>
        {content.units.map((u) => (
          <div key={u.id} className="rounded-xl bg-slate-50 p-3 text-sm dark:bg-slate-800/60">
            <div className="font-medium">
              {u.id}: {u.title} ({u.hours}h)
            </div>
            <p className="mt-1 text-xs text-slate-600 dark:text-slate-300">{u.summary}</p>
          </div>
        ))}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-semibold">Weekly Schedule</h2>
        {content.schedule.map((w) => (
          <div key={w.week} className="text-sm py-1 border-b border-slate-100 last:border-0 dark:border-slate-800">
            <strong>Week {w.week}:</strong> {w.title}
          </div>
        ))}
      </div>
    </div>
  );
}
