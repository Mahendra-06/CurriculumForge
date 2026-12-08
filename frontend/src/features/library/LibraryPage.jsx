import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Search, Upload } from "lucide-react";
import { apiFetch, ApiError } from "../../api/client";
import { useToast } from "../../components/ToastContext";

export function LibraryPage() {
  const [searchQuery, setSearchQuery] = useState("");
  const [searchMode, setSearchMode] = useState("hybrid");
  const [searchResults, setSearchResults] = useState([]);
  const [webResults, setWebResults] = useState([]);
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("computer-science");
  const [level, setLevel] = useState("intermediate");
  const [license, setLicense] = useState("CC-BY-4.0");
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const queryClient = useQueryClient();
  const { showToast } = useToast();

  const { data: docs, isLoading } = useQuery({
    queryKey: ["library-documents"],
    queryFn: () => apiFetch("/library/documents"),
  });

  const handleUpload = async (e) => {
    e.preventDefault();
    if (!file) {
      showToast("Please select a PDF, DOCX, or TXT file", "error");
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", file);
      fd.append("title", title || file.name);
      fd.append("subject", subject);
      fd.append("level", level);
      fd.append("license", license);
      await apiFetch("/library/documents", { method: "POST", body: fd });
      setTitle("");
      setFile(null);
      queryClient.invalidateQueries({ queryKey: ["library-documents"] });
      showToast("Reference document indexed!", "success");
    } catch (err) {
      showToast(err instanceof ApiError ? err.message : "Upload failed", "error");
    } finally {
      setUploading(false);
    }
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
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
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Reference Library</h1>
        <p className="text-sm text-slate-600 dark:text-slate-400">
          Upload licensed syllabi, standards, and textbooks to ground AI curriculum generation.
        </p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <form
          onSubmit={handleUpload}
          className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4 dark:border-slate-800 dark:bg-slate-900"
        >
          <h2 className="font-semibold flex items-center gap-2">
            <Upload className="h-4 w-4 text-indigo-600" />
            Upload Reference Material
          </h2>
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Document title"
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
          />
          <div className="grid gap-3 sm:grid-cols-3">
            <input
              type="text"
              value={subject}
              onChange={(e) => setSubject(e.target.value)}
              placeholder="Subject"
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <select
              value={level}
              onChange={(e) => setLevel(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            >
              <option value="all">All levels</option>
              <option value="beginner">Beginner</option>
              <option value="intermediate">Intermediate</option>
              <option value="advanced">Advanced</option>
            </select>
            <input
              type="text"
              value={license}
              onChange={(e) => setLicense(e.target.value)}
              placeholder="License (e.g. CC-BY-4.0)"
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
          </div>
          <input
            type="file"
            accept=".pdf,.docx,.txt,.md"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="block w-full text-xs text-slate-600 dark:text-slate-300"
          />
          <button
            type="submit"
            disabled={uploading}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
          >
            {uploading ? "Indexing..." : "Upload & Index"}
          </button>
        </form>

        <div className="rounded-2xl border border-slate-200 bg-white p-5 space-y-4 dark:border-slate-800 dark:bg-slate-900">
          <h2 className="font-semibold flex items-center gap-2">
            <Search className="h-4 w-4 text-indigo-600" />
            Hybrid Semantic &amp; Web Search
          </h2>
          <div className="flex gap-1.5 text-xs">
            {[
              { id: "hybrid", label: "Hybrid (Local + Web)" },
              { id: "local", label: "Local ChromaDB" },
              { id: "web", label: "Live Web" },
            ].map((m) => (
              <button
                key={m.id}
                type="button"
                onClick={() => setSearchMode(m.id)}
                className={`rounded-full px-2.5 py-1 font-medium border ${
                  searchMode === m.id
                    ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300"
                    : "border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300"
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
              className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm dark:border-slate-700 dark:bg-slate-950"
            />
            <button
              type="submit"
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Search
            </button>
          </form>
          <div className="space-y-2 max-h-64 overflow-y-auto">
            {searchResults.map((r) => (
              <div key={r.chunk_id} className="rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/60">
                <div className="font-semibold text-indigo-600 dark:text-indigo-400">
                  [Local] {r.document_title} ({r.license})
                </div>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{r.text}</p>
              </div>
            ))}
            {webResults.map((w) => (
              <div key={w.source_id} className="rounded-xl bg-sky-50/70 p-3 text-xs dark:bg-sky-950/30">
                <a
                  href={w.url}
                  target="_blank"
                  rel="noreferrer"
                  className="font-semibold text-sky-700 hover:underline dark:text-sky-300"
                >
                  [Web] {w.title}
                </a>
                <p className="mt-1 text-slate-600 dark:text-slate-300">{w.snippet}</p>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
        <h2 className="font-semibold mb-3">Indexed Documents</h2>
        {isLoading ? (
          <p className="text-sm text-slate-500">Loading...</p>
        ) : (docs || []).length === 0 ? (
          <p className="text-sm text-slate-500">No documents uploaded yet.</p>
        ) : (
          <div className="divide-y divide-slate-100 dark:divide-slate-800 text-sm">
            {docs.map((d) => (
              <div key={d.id} className="flex items-center justify-between py-2.5">
                <div>
                  <span className="font-medium">{d.title}</span>
                  <span className="ml-2 text-xs text-slate-500">
                    {d.subject} · {d.level} · {d.license}
                  </span>
                </div>
                <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700 dark:bg-emerald-950 dark:text-emerald-300">
                  {d.status}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
