import { useState } from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  BookOpen,
  Bot,
  CheckCircle2,
  Database,
  FileDown,
  FileQuestion,
  GitBranch,
  GraduationCap,
  Layers,
  ShieldCheck,
  Sparkles,
  Users,
  Zap,
} from "lucide-react";
import { useAuth } from "./AuthContext";

const PREVIEW_TABS = [
  { id: "curriculum", label: "Syllabus Output" },
  { id: "qbank", label: "Question Bank" },
  { id: "classroom", label: "Student Portal" },
];

export function LandingPage() {
  const { user } = useAuth();
  const [previewTab, setPreviewTab] = useState("curriculum");

  const primaryCtaTo = user
    ? user.role === "student"
      ? "/student"
      : "/dashboard"
    : "/auth";

  const secondaryCtaTo = user
    ? user.role === "student"
      ? "/student"
      : "/courses/new"
    : "/auth";

  return (
    <div className="space-y-20 py-6 sm:py-12 animate-fade-up">
      {/* Hero Section */}
      <section className="grid items-center gap-10 lg:grid-cols-12 lg:gap-12">
        <div className="lg:col-span-6 space-y-6 text-center lg:text-left">
          <div className="inline-flex items-center gap-2 rounded-full border border-blue-900/15 bg-white/85 px-3.5 py-1.5 text-xs font-semibold text-blue-900 shadow-xs dark:border-blue-400/20 dark:bg-blue-950/60 dark:text-blue-200">
            <Sparkles className="h-3.5 w-3.5 text-blue-600 dark:text-blue-300" />
            <span>AI-Powered Curriculum Architecture Studio</span>
          </div>

          <h1 className="font-display text-3xl font-extrabold tracking-tight text-slate-900 sm:text-5xl lg:text-[3.25rem] lg:leading-[1.1] dark:text-white">
            Design complete, outcome-aligned curricula in under a minute
          </h1>

          <p className="mx-auto max-w-2xl text-base leading-relaxed text-slate-600 sm:text-lg lg:mx-0 dark:text-slate-300">
            Transform a brief course prompt or raw syllabus PDF into a validated, multi-unit syllabus
            with weekly schedules, Bloom&apos;s taxonomy outcomes, exam question banks, and live
            student classrooms grounded in your reference library.
          </p>

          <div className="flex flex-wrap items-center justify-center gap-3.5 lg:justify-start">
            <Link
              to={primaryCtaTo}
              className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-6 py-3.5 text-sm sm:text-base font-semibold text-white"
            >
              {user
                ? user.role === "student"
                  ? "Open Student Portal"
                  : "Go to Dashboard"
                : "Get Started Free"}
              <ArrowRight className="h-4 w-4" />
            </Link>
            <Link
              to={secondaryCtaTo}
              className="inline-flex items-center gap-2 rounded-xl border border-slate-300/90 bg-white/90 px-6 py-3.5 text-sm sm:text-base font-semibold text-slate-800 shadow-xs transition hover:border-blue-400 hover:bg-white dark:border-slate-700 dark:bg-slate-900/80 dark:text-slate-100 dark:hover:bg-slate-800"
            >
              {user?.role === "student" ? "Join a Classroom" : "Create a Course"}
            </Link>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-x-5 gap-y-2 pt-2 text-xs font-medium text-slate-500 lg:justify-start dark:text-slate-400">
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
              NEP 2020 &amp; OBE Ready
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
              Grounded in Your Materials
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-600 dark:text-emerald-400" />
              PDF &amp; DOCX Export
            </span>
          </div>
        </div>

        {/* Interactive Workspace Preview */}
        <div className="lg:col-span-6">
          <div className="rounded-2xl border border-blue-900/15 bg-white p-4 sm:p-5 shadow-xl dark:border-blue-400/20 dark:bg-slate-900">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 pb-3 dark:border-slate-800">
              <div className="flex items-center gap-2">
                <span className="flex gap-1.5">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
                </span>
                <span className="ml-1 font-mono text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  curriculumforge.app/studio
                </span>
              </div>
              <div className="flex rounded-lg bg-slate-100 p-0.5 dark:bg-slate-800">
                {PREVIEW_TABS.map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setPreviewTab(t.id)}
                    className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition ${
                      previewTab === t.id
                        ? "bg-white text-blue-900 shadow-xs dark:bg-slate-700 dark:text-white"
                        : "text-slate-500 hover:text-slate-800 dark:text-slate-400 dark:hover:text-slate-200"
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
              </div>
            </div>

            {previewTab === "curriculum" && (
              <div className="mt-4 space-y-3.5 text-left">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="rounded-md bg-blue-50 px-2 py-0.5 font-mono text-[11px] font-semibold text-blue-800 dark:bg-blue-950 dark:text-blue-200">
                        CS301 · v3
                      </span>
                      <span className="rounded-md bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        Validated · 98% Alignment
                      </span>
                    </div>
                    <h2 className="mt-1.5 text-base font-bold text-slate-900 dark:text-white">
                      Distributed Systems &amp; Cloud Architecture
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      16 Weeks · 4 Hrs/Wk (64 Total Hrs) · NEP 2020 Honours Track
                    </p>
                  </div>
                  <div className="flex gap-1.5">
                    <span className="rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-medium dark:border-slate-700">
                      PDF
                    </span>
                    <span className="rounded-lg border border-slate-200 px-2 py-1 text-[11px] font-medium dark:border-slate-700">
                      DOCX
                    </span>
                  </div>
                </div>

                <div className="grid gap-2 sm:grid-cols-2">
                  {[
                    { unit: "Unit I", title: "Consensus, Clocks & State", co: "CO1 · Apply (L3)", weeks: "Wks 1–4" },
                    { unit: "Unit II", title: "Replication & Partitioning", co: "CO2 · Analyze (L4)", weeks: "Wks 5–8" },
                    { unit: "Unit III", title: "Fault-Tolerant Microservices", co: "CO3 · Evaluate (L5)", weeks: "Wks 9–12" },
                    { unit: "Unit IV", title: "Observability & Kubernetes Ops", co: "CO4 · Create (L6)", weeks: "Wks 13–16" },
                  ].map((u) => (
                    <div
                      key={u.unit}
                      className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 dark:border-slate-800 dark:bg-slate-800/50"
                    >
                      <div className="flex items-center justify-between text-[11px] font-semibold text-blue-800 dark:text-blue-300">
                        <span>{u.unit}</span>
                        <span className="font-mono text-slate-500 dark:text-slate-400">{u.weeks}</span>
                      </div>
                      <div className="mt-1 text-xs font-semibold text-slate-900 dark:text-slate-100">
                        {u.title}
                      </div>
                      <div className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">{u.co}</div>
                    </div>
                  ))}
                </div>

                <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-blue-200/70 bg-blue-50/70 px-3 py-2 text-xs dark:border-blue-900/50 dark:bg-blue-950/40">
                  <span className="flex items-center gap-1.5 font-medium text-blue-900 dark:text-blue-200">
                    <Database className="h-3.5 w-3.5" />
                    Aligned with uploaded syllabus &amp; textbook references
                  </span>
                  <span className="font-mono text-[11px] font-semibold text-emerald-700 dark:text-emerald-300">
                    Verified ✓
                  </span>
                </div>
              </div>
            )}

            {previewTab === "qbank" && (
              <div className="mt-4 space-y-3 text-left">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-800 dark:text-blue-300">
                      University Exam Blueprint
                    </div>
                    <h2 className="text-base font-bold text-slate-900 dark:text-white">
                      CS301 Model Question Paper · Units I–IV
                    </h2>
                  </div>
                  <span className="rounded-full bg-indigo-50 px-2.5 py-1 font-mono text-[11px] font-semibold text-blue-900 dark:bg-blue-950 dark:text-blue-200">
                    Part A · Part B · MCQ
                  </span>
                </div>
                <div className="space-y-2">
                  {[
                    {
                      part: "Part A · 2M",
                      q: "Contrast Raft leader election timeouts with Paxos prepare/promise phases.",
                      meta: "Unit I · CO1 · L4",
                    },
                    {
                      part: "Part B · 10M",
                      q: "Architect a multi-region consistent hashing ring handling node churn and hot partitions.",
                      meta: "Unit II · CO2 · L6",
                    },
                    {
                      part: "Answer Key",
                      q: "Structured rubric & step-by-step evaluation points generated per unit.",
                      meta: "Exportable PDF/DOCX",
                    },
                  ].map((item) => (
                    <div
                      key={item.part}
                      className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 dark:border-slate-800 dark:bg-slate-800/50"
                    >
                      <div className="flex items-center justify-between text-[11px] font-semibold">
                        <span className="text-rose-800 dark:text-rose-300">{item.part}</span>
                        <span className="font-mono text-slate-500 dark:text-slate-400">{item.meta}</span>
                      </div>
                      <p className="mt-1 text-xs text-slate-800 dark:text-slate-200">{item.q}</p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {previewTab === "classroom" && (
              <div className="mt-4 space-y-3 text-left">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-blue-800 dark:text-blue-300">
                      Student Study Hub
                    </div>
                    <h2 className="text-base font-bold text-slate-900 dark:text-white">
                      B.Tech CSE · Section A Classroom
                    </h2>
                  </div>
                  <span className="rounded-full bg-emerald-50 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                    AI Study Tutor Active
                  </span>
                </div>
                <div className="rounded-xl border border-slate-200/80 bg-slate-50/80 p-3 space-y-2 dark:border-slate-800 dark:bg-slate-800/50">
                  <div className="flex items-center gap-2 text-xs font-semibold text-blue-900 dark:text-blue-200">
                    <Bot className="h-4 w-4" />
                    <span>Student: &ldquo;Give a simple definition of Lamport Clocks from Unit 1 slides.&rdquo;</span>
                  </div>
                  <p className="text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                    A Lamport logical clock is a monotonically increasing software counter shared across
                    distributed nodes to establish a partial happened-before ordering of events without
                    relying on synchronized physical clocks.
                  </p>
                  <div className="text-[11px] font-mono text-slate-500 dark:text-slate-400">
                    Source: Distributed_Systems_Unit1_Notes.pdf · Lecture 3
                  </div>
                </div>
                <div className="flex items-center justify-between text-xs text-slate-600 dark:text-slate-400 px-1">
                  <span>3 Shared Courses · 4 Lecture Files · 2 Question Banks</span>
                  <span className="font-semibold text-blue-700 dark:text-blue-300">Invite Link Ready</span>
                </div>
              </div>
            )}
          </div>
        </div>
      </section>

      {/* Metrics Bar */}
      <section className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { value: "< 45s", label: "Average 16-week syllabus creation" },
          { value: "Complete", label: "Outcomes, units, schedule & assessments" },
          { value: "Source-Cited", label: "Built from your textbooks & references" },
          { value: "2 Portals", label: "Educator studio & student classrooms" },
        ].map((stat) => (
          <div
            key={stat.label}
            className="rounded-2xl border border-slate-200/80 bg-white p-5 text-center sm:text-left dark:border-slate-800 dark:bg-slate-900"
          >
            <div className="font-display text-2xl font-extrabold tracking-tight bg-gradient-to-r from-blue-700 via-blue-900 to-rose-800 bg-clip-text text-transparent dark:from-blue-300 dark:via-blue-200 dark:to-rose-300">
              {stat.value}
            </div>
            <div className="mt-1 text-xs font-medium text-slate-600 dark:text-slate-400">
              {stat.label}
            </div>
          </div>
        ))}
      </section>

      {/* Workflow Section */}
      <section id="workflow" className="scroll-mt-20 space-y-8">
        <div className="mx-auto max-w-2xl text-center space-y-2">
          <div className="text-xs font-bold uppercase tracking-widest text-blue-700 dark:text-blue-300">
            How It Works
          </div>
          <h2 className="font-display text-2xl font-bold sm:text-3xl">
            From requirements to classroom delivery in three steps
          </h2>
          <p className="text-sm text-slate-600 dark:text-slate-400">
            Designed so faculty stay in full control of scope, outcomes, and academic rigor.
          </p>
        </div>

        <div className="grid gap-6 md:grid-cols-3">
          {[
            {
              step: "01",
              title: "Capture Brief & Syllabus",
              desc: "Enter course level, weeks, hours/week, accreditation frame, or upload an existing syllabus PDF/DOCX. Smart suggestions organize your inputs and let you lock key requirements.",
              icon: BookOpen,
            },
            {
              step: "02",
              title: "AI Curriculum Drafting",
              desc: "Builds complete outcomes, unit breakdowns, weekly pacing, projects, and reading lists tailored to your uploaded textbooks and reference materials.",
              icon: Zap,
            },
            {
              step: "03",
              title: "Edit, Assess & Share",
              desc: "Regenerate individual units with instructions, generate Part A/B question banks, export PDF/DOCX, or publish directly to your Student Classroom.",
              icon: GraduationCap,
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.step}
                className="relative rounded-2xl border border-slate-200/90 bg-white p-6 dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-center justify-between">
                  <span className="icon-badge-glass h-10 w-10">
                    <Icon className="h-5 w-5" />
                  </span>
                  <span className="font-mono text-xs font-bold text-slate-400 dark:text-slate-500">
                    STEP {item.step}
                  </span>
                </div>
                <h3 className="mt-4 text-lg font-bold">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                  {item.desc}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Bento Features Section */}
      <section id="features" className="scroll-mt-20 space-y-8">
        <div className="mx-auto max-w-2xl text-center space-y-2">
          <div className="text-xs font-bold uppercase tracking-widest text-rose-800 dark:text-rose-300">
            Platform Capabilities
          </div>
          <h2 className="font-display text-2xl font-bold sm:text-3xl">
            Everything academic teams need in one unified workspace
          </h2>
        </div>

        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[
            {
              icon: Layers,
              title: "Balanced & Outcome-Aligned",
              desc: "Automatically verifies week counts, teaching hours, and outcome-to-assessment alignment across every unit.",
            },
            {
              icon: GitBranch,
              title: "Inline Editing & History",
              desc: "Edit any field inline or refine a single unit with custom prompts—every update saves a restorable version.",
            },
            {
              icon: Database,
              title: "Smart Reference Library",
              desc: "Upload textbooks, AICTE/NEP PDFs, and guidelines with license tracking and instant semantic & web search.",
            },
            {
              icon: FileQuestion,
              title: "Exam Question Bank Studio",
              desc: "Create unit-wise MCQs, Part A (2M), and Part B (10M) questions with answer keys and exam paper exports.",
            },
            {
              icon: Users,
              title: "Classrooms & AI Study Tutor",
              desc: "Invite students via link to shared syllabi, notes, question banks, and a dedicated 24/7 course study tutor.",
            },
            {
              icon: FileDown,
              title: "Instant Export & Sharing",
              desc: "Download formatted PDF and DOCX documents in one click or share revocable, expiring read-only links.",
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="group rounded-2xl border border-slate-200/90 bg-white p-6 transition hover:-translate-y-0.5 hover:border-blue-300 dark:border-slate-800 dark:bg-slate-900 dark:hover:border-blue-700"
              >
                <span className="icon-badge-glass h-10 w-10">
                  <Icon className="h-5 w-5" />
                </span>
                <h3 className="mt-4 text-lg font-bold">{item.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                  {item.desc}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Educator & Student Showcase */}
      <section id="roles" className="scroll-mt-20 grid gap-6 lg:grid-cols-2">
        <div className="rounded-2xl border border-blue-900/15 bg-white p-7 space-y-4 dark:border-blue-400/20 dark:bg-slate-900">
          <div className="inline-flex items-center gap-2 rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-800 dark:bg-blue-950 dark:text-blue-200">
            <ShieldCheck className="h-3.5 w-3.5" />
            For Educators &amp; Department Heads
          </div>
          <h3 className="font-display text-2xl font-bold">Full Authoring Studio</h3>
          <ul className="space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
            <li className="flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
              <span>Smart course planner with field locking and instant section-level refinement.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
              <span>Built-in AI Teaching Assistant across desktop &amp; mobile for fast pedagogical checks.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 text-blue-600 shrink-0 mt-0.5" />
              <span>Manage multiple classrooms, shared notes, courses, and saved question banks.</span>
            </li>
          </ul>
          <div className="pt-2">
            <Link
              to={user && user.role !== "student" ? "/courses/new" : "/auth"}
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-700 hover:underline dark:text-blue-300"
            >
              Launch Educator Workspace <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>

        <div className="rounded-2xl border border-rose-900/15 bg-white p-7 space-y-4 dark:border-rose-400/20 dark:bg-slate-900">
          <div className="inline-flex items-center gap-2 rounded-full bg-rose-50 px-3 py-1 text-xs font-semibold text-rose-800 dark:bg-rose-950/60 dark:text-rose-200">
            <GraduationCap className="h-3.5 w-3.5" />
            For Students &amp; Cohorts
          </div>
          <h3 className="font-display text-2xl font-bold">Focused Classroom Portal</h3>
          <ul className="space-y-2.5 text-sm text-slate-600 dark:text-slate-300">
            <li className="flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 text-rose-700 dark:text-rose-400 shrink-0 mt-0.5" />
              <span>Join classrooms with one invite link or code and view every enrolled subject cleanly.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 text-rose-700 dark:text-rose-400 shrink-0 mt-0.5" />
              <span>Access educator-curated syllabi, lecture handouts, and downloadable exam banks.</span>
            </li>
            <li className="flex items-start gap-2">
              <CheckCircle2 className="h-4 w-4 text-rose-700 dark:text-rose-400 shrink-0 mt-0.5" />
              <span>Ask the AI Study Tutor questions answered directly from classroom materials with clear examples.</span>
            </li>
          </ul>
          <div className="pt-2">
            <Link
              to={user?.role === "student" ? "/student" : "/auth"}
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-rose-800 hover:underline dark:text-rose-300"
            >
              Open Student Portal <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </section>

      {/* Bottom CTA */}
      <section className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-blue-700 via-blue-950 to-rose-950 p-8 sm:p-12 text-white shadow-xl">
        <div className="relative z-10 flex flex-col items-start justify-between gap-6 md:flex-row md:items-center">
          <div className="max-w-xl space-y-2">
            <h2 className="font-display text-2xl font-bold sm:text-3xl">
              Ready to architect your next course?
            </h2>
            <p className="text-sm sm:text-base text-blue-100/90">
              Start free with manual or Google sign-in and generate your first outcome-aligned
              curriculum in seconds.
            </p>
          </div>
          <Link
            to={primaryCtaTo}
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-white px-6 py-3.5 text-sm font-bold text-blue-950 shadow-md transition hover:bg-blue-50"
          >
            {user ? "Open Workspace" : "Start Designing Free"}
            <ArrowRight className="h-4 w-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
