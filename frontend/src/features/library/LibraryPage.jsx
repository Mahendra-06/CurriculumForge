import { useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  BookOpen,
  ExternalLink,
  FileText,
  Globe,
  Loader2,
  Search,
  Sparkles,
  Trash2,
  Upload,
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

export function LibraryPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [searchMode, setSearchMode] = useState("hybrid");
  const [searchResults, setSearchResults] = useState([]);
  const [webResults, setWebResults] = useState([]);
  const [searching, setSearching] = useState(false);
  const [hasSearched, setHasSearched] = useState(false);

  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("computer-science");
  const [level, setLevel] = useState("intermediate");
  const [license, setLicense] = useState("CC-BY-4.0");
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [deletingId, setDeletingId] = useState(null);

  const fileInputRef = useRef(null);
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const { data: docs, isLoading } = useQuery({
    queryKey: ["library-documents"],
    queryFn: () => apiFetch("/library/documents"),
  });

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      showToast("Please select a PDF, DOCX, TXT, or MD file", "error");
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", title.trim() || file.name);
      fd.append("subject", subject.trim() || "general");
      fd.append("level", level);
      fd.append("license", license.trim() || "CC-BY-4.0");
      await apiFetch("/library/documents", { method: "POST", body: fd });
      setTitle("");
      setFile(null);
      if (fileInputRef.current) fileInputRef.current.value = "";
      queryClient.invalidateQueries({ queryKey: ["library-documents"] });
      showToast("Reference document indexed!", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Upload failed", "error");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (doc) => {
    setDeletingId(doc.id);
    try {
      await apiFetch(`/library/documents/${doc.id}`, { method: "DELETE" });
      queryClient.invalidateQueries({ queryKey: ["library-documents"] });
      showToast(`Removed "${doc.title}"`, "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Failed to delete document", "error");
    } finally {
      setDeletingId(null);
    }
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    setSearching(true);
    setHasSearched(true);
    try {
      const q = encodeURIComponent(searchQuery.trim());
      if (searchMode === "local" || searchMode === "hybrid") {
        const res = await apiFetch(`/library/search?q=${q}`);
        setSearchResults(res.results || []);
      } else {
        setSearchResults([]);
      }
      if (searchMode === "web" || searchMode === "hybrid") {
        const wres = await apiFetch(`/library/web-search?q=${q}`);
        setWebResults(wres.results || []);
      } else {
        setWebResults([]);
      }
    } catch {
      showToast("Search failed", "error");
    } finally {
      setSearching(false);
    }
  };

  const docCount = (docs || []).length;
  const totalResults = searchResults.length + webResults.length;

  return (
    <div className="space-y-6 animate-fade-up">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold tracking-tight">Reference Library</h1>
          <p className="mt-1 text-sm text-slate-600 dark:text-slate-400">
            Upload licensed syllabi, industry standards, and textbooks to ground AI curriculum generation in your own course materials.
          </p>
        </div>
        <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3 py-1 text-xs font-medium text-indigo-700 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300">
          <BookOpen className="h-3.5 w-3.5" />
          <span>{docCount} {docCount === 1 ? "document" : "documents"} indexed</span>
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        {/* Upload Reference Material Card */}
        <form
          onSubmit={handleUpload}
          className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm space-y-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <div className="flex items-center justify-between">
            <h2 className="font-semibold flex items-center gap-2.5 text-slate-900 dark:text-slate-100">
              <span className="icon-badge-glass">
                <Upload className="h-4 w-4" />
              </span>
              Upload Reference Material
            </h2>
            <span className="text-xs text-slate-500">PDF, DOCX, TXT, MD</span>
          </div>

          <div>
            <label htmlFor="lib-doc-title" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
              Document title
            </label>
            <input
              id="lib-doc-title"
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="e.g. AWS Cloud Practitioner Syllabus"
              className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950"
            />
          </div>

          <div className="grid gap-3 sm:grid-cols-3">
            <div>
              <label htmlFor="lib-subject" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                Subject / Domain
              </label>
              <input
                id="lib-subject"
                type="text"
                value={subject}
                onChange={(e) => setSubject(e.target.value)}
                placeholder="Subject"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
            <div>
              <label htmlFor="lib-level" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                Target Level
              </label>
              <select
                id="lib-level"
                value={level}
                onChange={(e) => setLevel(e.target.value)}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950"
              >
                <option value="all">All levels</option>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>
            </div>
            <div>
              <label htmlFor="lib-license" className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
                License
              </label>
              <input
                id="lib-license"
                type="text"
                value={license}
                onChange={(e) => setLicense(e.target.value)}
                placeholder="e.g. CC-BY-4.0"
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950"
              />
            </div>
          </div>

          <div>
            <span className="block text-xs font-medium text-slate-600 dark:text-slate-400 mb-1">
              File
            </span>
            <div className="flex flex-wrap items-center gap-3 rounded-xl border border-dashed border-slate-300 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-950/50">
              <label
                htmlFor="lib-file-input"
                className="inline-flex cursor-pointer items-center gap-2 rounded-lg border border-indigo-200 bg-white px-3.5 py-2 text-xs font-semibold text-indigo-700 shadow-sm transition hover:bg-indigo-50 dark:border-indigo-700 dark:bg-slate-900 dark:text-indigo-300 dark:hover:bg-indigo-950"
              >
                <Upload className="h-3.5 w-3.5" />
                Choose File
              </label>
              <input
                ref={fileInputRef}
                id="lib-file-input"
                type="file"
                aria-label="Upload reference document"
                accept=".pdf,.docx,.txt,.md"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                className="sr-only"
              />
              {file ? (
                <div className="flex flex-1 items-center justify-between gap-2 rounded-lg bg-white px-3 py-1.5 text-xs border border-slate-200 dark:bg-slate-900 dark:border-slate-700">
                  <span className="truncate font-medium text-slate-700 dark:text-slate-200">
                    {file.name} <span className="text-slate-400">({formatBytes(file.size)})</span>
                  </span>
                  <button
                    type="button"
                    onClick={() => {
                      setFile(null);
                      if (fileInputRef.current) fileInputRef.current.value = "";
                    }}
                    className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-slate-800"
                    aria-label="Clear selected file"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              ) : (
                <span className="text-xs text-slate-500">No file chosen · PDF, DOCX, TXT, or MD</span>
              )}
            </div>
          </div>

          <button
            type="submit"
            disabled={uploading}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
          >
            {uploading ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Indexing...
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                Upload &amp; Index
              </>
            )}
          </button>
        </form>

        {/* Hybrid Semantic & Web Search Card */}
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm flex flex-col space-y-4 dark:border-slate-800 dark:bg-slate-900">
          <div className="flex items-center justify-between">
            <h2 className="font-semibold flex items-center gap-2.5 text-slate-900 dark:text-slate-100">
              <span className="icon-badge-glass">
                <Search className="h-4 w-4" />
              </span>
              Hybrid Semantic &amp; Web Search
            </h2>
            {hasSearched && !searching && (
              <span className="text-xs text-slate-500">
                {totalResults} {totalResults === 1 ? "match" : "matches"}
              </span>
            )}
          </div>

          <div className="flex flex-wrap gap-2 text-xs">
            {[
              { id: "hybrid", label: "Hybrid (Library + Web)" },
              { id: "local", label: "Your Library" },
              { id: "web", label: "Live Web" },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setSearchMode(m.id)}
                className={`rounded-full px-3 py-1 font-medium border transition ${
                  searchMode === m.id
                    ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                    : "border-slate-200 text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <form onSubmit={handleSearch} className="flex gap-2">
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search concepts, industry skills, or standards..."
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20 dark:border-slate-700 dark:bg-slate-950"
            />
            <button
              type="submit"
              disabled={searching}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-indigo-700 disabled:opacity-60"
            >
              {searching ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
              Search
            </button>
          </form>

          <div className="flex-1 space-y-2.5 max-h-72 overflow-y-auto pr-1">
            {!hasSearched ? (
              <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 py-8 text-center text-xs text-slate-500 dark:border-slate-800">
                <Search className="h-5 w-5 text-slate-400 mb-1.5" />
                <p>Search your indexed library and live web sources to preview relevant reference material.</p>
              </div>
            ) : searching ? (
              <div className="flex items-center justify-center py-8 text-xs text-slate-500 gap-2">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                Searching semantic index...
              </div>
            ) : totalResults === 0 ? (
              <p className="py-6 text-center text-xs text-slate-500">
                No matching library excerpts or web results found for "{searchQuery}".
              </p>
            ) : (
              <>
                {searchResults.map((r) => (
                  <div
                    key={r.chunk_id}
                    className="rounded-xl border border-indigo-100 bg-indigo-50/50 p-3 text-xs dark:border-indigo-900/50 dark:bg-indigo-950/20"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 font-semibold text-indigo-700 dark:text-indigo-300">
                        <FileText className="h-3.5 w-3.5" />
                        {r.document_title}
                      </span>
                      <span className="rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-medium text-indigo-700 dark:bg-indigo-900 dark:text-indigo-200">
                        Library · {r.license}
                      </span>
                    </div>
                    <p className="mt-1.5 leading-relaxed text-slate-600 dark:text-slate-300">{r.text}</p>
                  </div>
                ))}
                {webResults.map((w) => (
                  <div
                    key={w.source_id}
                    className="rounded-xl border border-sky-100 bg-sky-50/60 p-3 text-xs dark:border-sky-900/50 dark:bg-sky-950/20"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <a
                        href={w.url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-semibold text-sky-700 hover:underline dark:text-sky-300"
                      >
                        <Globe className="h-3.5 w-3.5 shrink-0" />
                        <span className="truncate">{w.title}</span>
                        <ExternalLink className="h-3 w-3 shrink-0" />
                      </a>
                      <span className="rounded-full bg-sky-100 px-2 py-0.5 text-[10px] font-medium text-sky-700 dark:bg-sky-900 dark:text-sky-200">
                        Live Web
                      </span>
                    </div>
                    <p className="mt-1.5 leading-relaxed text-slate-600 dark:text-slate-300">{w.snippet}</p>
                  </div>
                ))}
              </>
            )}
          </div>
        </div>
      </div>

      {/* Indexed Documents List */}
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-center justify-between mb-4">
          <h2 className="font-semibold text-slate-900 dark:text-slate-100">Indexed Documents</h2>
          <span className="text-xs text-slate-500">Used automatically during brief drafting &amp; unit generation</span>
        </div>
        {isLoading ? (
          <div className="flex items-center gap-2 py-6 text-sm text-slate-500">
            <Loader2 className="h-4 w-4 animate-spin" />
            Loading documents...
          </div>
        ) : docCount === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-200 py-8 text-center text-sm text-slate-500 dark:border-slate-800">
            No documents uploaded yet. Upload a syllabus or textbook above to ground your courses.
          </div>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
            {docs.map((d) => (
              <div
                key={d.id}
                className="flex flex-wrap items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
              >
                <div className="flex items-start gap-3 min-w-0">
                  <div className="mt-0.5 icon-badge-glass shrink-0">
                    <FileText className="h-4 w-4" />
                  </div>
                  <div className="min-w-0">
                    <div className="font-medium text-slate-900 dark:text-slate-100 truncate">{d.title}</div>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                      <span className="rounded bg-slate-100 px-2 py-0.5 dark:bg-slate-800">{d.subject}</span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 capitalize dark:bg-slate-800">{d.level}</span>
                      <span className="rounded bg-slate-100 px-2 py-0.5 dark:bg-slate-800">{d.license}</span>
                      {typeof d.chunk_count === "number" && (
                        <span className="text-slate-400">· {d.chunk_count} sections</span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                    {d.status}
                  </span>
                  <button
                    type="button"
                    onClick={() => handleDelete(d)}
                    disabled={deletingId === d.id}
                    title="Delete document"
                    aria-label={`Delete ${d.title}`}
                    className="rounded-lg p-1.5 text-slate-400 transition hover:bg-rose-50 hover:text-rose-600 disabled:opacity-50 dark:hover:bg-rose-950/50 dark:hover:text-rose-400"
                  >
                    {deletingId === d.id ? (
                      <Loader2 className="h-4 w-4 animate-spin" />
                    ) : (
                      <Trash2 className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
