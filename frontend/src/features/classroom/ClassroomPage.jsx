import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import {
  BookOpen,
  Check,
  Copy,
  FileQuestion,
  FileText,
  FolderUp,
  GraduationCap,
  Link2,
  Loader2,
  Plus,
  RefreshCw,
  Trash2,
  Upload,
  Users,
  X,
} from "lucide-react";
import { apiFetch, ApiError } from "../../api/client";
import { useToast } from "../../components/ToastContext";

function formatBytes(bytes) {
  if (!bytes) return "";
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function ClassroomPage() {
  const [activeId, setActiveId] = useState("");
  const [showCreateForm, setShowCreateForm] = useState(false);
  const [newName, setNewName] = useState("");
  const [newDesc, setNewDesc] = useState("");
  const [creating, setCreating] = useState(false);

  const [selectedCourseId, setSelectedCourseId] = useState("");
  const [copied, setCopied] = useState(false);

  const [fileTitle, setFileTitle] = useState("");
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadingFile, setUploadingFile] = useState(false);
  const [selectedQbId, setSelectedQbId] = useState("");
  const [sharingQb, setSharingQb] = useState(false);
  const fileInputRef = useRef(null);

  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const { data, isLoading } = useQuery({
    queryKey: ["my-classrooms"],
    queryFn: () => apiFetch("/classrooms"),
  });

  const { data: courseList } = useQuery({
    queryKey: ["courses-for-classroom"],
    queryFn: () => apiFetch("/courses?page_size=50"),
  });

  const { data: savedQuestionBanks = [] } = useQuery({
    queryKey: ["saved-question-banks"],
    queryFn: () => apiFetch("/tools/question-banks"),
  });

  const classrooms = data?.classrooms || [];
  const activeClassroom =
    classrooms.find((c) => c.id === activeId) || classrooms[0] || null;

  const readyCourses = (courseList?.items || []).filter(
    (c) => c.latest_version_no || c.status === "ready"
  );
  const sharedIds = new Set(
    (activeClassroom?.shared_courses || []).map((c) => c.course_id)
  );
  const unsharedReady = readyCourses.filter((c) => !sharedIds.has(c.id));
  const targetCourseId = selectedCourseId || unsharedReady[0]?.id || "";

  const isQbShared = (savedQb) =>
    (activeClassroom?.shared_question_banks || []).some(
      (shared) =>
        shared.course_title === savedQb.course_title &&
        shared.subject_code === savedQb.subject_code &&
        shared.question_count === (savedQb.questions?.length || 0)
    );
  const unsharedQbs = savedQuestionBanks.filter((qb) => !isQbShared(qb));
  const targetQbId = selectedQbId || unsharedQbs[0]?.id || "";

  const handleCreateClassroom = async (e) => {
    e.preventDefault();
    if (!newName.trim()) return;
    setCreating(true);
    try {
      const created = await apiFetch("/classrooms", {
        method: "POST",
        body: JSON.stringify({
          name: newName.trim(),
          description: newDesc.trim(),
        }),
      });
      setNewName("");
      setNewDesc("");
      setShowCreateForm(false);
      setActiveId(created.id);
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast(`Created classroom "${created.name}"!`, "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to create classroom", "error");
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteClassroom = async (cls) => {
    try {
      await apiFetch(`/classrooms/${cls.id}`, { method: "DELETE" });
      if (activeId === cls.id) setActiveId("");
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast(`Deleted "${cls.name}"`, "success");
    } catch {
      showToast("Failed to delete classroom", "error");
    }
  };

  const handleCopyInvite = () => {
    if (!activeClassroom?.invite_url) return;
    navigator.clipboard?.writeText(activeClassroom.invite_url);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
    showToast("Student invite link copied!", "success");
  };

  const handleRegenerateInvite = async () => {
    if (!activeClassroom) return;
    try {
      await apiFetch(`/classrooms/${activeClassroom.id}/invite/regenerate`, {
        method: "POST",
      });
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast("Invite link regenerated", "success");
    } catch {
      showToast("Failed to regenerate invite link", "error");
    }
  };

  const handleShareCourse = async (e) => {
    e.preventDefault();
    if (!activeClassroom || !targetCourseId) return;
    try {
      await apiFetch(`/classrooms/${activeClassroom.id}/courses`, {
        method: "POST",
        body: JSON.stringify({ course_id: targetCourseId }),
      });
      setSelectedCourseId("");
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast("Course shared in classroom!", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to share course", "error");
    }
  };

  const handleRemoveCourse = async (courseId) => {
    if (!activeClassroom) return;
    try {
      await apiFetch(`/classrooms/${activeClassroom.id}/courses/${courseId}`, {
        method: "DELETE",
      });
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast("Course removed from classroom", "success");
    } catch {
      showToast("Failed to remove course", "error");
    }
  };

  const handleUploadFile = async (e) => {
    e.preventDefault();
    if (!activeClassroom || !uploadFile) {
      showToast("Please choose a file to share", "error");
      return;
    }
    setUploadingFile(true);
    try {
      const fd = new FormData();
      fd.append("file", uploadFile);
      fd.append("title", fileTitle.trim() || uploadFile.name);
      await apiFetch(`/classrooms/${activeClassroom.id}/files`, {
        method: "POST",
        body: fd,
      });
      setFileTitle("");
      setUploadFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast("File shared in classroom!", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to upload file", "error");
    } finally {
      setUploadingFile(false);
    }
  };

  const handleDeleteFile = async (fileId) => {
    if (!activeClassroom) return;
    try {
      await apiFetch(`/classrooms/${activeClassroom.id}/files/${fileId}`, {
        method: "DELETE",
      });
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast("File removed", "success");
    } catch {
      showToast("Failed to remove file", "error");
    }
  };

  const handleDeleteQuestionBank = async (qbId) => {
    if (!activeClassroom) return;
    try {
      await apiFetch(`/classrooms/${activeClassroom.id}/question-banks/${qbId}`, {
        method: "DELETE",
      });
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast("Question bank removed from classroom", "success");
    } catch {
      showToast("Failed to remove question bank", "error");
    }
  };

  const handleShareQuestionBank = async (e) => {
    e.preventDefault();
    if (!activeClassroom || !targetQbId) return;
    const savedQb = savedQuestionBanks.find((qb) => qb.id === targetQbId);
    if (!savedQb) return;
    setSharingQb(true);
    try {
      await apiFetch(`/classrooms/${activeClassroom.id}/question-banks`, {
        method: "POST",
        body: JSON.stringify({
          course_title: savedQb.course_title,
          branch: savedQb.branch,
          regulation: savedQb.regulation,
          programme: savedQb.programme,
          subject_code: savedQb.subject_code,
          year_semester: savedQb.year_semester,
          questions: savedQb.questions,
        }),
      });
      setSelectedQbId("");
      queryClient.invalidateQueries({ queryKey: ["my-classrooms"] });
      showToast("Question bank shared in classroom!", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to share question bank", "error");
    } finally {
      setSharingQb(false);
    }
  };

  if (isLoading) {
    return <div className="py-12 text-center text-sm text-slate-500">Loading classrooms...</div>;
  }

  return (
    <div className="space-y-6 animate-fade-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">Classrooms</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Create classrooms, invite students via link, and share prepared courses, question banks &amp; files.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreateForm((v) => !v)}
          className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white"
        >
          <Plus className="h-4 w-4" />
          {classrooms.length === 0 ? "Create Classroom" : "Create Another Classroom"}
        </button>
      </div>

      {showCreateForm && (
        <form
          onSubmit={handleCreateClassroom}
          className="rounded-2xl border border-slate-200 bg-white p-5 space-y-3 dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex items-center justify-between">
            <h2 className="font-semibold text-sm">New Classroom</h2>
            <button
              type="button"
              onClick={() => setShowCreateForm(false)}
              className="text-xs text-slate-500 hover:text-slate-700"
            >
              Cancel
            </button>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <input
              type="text"
              required
              value={newName}
              onChange={(e) => setNewName(e.target.value)}
              placeholder="Classroom name (e.g. CSE 3rd Year - Cloud)"
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <input
              type="text"
              value={newDesc}
              onChange={(e) => setNewDesc(e.target.value)}
              placeholder="Short description (optional)"
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <button
            type="submit"
            disabled={creating}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white disabled:opacity-60"
          >
            {creating ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Plus className="h-3.5 w-3.5" />}
            Create Classroom
          </button>
        </form>
      )}

      {!activeClassroom ? (
        <div className="mx-auto max-w-2xl rounded-2xl border border-slate-200 bg-white p-8 text-center space-y-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="mx-auto icon-badge-glass h-12 w-12">
            <GraduationCap className="h-6 w-6" />
          </div>
          <h2 className="text-xl font-bold">No Classroom Yet</h2>
          <p className="text-sm text-slate-600 dark:text-slate-300">
            Click <strong>Create Classroom</strong> above to create a classroom, invite students with a link, and share your courses or files.
          </p>
        </div>
      ) : (
        <>
          {/* Classroom Switcher Tabs */}
          <div className="flex flex-wrap items-center gap-2">
            {classrooms.map((cls) => {
              const selected = cls.id === activeClassroom.id;
              return (
                <div
                  key={cls.id}
                  className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition ${
                    selected
                      ? "border-indigo-600 bg-indigo-50 text-indigo-800 dark:bg-indigo-950/70 dark:text-blue-200"
                      : "border-slate-200 bg-white/80 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900/70 dark:text-slate-300"
                  }`}
                >
                  <button
                    type="button"
                    onClick={() => setActiveId(cls.id)}
                    className="inline-flex items-center gap-1.5"
                  >
                    <GraduationCap className="h-3.5 w-3.5" />
                    <span>{cls.name}</span>
                    <span className="rounded-full bg-white/80 px-1.5 py-0.5 text-[10px] dark:bg-slate-800">
                      {cls.students.length}
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDeleteClassroom(cls)}
                    title={`Delete ${cls.name}`}
                    aria-label={`Delete ${cls.name}`}
                    className="rounded p-0.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              );
            })}
          </div>

          {/* Step 1: Invite Students Link */}
          <div className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-6 space-y-3 dark:border-slate-800 dark:bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="font-semibold flex items-center gap-2.5">
                <span className="icon-badge-glass">
                  <Link2 className="h-4 w-4" />
                </span>
                Step 1: Invite Students to &ldquo;{activeClassroom.name}&rdquo;
              </h2>
              <div className="flex items-center gap-3">
                <button
                  type="button"
                  onClick={handleRegenerateInvite}
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-indigo-600 hover:underline dark:text-indigo-400"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Reset Link
                </button>
                <button
                  type="button"
                  onClick={() => handleDeleteClassroom(activeClassroom)}
                  className="inline-flex items-center gap-1.5 rounded-lg border border-rose-200 px-2.5 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50 dark:border-rose-800 dark:text-rose-400 dark:hover:bg-rose-950/50"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Delete Classroom
                </button>
              </div>
            </div>
            <p className="text-xs text-slate-500">
              Send this invite link to students. Once they enter their name &amp; email, they get access to all shared courses and files in this classroom.
            </p>
            <div className="flex flex-wrap items-center gap-2 rounded-xl bg-slate-50 p-3 dark:bg-slate-800/60">
              <a
                href={activeClassroom.invite_url}
                target="_blank"
                rel="noreferrer"
                className="flex-1 min-w-0 truncate font-mono text-xs text-indigo-700 underline dark:text-blue-300"
              >
                {activeClassroom.invite_url}
              </a>
              <button
                type="button"
                onClick={handleCopyInvite}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white"
              >
                {copied ? <Check className="h-3.5 w-3.5" /> : <Copy className="h-3.5 w-3.5" />}
                {copied ? "Copied" : "Copy Invite Link"}
              </button>
            </div>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Step 2: Share Prepared Courses */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold flex items-center gap-2.5">
                <span className="icon-badge-glass">
                  <BookOpen className="h-4 w-4" />
                </span>
                Step 2: Shared Courses
              </h2>

              {unsharedReady.length > 0 && (
                <form onSubmit={handleShareCourse} className="space-y-2">
                  <select
                    value={targetCourseId}
                    onChange={(e) => setSelectedCourseId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
                  >
                    {unsharedReady.map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.title} ({c.level})
                      </option>
                    ))}
                  </select>
                  <button
                    type="submit"
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Share Course
                  </button>
                </form>
              )}

              {activeClassroom.shared_courses.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No courses shared in this classroom yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {activeClassroom.shared_courses.map((c) => (
                    <div
                      key={c.course_id}
                      className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60"
                    >
                      <div className="min-w-0">
                        <Link
                          to={`/courses/${c.course_id}`}
                          className="font-semibold hover:underline truncate block"
                        >
                          {c.title}
                        </Link>
                        <span className="text-slate-500 capitalize">
                          {c.level} · {c.duration_weeks}w · v{c.version_no}
                        </span>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleRemoveCourse(c.course_id)}
                        className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                        title="Remove course"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Step 3: Share Files & Handouts */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold flex items-center gap-2.5">
                <span className="icon-badge-glass">
                  <FolderUp className="h-4 w-4" />
                </span>
                Step 3: Shared Files
              </h2>

              <form onSubmit={handleUploadFile} className="space-y-2.5">
                <input
                  type="text"
                  value={fileTitle}
                  onChange={(e) => setFileTitle(e.target.value)}
                  placeholder="File title (optional)"
                  className="w-full rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs dark:border-slate-700 dark:bg-slate-950"
                />
                <div className="flex flex-wrap items-center gap-2 rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-2.5 dark:border-slate-700 dark:bg-slate-950/50">
                  <label
                    htmlFor="cls-file-input"
                    className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-indigo-200 bg-white px-3 py-1.5 text-xs font-semibold text-indigo-700 shadow-sm hover:bg-indigo-50 dark:border-indigo-700 dark:bg-slate-900 dark:text-indigo-300"
                  >
                    <Upload className="h-3.5 w-3.5" />
                    Choose File
                  </label>
                  <input
                    ref={fileInputRef}
                    id="cls-file-input"
                    type="file"
                    onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                    className="sr-only"
                  />
                  {uploadFile ? (
                    <span className="truncate text-xs font-medium flex-1">
                      {uploadFile.name}
                    </span>
                  ) : (
                    <span className="text-xs text-slate-500">No file chosen</span>
                  )}
                </div>
                <button
                  type="submit"
                  disabled={uploadingFile}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                >
                  {uploadingFile ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Upload className="h-3.5 w-3.5" />}
                  Share File
                </button>
              </form>

              {(activeClassroom.shared_files || []).length === 0 ? (
                <p className="text-xs text-slate-500">
                  No files uploaded to this classroom yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {activeClassroom.shared_files.map((f) => (
                    <div
                      key={f.id}
                      className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60"
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <FileText className="h-4 w-4 text-indigo-600 shrink-0" />
                        <div className="min-w-0">
                          <div className="font-semibold truncate">{f.title}</div>
                          <div className="text-slate-500">
                            {f.filename} · {formatBytes(f.file_size)}
                          </div>
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteFile(f.id)}
                        className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                        title="Delete file"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Step 4: Shared Question Banks */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold flex items-center gap-2.5">
                <span className="icon-badge-glass">
                  <FileQuestion className="h-4 w-4" />
                </span>
                Step 4: Shared Question Banks
              </h2>

              {unsharedQbs.length > 0 && (
                <form onSubmit={handleShareQuestionBank} className="space-y-2">
                  <select
                    value={targetQbId}
                    onChange={(e) => setSelectedQbId(e.target.value)}
                    className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-xs dark:border-slate-700 dark:bg-slate-950"
                  >
                    {unsharedQbs.map((qb) => (
                      <option key={qb.id} value={qb.id}>
                        {qb.course_title} ({qb.unit_label} · {qb.questions?.length || 0} Qs)
                      </option>
                    ))}
                  </select>
                  <button
                    type="submit"
                    disabled={sharingQb}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white disabled:opacity-60"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    {sharingQb ? "Sharing..." : "Share Question Bank"}
                  </button>
                </form>
              )}

              {(activeClassroom.shared_question_banks || []).length === 0 ? (
                <p className="text-xs text-slate-500">
                  No question banks shared in this classroom yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {activeClassroom.shared_question_banks.map((qb) => (
                    <div
                      key={qb.id}
                      className="flex items-center justify-between gap-2 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold truncate">{qb.course_title}</div>
                        <div className="text-slate-500">
                          {qb.subject_code} · {qb.question_count} questions
                        </div>
                      </div>
                      <button
                        type="button"
                        onClick={() => handleDeleteQuestionBank(qb.id)}
                        className="rounded p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600 dark:hover:bg-rose-950/50"
                        title="Remove question bank"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                      </button>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Joined Students */}
            <div className="rounded-2xl border border-slate-200 bg-white p-6 space-y-4 dark:border-slate-800 dark:bg-slate-900">
              <h2 className="font-semibold flex items-center gap-2.5">
                <span className="icon-badge-glass">
                  <Users className="h-4 w-4" />
                </span>
                Joined Students ({activeClassroom.students.length})
              </h2>

              {activeClassroom.students.length === 0 ? (
                <p className="text-xs text-slate-500">
                  No students have joined yet. Share the invite link in Step 1.
                </p>
              ) : (
                <div className="space-y-2 max-h-72 overflow-y-auto">
                  {activeClassroom.students.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between rounded-xl bg-slate-50 px-3 py-2 text-xs dark:bg-slate-800/60"
                    >
                      <div className="min-w-0">
                        <div className="font-semibold truncate">{s.name}</div>
                        <div className="text-slate-500 truncate">{s.email}</div>
                      </div>
                      <span className="text-[11px] text-slate-400 shrink-0">
                        {new Date(s.joined_at).toLocaleDateString()}
                      </span>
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
