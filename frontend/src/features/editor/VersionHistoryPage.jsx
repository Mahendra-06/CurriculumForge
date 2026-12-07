import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, RotateCcw } from "lucide-react";
import { apiFetch } from "../../api/client";
import { useToast } from "../../components/ToastContext";

export function VersionHistoryPage() {
  const { courseId } = useParams();
  const [compareLeft, setCompareLeft] = useState(null);
  const [compareRight, setCompareRight] = useState(null);
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const { data: versions, isLoading } = useQuery({
    queryKey: ["versions", courseId],
    queryFn: () => apiFetch(`/courses/${courseId}/versions`),
    enabled: Boolean(courseId),
  });

  const restoreMutation = useMutation({
    mutationFn: (versionNo) =>
      apiFetch(`/courses/${courseId}/versions/${versionNo}/restore`, { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["versions", courseId] });
      queryClient.invalidateQueries({ queryKey: ["course", courseId] });
      showToast("Version restored as latest!", "success");
    },
    onError: () => showToast("Failed to restore version", "error"),
  });

  const leftVer = versions?.find((v) => v.version_no === compareLeft);
  const rightVer = versions?.find((v) => v.version_no === compareRight);

  return (
    <div className="space-y-6">
      <div>
        <Link
          to={`/courses/${courseId}`}
          className="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-slate-900 dark:hover:text-white"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to Curriculum
        </Link>
        <h1 className="mt-1 text-2xl font-bold">Version History</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Compare saved versions or restore a previous state.
        </p>
      </div>

      {isLoading ? (
        <div className="h-40 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />
      ) : (
        <div className="rounded-2xl border border-slate-200 bg-white divide-y divide-slate-100 dark:border-slate-800 dark:bg-slate-900 dark:divide-slate-800">
          {(versions || []).map((v) => (
            <div key={v.id} className="flex flex-wrap items-center justify-between gap-4 p-4 text-sm">
              <div>
                <div className="font-semibold">
                  Version {v.version_no}{" "}
                  <span className="ml-2 rounded-full bg-slate-100 px-2 py-0.5 text-xs font-normal capitalize dark:bg-slate-800">
                    {v.source}
                  </span>
                </div>
                <div className="text-xs text-slate-500">
                  {new Date(v.created_at).toLocaleString()} · Prompt {v.prompt_version}
                </div>
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setCompareLeft(v.version_no)}
                  className={`rounded-lg border px-2.5 py-1 text-xs ${
                    compareLeft === v.version_no
                      ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                      : "border-slate-200 dark:border-slate-700"
                  }`}
                >
                  Left
                </button>
                <button
                  type="button"
                  onClick={() => setCompareRight(v.version_no)}
                  className={`rounded-lg border px-2.5 py-1 text-xs ${
                    compareRight === v.version_no
                      ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                      : "border-slate-200 dark:border-slate-700"
                  }`}
                >
                  Right
                </button>
                <button
                  type="button"
                  onClick={() => restoreMutation.mutate(v.version_no)}
                  className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-700"
                >
                  <RotateCcw className="h-3 w-3" />
                  Restore
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {leftVer && rightVer && (
        <div className="grid gap-4 lg:grid-cols-2">
          {[leftVer, rightVer].map((ver, idx) => (
            <div
              key={`${ver.id}-${idx}`}
              className="rounded-2xl border border-slate-200 bg-white p-4 dark:border-slate-800 dark:bg-slate-900"
            >
              <h2 className="font-semibold text-sm">Version {ver.version_no}</h2>
              <p className="mt-2 text-xs text-slate-600 dark:text-slate-300">
                {ver.content_json?.overview?.description}
              </p>
              <div className="mt-3 text-xs text-slate-500">
                Units: {ver.content_json?.units?.length || 0} · Weeks:{" "}
                {ver.content_json?.schedule?.length || 0}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
