import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Loader2, XCircle } from "lucide-react";
import { apiFetch, getApiBase, getStoredTokens } from "../../api/client";

const STAGES = [
  { key: "overview_outcomes", label: "Overview & Learning Outcomes" },
  { key: "units", label: "Units & Topics" },
  { key: "schedule", label: "Weekly Schedule" },
  { key: "assessments_projects", label: "Assessments & Mini-Projects" },
  { key: "skills_resources", label: "Industry Skills & Resources" },
  { key: "validate_repair", label: "Consistency Check & Repair" },
];

export function GenerationProgressPage() {
  const { courseId, runId } = useParams();
  const [currentStage, setCurrentStage] = useState("queued");
  const [statusMessage, setStatusMessage] = useState("Queued for generation...");
  const [error, setError] = useState(null);
  const [cancelled, setCancelled] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  useEffect(() => {
    if (!runId || !courseId) return;
    const controller = new AbortController();

    async function listenStream() {
      const { access } = getStoredTokens();
      try {
        const res = await fetch(`${getApiBase()}/runs/${runId}/events`, {
          headers: access ? { Authorization: `Bearer ${access}` } : {},
          signal: controller.signal,
        });
        if (!res.body) return;
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
          const { value, done } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split("\n\n");
          buffer = lines.pop() || "";
          for (const chunk of lines) {
            const dataLine = chunk.split("\n").find((l) => l.startsWith("data: "));
            if (!dataLine) continue;
            const payload = JSON.parse(dataLine.slice(6));
            if (payload.stage) setCurrentStage(payload.stage);
            if (payload.message) setStatusMessage(payload.message);
            if (payload.event === "completed") {
              await Promise.all([
                queryClient.invalidateQueries({ queryKey: ["courses"] }),
                queryClient.invalidateQueries({ queryKey: ["courses-for-tools"] }),
                queryClient.invalidateQueries({ queryKey: ["courses-for-classroom"] }),
                queryClient.invalidateQueries({ queryKey: ["course", courseId] }),
              ]);
              navigate(`/courses/${courseId}`, { replace: true });
              return;
            }
            if (payload.event === "failed") {
              setError(payload.error || "Generation failed");
              return;
            }
            if (payload.event === "cancelled") {
              setCancelled(true);
              return;
            }
          }
        }
      } catch (err) {
        if (err.name !== "AbortError") {
          try {
            const c = await apiFetch(`/courses/${courseId}`);
            if (c?.latest_version_no || c?.status === "ready") {
              await Promise.all([
                queryClient.invalidateQueries({ queryKey: ["courses"] }),
                queryClient.invalidateQueries({ queryKey: ["courses-for-tools"] }),
                queryClient.invalidateQueries({ queryKey: ["courses-for-classroom"] }),
                queryClient.invalidateQueries({ queryKey: ["course", courseId] }),
              ]);
              navigate(`/courses/${courseId}`, { replace: true });
              return;
            }
          } catch {
            // fall through to stream error
          }
          setError("Lost connection to generation stream");
        }
      }
    }

    listenStream();
    return () => controller.abort();
  }, [runId, courseId, navigate, queryClient]);

  const handleCancel = async () => {
    if (!runId) return;
    await apiFetch(`/runs/${runId}/cancel`, { method: "POST" });
    setCancelled(true);
  };

  const activeIdx = STAGES.findIndex((s) => s.key === currentStage);

  return (
    <div className="mx-auto max-w-xl py-8">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h1 className="text-xl font-bold">Generating Curriculum</h1>
        <p aria-live="polite" className="mt-1 text-sm text-slate-600 dark:text-slate-300">
          {statusMessage}
        </p>

        <ul className="mt-6 space-y-3">
          {STAGES.map((stage, idx) => {
            const done = currentStage === "completed" || (activeIdx > idx && activeIdx !== -1);
            const active = stage.key === currentStage;
            return (
              <li
                key={stage.key}
                className={`flex items-center gap-3 rounded-xl border px-4 py-3 text-sm ${
                  active
                    ? "border-indigo-300 bg-indigo-50/70 font-medium dark:border-indigo-700 dark:bg-indigo-950/40"
                    : "border-slate-200 dark:border-slate-800"
                }`}
              >
                {done ? (
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                ) : active ? (
                  <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                ) : (
                  <span className="h-4 w-4 rounded-full border border-slate-300 dark:border-slate-600" />
                )}
                <span>{stage.label}</span>
              </li>
            );
          })}
        </ul>

        {error && (
          <div role="alert" className="mt-4 flex items-start gap-2 rounded-lg bg-rose-50 p-3 text-sm text-rose-800 break-words overflow-hidden dark:bg-rose-950/60 dark:text-rose-200">
            <XCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span className="min-w-0 break-all">{error}</span>
          </div>
        )}

        <div className="mt-6 flex justify-end gap-3">
          {!error && !cancelled ? (
            <button
              type="button"
              onClick={handleCancel}
              className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
            >
              Cancel Generation
            </button>
          ) : (
            <button
              type="button"
              onClick={() => navigate("/dashboard")}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Back to Dashboard
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
