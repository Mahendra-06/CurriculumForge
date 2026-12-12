import { useState } from "react";
import { Bot, Loader2, Send, Sparkles, X } from "lucide-react";
import { apiFetch, ApiError } from "../api/client";
import { useToast } from "./ToastContext";

export function EducatorMobileAssistant() {
  const [open, setOpen] = useState(false);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [history, setHistory] = useState([]);
  const { showToast } = useToast();

  const handleAsk = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    const qText = question.trim();
    setAsking(true);
    try {
      const res = await apiFetch("/tools/assistant/ask", {
        method: "POST",
        body: JSON.stringify({ question: qText }),
      });
      setHistory((prev) => [res, ...prev]);
      setQuestion("");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "AI assistant error", "error");
    } finally {
      setAsking(false);
    }
  };

  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-label="Open Educator AI Assistant"
        title="AI Teaching Assistant"
        className="fixed bottom-20 right-4 md:bottom-6 md:right-6 z-40 inline-flex h-12 items-center gap-2 rounded-full bg-gradient-to-br from-blue-600 via-blue-900 to-rose-900 px-3.5 md:px-4 text-white shadow-xl ring-2 ring-white/50 transition hover:scale-105 active:scale-95 dark:ring-blue-300/30"
      >
        <Bot className="h-5 w-5" />
        <span className="hidden sm:inline text-xs font-semibold tracking-wide">AI Assistant</span>
      </button>

      {open && (
        <div
          className="fixed inset-0 z-50 flex flex-col justify-end md:items-end md:p-6 bg-slate-950/50 md:bg-slate-950/25 backdrop-blur-xs"
          onClick={() => setOpen(false)}
        >
          <div
            className="max-h-[82vh] md:h-[520px] w-full md:max-w-md rounded-t-2xl md:rounded-2xl border-t md:border border-slate-200 bg-white p-4 shadow-2xl flex flex-col gap-3 dark:border-slate-800 dark:bg-slate-900"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 min-w-0">
                <span className="icon-badge-glass shrink-0">
                  <Bot className="h-4 w-4" />
                </span>
                <div className="min-w-0">
                  <h2 className="text-sm font-bold truncate">AI Teaching Assistant</h2>
                  <p className="text-[11px] text-slate-500 truncate">
                    General knowledge, pedagogy &amp; subject help
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => setOpen(false)}
                aria-label="Close AI Assistant"
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleAsk} className="flex gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask anything (e.g. Explain Bloom's L5, B-Tree vs Hash)..."
                className="flex-1 min-w-0 rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                disabled={asking || !question.trim()}
                className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-2 text-xs font-semibold text-white disabled:opacity-60 shrink-0"
              >
                {asking ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
                Ask
              </button>
            </form>

            <div className="flex-1 overflow-y-auto space-y-2.5 pr-0.5">
              {history.length === 0 ? (
                <p className="text-center text-xs text-slate-500 py-4">
                  Ask any general subject, curriculum design, or teaching question.
                </p>
              ) : (
                history.map((item, idx) => (
                  <div key={idx} className="rounded-xl bg-slate-50 p-3 text-xs space-y-2 dark:bg-slate-800/60">
                    <div className="font-semibold text-indigo-700 dark:text-blue-300 flex items-center gap-1.5">
                      <Sparkles className="h-3.5 w-3.5 shrink-0" />
                      <span>{item.question}</span>
                    </div>
                    <p className="text-slate-800 dark:text-slate-100 whitespace-pre-line">{item.answer}</p>
                    {item.example && (
                      <div className="rounded-lg border border-indigo-100 bg-white/80 p-2.5 dark:border-indigo-900/50 dark:bg-slate-900/60">
                        <span className="text-[10px] font-bold uppercase tracking-wide text-indigo-700 dark:text-blue-300">
                          Example
                        </span>
                        <p className="mt-0.5 text-slate-700 dark:text-slate-200 whitespace-pre-line">
                          {item.example}
                        </p>
                      </div>
                    )}
                    {item.key_points?.length > 0 && (
                      <ul className="list-disc pl-4 text-[11px] text-slate-600 dark:text-slate-300 space-y-0.5">
                        {item.key_points.map((pt, i) => (
                          <li key={i}>{pt}</li>
                        ))}
                      </ul>
                    )}
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </>
  );
}
