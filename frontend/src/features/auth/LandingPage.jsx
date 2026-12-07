import { Link } from "react-router-dom";
import { ArrowRight, CheckCircle2, FileDown, Layers, Sparkles } from "lucide-react";
import { useAuth } from "./AuthContext";

export function LandingPage() {
  const { user } = useAuth();

  return (
    <div className="py-10 sm:py-16">
      <div className="mx-auto max-w-4xl text-center">
        <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-xs font-medium text-indigo-700 dark:border-indigo-800 dark:bg-indigo-950/60 dark:text-indigo-300">
          <Sparkles className="h-3.5 w-3.5" />
          AI-Powered Curriculum Architecture
        </div>
        <h1 className="mt-6 text-4xl font-bold tracking-tight sm:text-5xl">
          Design complete, outcome-aligned curricula in under a minute
        </h1>
        <p className="mt-4 text-lg text-slate-600 dark:text-slate-300">
          Enter your course requirements and get a structured, editable syllabus with units, weekly
          schedules, assessments, mini-projects, and industry skills—grounded in your reference library.
        </p>
        <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
          <Link
            to={user ? "/dashboard" : "/auth"}
            className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3 text-base font-semibold text-white shadow-sm hover:bg-indigo-700"
          >
            {user ? "Go to Dashboard" : "Get Started Free"}
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            to={user ? "/courses/new" : "/auth"}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-6 py-3 text-base font-semibold text-slate-800 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100 dark:hover:bg-slate-800"
          >
            Create a Course
          </Link>
        </div>
      </div>

      <div className="mt-16 grid gap-6 sm:grid-cols-3">
        {[
          {
            icon: Layers,
            title: "Staged & Validated",
            desc: "Multi-stage generation guarantees week counts, total hours, and outcome-to-assessment alignment.",
          },
          {
            icon: CheckCircle2,
            title: "Section-Level Editing",
            desc: "Edit any field inline or regenerate a single unit with custom instructions—every change is versioned.",
          },
          {
            icon: FileDown,
            title: "Export & Share",
            desc: "Download clean PDF and DOCX syllabi or publish revocable read-only share links for colleagues.",
          },
        ].map((item) => (
          <div
            key={item.title}
            className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm dark:border-slate-800 dark:bg-slate-900"
          >
            <item.icon className="h-6 w-6 text-indigo-600 dark:text-indigo-400" />
            <h2 className="mt-4 text-lg font-semibold">{item.title}</h2>
            <p className="mt-2 text-sm text-slate-600 dark:text-slate-300">{item.desc}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
