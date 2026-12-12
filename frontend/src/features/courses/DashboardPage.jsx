import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, BookOpen, Copy, PlusCircle, Search, Trash2 } from "lucide-react";
import { apiFetch } from "../../api/client";
import { useToast } from "../../components/ToastContext";

const STATUS_STYLES = {
  ready: {
    pill: "bg-emerald-50 text-emerald-700 border border-emerald-200/80 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800/60",
    dot: "bg-emerald-500",
  },
  generating: {
    pill: "bg-amber-50 text-amber-800 border border-amber-200/80 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800/60",
    dot: "bg-amber-500 animate-pulse",
  },
  draft: {
    pill: "bg-blue-50 text-blue-800 border border-blue-200/80 dark:bg-blue-950/60 dark:text-blue-300 dark:border-blue-800/60",
    dot: "bg-blue-500",
  },
  archived: {
    pill: "bg-slate-100 text-slate-600 border border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700",
    dot: "bg-slate-400",
  },
};

export function DashboardPage() {
  const [search, setSearch] = useState("");
  const [level, setLevel] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const queryParams = new URLSearchParams();
  if (search.trim()) queryParams.set("q", search.trim());
  if (level) queryParams.set("level", level);
  if (statusFilter) queryParams.set("status", statusFilter);

  const { data, isLoading, isError, refetch } = useQuery({
    queryKey: ["courses", search, level, statusFilter],
    queryFn: () => apiFetch(`/courses?${queryParams.toString()}`),
  });

  const duplicateMutation = useMutation({
    mutationFn: (courseId) => apiFetch(`/courses/${courseId}/duplicate`, { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["courses"] });
      showToast("Course duplicated", "success");
    },
    onError: () => showToast("Failed to duplicate course", "error"),
  });

  const archiveMutation = useMutation({
    mutationFn: ({ id, nextStatus }) =>
      apiFetch(`/courses/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status: nextStatus }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["courses"] });
      showToast("Course status updated", "success");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (courseId) => apiFetch(`/courses/${courseId}`, { method: "DELETE" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["courses"] });
      showToast("Course deleted", "info");
    },
    onError: () => showToast("Failed to delete course", "error"),
  });

  const items = data?.items || [];

  return (
    <div className="space-y-6 animate-fade-up">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">Your Curricula</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Create, inspect, version, and export your outcome-aligned course designs.
          </p>
        </div>
        <Link
          to="/courses/new"
          className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white"
        >
          <PlusCircle className="h-4 w-4" />
          New Course
        </Link>
      </div>

      <div className="grid gap-3 sm:grid-cols-4">
        <div className="relative sm:col-span-2">
          <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-slate-400" />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by title or industry focus..."
            aria-label="Search courses"
            className="w-full rounded-xl border border-slate-300/90 bg-white pl-10 pr-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-900"
          />
        </div>
        <select
          aria-label="Filter by level"
          value={level}
          onChange={(e) => setLevel(e.target.value)}
          className="rounded-xl border border-slate-300/90 bg-white px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All levels</option>
          <option value="beginner">Beginner</option>
          <option value="intermediate">Intermediate</option>
          <option value="advanced">Advanced</option>
        </select>
        <select
          aria-label="Filter by status"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300/90 bg-white px-3.5 py-2.5 text-sm dark:border-slate-700 dark:bg-slate-900"
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="ready">Ready</option>
          <option value="generating">Generating</option>
          <option value="archived">Archived</option>
        </select>
      </div>

      {isLoading && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div
              key={n}
              className="h-44 animate-pulse rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900"
            />
          ))}
        </div>
      )}

      {isError && (
        <div className="rounded-2xl border border-rose-200 bg-rose-50 p-6 text-center dark:border-rose-900 dark:bg-rose-950/50">
          <p className="text-sm text-rose-800 dark:text-rose-200">Could not load courses.</p>
          <button
            type="button"
            onClick={() => refetch()}
            className="mt-3 rounded-xl bg-rose-600 px-4 py-1.5 text-sm font-medium text-white hover:bg-rose-700"
          >
            Retry
          </button>
        </div>
      )}

      {!isLoading && !isError && data && items.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center dark:border-slate-700 dark:bg-slate-900">
          <div className="mx-auto icon-badge-glass h-12 w-12 mb-3">
            <BookOpen className="h-5 w-5" />
          </div>
          <h2 className="font-display text-lg font-semibold">No courses yet</h2>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Start by entering your course requirements to generate a complete curriculum.
          </p>
          <Link
            to="/courses/new"
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white"
          >
            <PlusCircle className="h-4 w-4" />
            Create your first course
          </Link>
        </div>
      )}

      {!isLoading && !isError && data && items.length > 0 && (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {items.map((course) => {
            const st = STATUS_STYLES[course.status] || STATUS_STYLES.draft;
            return (
              <div
                key={course.id}
                className="group flex flex-col justify-between rounded-2xl border border-slate-200/90 bg-white p-5 transition duration-200 hover:-translate-y-0.5 hover:border-blue-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-blue-700"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="inline-flex rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold capitalize text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                      {course.level}
                    </span>
                    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[11px] font-semibold capitalize ${st.pill}`}>
                      <span className={`h-1.5 w-1.5 rounded-full ${st.dot}`} />
                      {course.status}
                    </span>
                  </div>
                  <button
                    type="button"
                    onClick={() => navigate(`/courses/${course.id}`)}
                    className="mt-3 text-left font-display text-base font-bold text-slate-900 transition group-hover:text-blue-700 dark:text-white dark:group-hover:text-blue-300"
                  >
                    {course.title}
                  </button>
                  <p className="mt-1.5 font-mono text-xs text-slate-500 dark:text-slate-400">
                    {course.duration_weeks} weeks · {course.hours_per_week} hrs/week
                    {course.latest_version_no ? ` · v${course.latest_version_no}` : ""}
                  </p>
                  {course.industry_focus && (
                    <p className="mt-2 line-clamp-1 text-xs text-slate-600 dark:text-slate-300">
                      Focus: {course.industry_focus}
                    </p>
                  )}
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-slate-100 pt-3 dark:border-slate-800">
                  <Link
                    to={`/courses/${course.id}`}
                    className="text-xs font-semibold text-blue-700 hover:underline dark:text-blue-300"
                  >
                    Open curriculum →
                  </Link>
                  <div className="flex items-center gap-1">
                    <button
                      type="button"
                      title="Duplicate course"
                      aria-label={`Duplicate ${course.title}`}
                      onClick={() => duplicateMutation.mutate(course.id)}
                      className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <Copy className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      title={course.status === "archived" ? "Unarchive" : "Archive"}
                      aria-label={`Archive ${course.title}`}
                      onClick={() =>
                        archiveMutation.mutate({
                          id: course.id,
                          nextStatus: course.status === "archived" ? "ready" : "archived",
                        })
                      }
                      className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 dark:hover:bg-slate-800"
                    >
                      <Archive className="h-3.5 w-3.5" />
                    </button>
                    <button
                      type="button"
                      title="Delete course"
                      aria-label={`Delete ${course.title}`}
                      onClick={() => deleteMutation.mutate(course.id)}
                      className="rounded-lg p-1.5 text-rose-500 transition hover:bg-rose-50 dark:hover:bg-rose-950/50"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
