import { useState } from "react";
import { Link, useLocation, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  Bot,
  Download,
  FileQuestion,
  FileText,
  GraduationCap,
  Loader2,
  LogIn,
  Send,
  Sparkles,
  Users,
} from "lucide-react";
import { apiFetch, ApiError, getApiBase, getStoredTokens } from "../../api/client";
import { useToast } from "../../components/ToastContext";
import { useAuth } from "../auth/AuthContext";

function formatBytes(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function ClassroomJoinPage() {
  const { inviteToken } = useParams();
  const location = useLocation();
  const { user, loading: authLoading } = useAuth();
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const [joining, setJoining] = useState(false);
  const [joinedNow, setJoinedNow] = useState(false);
  const [question, setQuestion] = useState("");
  const [asking, setAsking] = useState(false);
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [qaHistory, setQaHistory] = useState([]);

  const { access } = getStoredTokens();
  const tokenQs = access ? `access_token=${encodeURIComponent(access)}` : "";

  const { data: info, isLoading: infoLoading, isError: infoError } = useQuery({
    queryKey: ["public-classroom-info", inviteToken, user?.id],
    queryFn: () => apiFetch(`/public/classroom/${inviteToken}`),
    enabled: Boolean(inviteToken),
  });

  const isMember = Boolean(info?.is_enrolled || joinedNow);

  const handleJoinClassroom = async () => {
    if (!inviteToken) return;
    setJoining(true);
    try {
      await apiFetch("/student/join", {
        method: "POST",
        body: JSON.stringify({ invite_token: inviteToken }),
      });
      setJoinedNow(true);
      queryClient.invalidateQueries({ queryKey: ["public-classroom-info", inviteToken] });
      queryClient.invalidateQueries({ queryKey: ["student-classrooms"] });
      showToast(`Joined "${info?.name || "classroom"}"!`, "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to join classroom", "error");
    } finally {
      setJoining(false);
    }
  };

  const {
    data: materials,
    isLoading: materialsLoading,
    refetch: refetchMaterials,
  } = useQuery({
    queryKey: ["public-classroom-materials", inviteToken, user?.id],
    queryFn: () => apiFetch(`/public/classroom/${inviteToken}/materials`),
    enabled: Boolean(inviteToken && user && isMember),
  });

  const handleAskAssistant = async (e) => {
    e.preventDefault();
    if (!question.trim() || !user) return;
    const qText = question.trim();
    setAsking(true);
    try {
      const answer = await apiFetch(`/public/classroom/${inviteToken}/ask`, {
        method: "POST",
        body: JSON.stringify({ question: qText }),
      });
      setQaHistory((prev) => [answer, ...prev]);
      setQuestion("");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "AI assistant error", "error");
    } finally {
      setAsking(false);
    }
  };

  if (infoLoading || authLoading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading classroom...</div>;
  }

  if (infoError || !info) {
    return (
      <div className="mx-auto max-w-lg py-12 text-center">
        <h1 className="text-xl font-bold">Classroom invite unavailable</h1>
        <p className="mt-2 text-sm text-slate-500">
          This classroom invite link is invalid or has been reset by the educator.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-4xl space-y-6 py-4">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-2 dark:border-slate-800 dark:bg-slate-900">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-wider text-indigo-600 dark:text-blue-300">
            <GraduationCap className="h-4 w-4" />
            <span>Educator Classroom · {info.educator_name}</span>
          </div>
          {user && (
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-xs text-slate-600 dark:text-slate-300">
                Signed in as <strong>{user.name}</strong>
              </span>
              <button
                type="button"
                onClick={() => setAssistantOpen((v) => !v)}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:scale-[1.02]"
              >
                <Bot className="h-4 w-4" />
                <span>{assistantOpen ? "Hide AI Assistant" : "AI Assistant"}</span>
              </button>
            </div>
          )}
        </div>
        <h1 className="text-2xl font-bold">{info.name}</h1>
        <p className="text-sm text-slate-600 dark:text-slate-300">{info.description}</p>
        <div className="pt-1 flex items-center gap-2 text-xs text-slate-500">
          <Users className="h-3.5 w-3.5" />
          <span>{info.student_count} enrolled students</span>
        </div>
      </div>

      {!user ? (
        <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 text-center space-y-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="mx-auto icon-badge-glass h-11 w-11">
            <LogIn className="h-5 w-5" />
          </div>
          <h2 className="text-lg font-bold">Sign in to Access Classroom</h2>
          <p className="text-xs text-slate-600 dark:text-slate-300">
            Sign in with your account (or create a Student account) to view shared courses, download files, and use the AI Study Assistant.
          </p>
          <Link
            to={`/auth?next=${encodeURIComponent(location.pathname)}`}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white"
          >
            <LogIn className="h-4 w-4" />
            Sign In / Create Account
          </Link>
        </div>
      ) : !isMember ? (
        <div className="mx-auto max-w-md rounded-2xl border border-slate-200 bg-white p-6 text-center space-y-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="mx-auto icon-badge-glass h-11 w-11">
            <GraduationCap className="h-5 w-5" />
          </div>
          <h2 className="text-lg font-bold">Join &ldquo;{info.name}&rdquo;</h2>
          <p className="text-xs text-slate-600 dark:text-slate-300">
            Click below to join this classroom and access shared courses, files, question banks, and the AI Study Assistant.
          </p>
          <button
            type="button"
            disabled={joining}
            onClick={handleJoinClassroom}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white disabled:opacity-60"
          >
            {joining ? <Loader2 className="h-4 w-4 animate-spin" /> : <GraduationCap className="h-4 w-4" />}
            {joining ? "Joining..." : "Join Classroom"}
          </button>
        </div>
      ) : materialsLoading ? (
        <div className="py-8 text-center text-sm text-slate-500">Loading classroom materials...</div>
      ) : (
        <>
          {/* AI Study Assistant (opens when medium icon is clicked) */}
          {assistantOpen && (
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h2 className="font-semibold flex items-center gap-2.5">
                  <span className="icon-badge-glass">
                    <Bot className="h-4 w-4" />
                  </span>
                  Classroom AI Study Assistant (Groq + RAG)
                </h2>
                <button
                  type="button"
                  onClick={() => setAssistantOpen(false)}
                  className="text-xs font-medium text-slate-500 hover:text-slate-700 dark:hover:text-slate-200"
                >
                  Close
                </button>
              </div>

            <form onSubmit={handleAskAssistant} className="flex flex-wrap gap-2">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="Ask any question about the shared files (e.g. Define OLAP, Explain K-Means with an example)..."
                className="flex-1 min-w-[220px] rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
              />
              <button
                type="submit"
                disabled={asking || !question.trim()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
              >
                {asking ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                {asking ? "Thinking..." : "Ask AI"}
              </button>
            </form>

            {qaHistory.length > 0 && (
              <div className="space-y-3">
                {qaHistory.map((item, idx) => (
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
                Shared Courses ({(materials?.courses || []).length})
              </h2>
              {(materials?.courses || []).length === 0 ? (
                <p className="text-sm text-slate-500">No courses shared yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {materials.courses.map((c) => (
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
                          href={`${getApiBase()}/public/classroom/${inviteToken}/courses/${c.course_id}/export?format=pdf&${tokenQs}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                        >
                          <Download className="h-3.5 w-3.5" />
                          PDF
                        </a>
                        <a
                          href={`${getApiBase()}/public/classroom/${inviteToken}/courses/${c.course_id}/export?format=docx&${tokenQs}`}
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

            {/* Shared Files & Handouts */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-3 dark:border-slate-800 dark:bg-slate-900">
              <div className="flex items-center justify-between">
                <h2 className="font-semibold flex items-center gap-2">
                  <FileText className="h-4 w-4 text-indigo-600" />
                  Shared Files &amp; Handouts ({(materials?.files || []).length})
                </h2>
                <button
                  type="button"
                  onClick={() => refetchMaterials()}
                  className="text-xs text-indigo-600 hover:underline dark:text-blue-300"
                >
                  Refresh
                </button>
              </div>
              {(materials?.files || []).length === 0 ? (
                <p className="text-sm text-slate-500">No files shared yet.</p>
              ) : (
                <div className="space-y-2">
                  {materials.files.map((f) => (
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
                        href={`${getApiBase()}/public/classroom/${inviteToken}/files/${f.id}/download?${tokenQs}`}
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
                Shared Question Banks ({(materials?.question_banks || []).length})
              </h2>
              {(materials?.question_banks || []).length === 0 ? (
                <p className="text-sm text-slate-500">No question banks shared yet.</p>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  {materials.question_banks.map((qb) => (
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
                          href={`${getApiBase()}/public/classroom/${inviteToken}/question-banks/${qb.id}/export?format=pdf&${tokenQs}`}
                          className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-semibold hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900"
                        >
                          <Download className="h-3.5 w-3.5" />
                          PDF
                        </a>
                        <a
                          href={`${getApiBase()}/public/classroom/${inviteToken}/question-banks/${qb.id}/export?format=md&${tokenQs}`}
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
