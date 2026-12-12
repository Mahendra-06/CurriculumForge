import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  Bot,
  Download,
  FileQuestion,
  FileText,
  GraduationCap,
  Link2,
  Loader2,
  Plus,
  Send,
  Sparkles,
} from "lucide-react";
import { apiFetch, ApiError, getApiBase, getStoredTokens } from "../../api/client";
import { useToast } from "../../components/ToastContext";

function formatBytes(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function StudentPortalPage() {
  const [inviteInput, setInviteInput] = useState("");
  const [joining, setJoining] = useState(false);
  const [selectedId, setSelectedId] = useState("");
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [qaByClassroom, setQaByClassroom] = useState({});

  const queryClient = useQueryClient();
  const { showToast } = useToast();
  const { access } = getStoredTokens();
  const tokenQs = access ? `access_token=${encodeURIComponent(access)}` : "";

  const { data: classrooms = [], isLoading } = useQuery({
    queryKey: ["student-classrooms"],
    queryFn: () => apiFetch("/student/classrooms"),
  });

  const activeClassroom =
    classrooms.find((c) => c.id === selectedId) || classrooms[0] || null;

  const handleJoin = async (e) => {
    e.preventDefault();
    if (!inviteInput.trim()) return;
    setJoining(true);
    try {
      const joined = await apiFetch("/student/join", {
        method: "POST",
        body: JSON.stringify({ invite_token: inviteInput.trim() }),
      });
      setInviteInput("");
      setSelectedId(joined.id);
      queryClient.invalidateQueries({ queryKey: ["student-classrooms"] });
      showToast(`Joined "${joined.name}"!`, "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Invalid classroom invite link", "error");
    } finally {
      setJoining(false);
    }
  };

  const handleAsk = async (e) => {
    e.preventDefault();
    if (!activeClassroom || !question.trim()) return;
    const qText = question.trim();
    setAsking(true);
    try {
      const answer = await apiFetch(`/public/classroom/${activeClassroom.invite_token}/ask`, {
        method: "POST",
        body: JSON.stringify({ question: qText }),
      });
      setQaByClassroom((prev) => ({
        ...prev,
        [activeClassroom.id]: [answer, ...(prev[activeClassroom.id] || [])],
      }));
      setQuestion("");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "AI assistant error", "error");
    } finally {
      setAsking(false);
    }
  };

  const history = activeClassroom ? qaByClassroom[activeClassroom.id] || [] : [];

  return (
    <div className="space-y-6 animate-fade-up">
      <div>
        <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">Student Classroom Portal</h1>
        <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
          Join your educator&apos;s classroom, access shared courses, question banks &amp; files, and ask the AI Study Assistant.
        </p>
      </div>

      {/* Join Classroom Bar */}
      <form
        onSubmit={handleJoin}
        className="rounded-2xl border border-slate-200 bg-white p-5 flex flex-wrap items-center gap-3 dark:border-slate-800 dark:bg-slate-900"
      >
        <span className="icon-badge-glass">
          <Link2 className="h-4 w-4" />
        </span>
        <input
          type="text"
          value={inviteInput}
          onChange={(e) => setInviteInput(e.target.value)}
          placeholder="Paste classroom invite link or code..."
          className="w-full sm:flex-1 sm:min-w-[220px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
        />
        <button
          type="submit"
          disabled={joining || !inviteInput.trim()}
          className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
        >
          {joining ? <Loader2 className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
          Join Classroom
        </button>
      </form>

      {isLoading ? (
        <div className="py-12 text-center text-sm text-slate-500">Loading your classrooms...</div>
      ) : !activeClassroom ? (
        <div className="mx-auto max-w-xl rounded-2xl border border-slate-200 bg-white p-8 text-center space-y-3 dark:border-slate-800 dark:bg-slate-900">
          <div className="mx-auto icon-badge-glass h-12 w-12">
            <GraduationCap className="h-6 w-6" />
          </div>
          <h2 className="text-lg font-bold">No Classrooms Joined Yet</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Paste an invite link from your educator above to join a classroom and access shared files &amp; AI study help.
          </p>
        </div>
      ) : (
        <>
          {/* Classroom Switcher */}
          <div className="flex flex-wrap gap-2">
            {classrooms.map((cls) => {
              const selected = cls.id === activeClassroom.id;
              return (
                <button
                  key={cls.id}
                  type="button"
                  onClick={() => setSelectedId(cls.id)}
                  className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                    selected
                      ? "border-indigo-600 bg-indigo-50 text-indigo-800 dark:bg-indigo-950/70 dark:text-blue-200"
                      : "border-slate-200 bg-white/80 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900/70 dark:text-slate-300"
                  }`}
                >
                  <GraduationCap className="h-3.5 w-3.5" />
                  <span>{cls.name}</span>
                  <span className="text-[10px] opacity-75">· {cls.educator_name}</span>
                </button>
              );
            })}
          </div>

          {/* Selected Classroom Header + Visible AI Assistant Button */}
          <div className="rounded-2xl border border-slate-200 bg-white p-5 flex flex-wrap items-center justify-between gap-4 dark:border-slate-800 dark:bg-slate-900">
            <div>
              <div className="text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-blue-300">
                {activeClassroom.educator_name}&apos;s Classroom
              </div>
              <h2 className="text-xl font-bold">{activeClassroom.name}</h2>
              <p className="text-xs text-slate-500 mt-0.5">{activeClassroom.description}</p>
            </div>
            <button
              type="button"
              onClick={() => setAssistantOpen((v) => !v)}
              className="w-full sm:w-auto inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:scale-[1.02]"
            >
              <Bot className="h-4 w-4" />
              <span>{assistantOpen ? "Hide AI Assistant" : "AI Assistant"}</span>
            </button>
          </div>

          {/* Classroom AI Study Assistant (opens when medium icon is clicked) */}
          {assistantOpen && (
            <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold flex items-center gap-2.5">
                  <span className="icon-badge-glass">
                    <Bot className="h-4 w-4" />
                  </span>
                  AI Study Assistant — {activeClassroom.name}
                </h2>
                <button
                  type="button"
                  onClick={() => setAssistantOpen(false)}
                  className="text-xs font-medium text-slate-500 hover:text-slate-700 dark:hover:text-slate-200"
                >
                  Close
                </button>
              </div>

              <form onSubmit={handleAsk} className="flex flex-wrap gap-2">
                <input
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask a question about the classroom files (e.g. Define OLAP, Explain K-Means with a sample)..."
                  className="w-full sm:flex-1 sm:min-w-[220px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
                />
                <button
                  type="submit"
                  disabled={asking || !question.trim()}
                  className="w-full sm:w-auto inline-flex items-center justify-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
                >
                  {asking ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                  {asking ? "Thinking..." : "Ask AI"}
                </button>
              </form>

              {history.length > 0 && (
                <div className="space-y-3">
                  {history.map((item, idx) => (
                    <div key={idx} className="rounded-xl bg-slate-50 p-4 text-sm space-y-2.5 dark:bg-slate-800/60">
                      <div className="font-semibold text-indigo-700 dark:text-blue-300 flex items-center gap-1.5">
                        <Sparkles className="h-4 w-4 shrink-0" />
                        <span>Q: {item.question}</span>
                      </div>
                      <div>
                        <span className="text-xs font-bold uppercase tracking-wide text-slate-500">
                          Definition &amp; Explanation
                        </span>
                        <p className="mt-0.5 text-slate-800 dark:text-slate-100">{item.definition}</p>
                      </div>
                      <div className="rounded-lg border border-indigo-100 bg-white/80 p-3 text-xs dark:border-indigo-900/50 dark:bg-slate-900/60">
                        <span className="font-bold uppercase tracking-wide text-indigo-700 dark:text-blue-300">
                          Sample Example
                        </span>
                        <p className="mt-1 text-slate-700 dark:text-slate-200 whitespace-pre-line">
                          {item.sample_example}
                        </p>
                      </div>
                      {item.key_takeaways?.length > 0 && (
                        <ul className="list-disc pl-5 text-xs text-slate-600 dark:text-slate-300 space-y-0.5">
                          {item.key_takeaways.map((t, i) => (
                            <li key={i}>{t}</li>
                          ))}
                        </ul>
                      )}
                      <div className="text-[11px] text-slate-500">
                        Sources: {(item.sources || []).join(", ")}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Shared Courses */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-indigo-600" />
                Shared Courses ({activeClassroom.courses.length})
              </h2>
              {activeClassroom.courses.length === 0 ? (
                <p className="text-sm text-slate-500">No courses shared yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {activeClassroom.courses.map((c) => (
                    <div
                      key={c.course_id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-3.5 dark:bg-slate-800/60"
                    >
                      <div>
                        <div className="font-semibold text-sm">{c.title}</div>
                        <div className="text-xs text-slate-500 capitalize">
                          {c.level} · {c.duration_weeks}w · v{c.version_no}
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <a
                          href={`${getApiBase()}/public/classroom/${activeClassroom.invite_token}/courses/${c.course_id}/export?format=pdf&${tokenQs}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                        >
                          <Download className="h-3.5 w-3.5" />
                          PDF
                        </a>
                        <a
                          href={`${getApiBase()}/public/classroom/${activeClassroom.invite_token}/courses/${c.course_id}/export?format=docx&${tokenQs}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                        >
                          <Download className="h-3.5 w-3.5" />
                          DOCX
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Shared Files */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold flex items-center gap-2">
                <FileText className="h-4 w-4 text-indigo-600" />
                Shared Files &amp; Handouts ({activeClassroom.files.length})
              </h2>
              {activeClassroom.files.length === 0 ? (
                <p className="text-sm text-slate-500">No files shared yet.</p>
              ) : (
                <div className="space-y-2">
                  {activeClassroom.files.map((f) => (
                    <div
                      key={f.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-3.5 dark:bg-slate-800/60"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold text-sm truncate">{f.title}</div>
                        <div className="text-xs text-slate-500">
                          {f.filename} · {formatBytes(f.file_size)}
                        </div>
                      </div>
                      <a
                        href={`${getApiBase()}/public/classroom/${activeClassroom.invite_token}/files/${f.id}/download?${tokenQs}`}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                      >
                        <Download className="h-3.5 w-3.5" />
                        Download
                      </a>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Shared Question Banks */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3 lg:col-span-2 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold flex items-center gap-2">
                <FileQuestion className="h-4 w-4 text-indigo-600" />
                Shared Question Banks ({(activeClassroom.question_banks || []).length})
              </h2>
              {(activeClassroom.question_banks || []).length === 0 ? (
                <p className="text-sm text-slate-500">No question banks shared yet.</p>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {activeClassroom.question_banks.map((qb) => (
                    <div
                      key={qb.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-50 p-3.5 dark:bg-slate-800/60"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold text-sm truncate">{qb.course_title}</div>
                        <div className="text-xs text-slate-500">
                          {qb.subject_code} · {qb.question_count} questions
                        </div>
                      </div>
                      <div className="flex items-center gap-2">
                        <a
                          href={`${getApiBase()}/public/classroom/${activeClassroom.invite_token}/question-banks/${qb.id}/export?format=pdf&${tokenQs}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                        >
                          <Download className="h-3.5 w-3.5" />
                          PDF
                        </a>
                        <a
                          href={`${getApiBase()}/public/classroom/${activeClassroom.invite_token}/question-banks/${qb.id}/export?format=md&${tokenQs}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                        >
                          <Download className="h-3.5 w-3.5" />
                          MD
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
}
