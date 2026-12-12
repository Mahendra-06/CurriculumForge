import { useEffect, useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";
import {
  BookOpen,
  FileQuestion,
  GraduationCap,
  LayoutDashboard,
  Library,
  LogOut,
  Menu,
  Moon,
  PlusCircle,
  Sparkles,
  Sun,
  X,
} from "lucide-react";
import { useAuth } from "../features/auth/AuthContext";
import { EducatorMobileAssistant } from "./EducatorMobileAssistant";

export function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-[60vh] flex-col items-center justify-center gap-3">
        <div className="h-9 w-9 animate-spin rounded-full border-[3px] border-blue-600 border-t-transparent" />
        <p className="text-xs font-medium text-slate-500 dark:text-slate-400">
          Restoring workspace...
        </p>
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth" state={{ from: location }} replace />;
  }
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={user.role === "student" ? "/student" : "/dashboard"} replace />;
  }
  return <>{children}</>;
}

function getInitials(name) {
  if (!name) return "U";
  const parts = String(name).trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

function AmbientBackdrop({ showBeams }) {
  return (
    <div aria-hidden="true" className="pointer-events-none fixed inset-0 -z-10 overflow-hidden">
      <div className="cf-aurora-orb cf-aurora-orb-1" />
      <div className="cf-aurora-orb cf-aurora-orb-2" />
      <div className="cf-aurora-orb cf-aurora-orb-3" />

      {showBeams && (
        <>
          <div className="cf-beam-track-x" style={{ top: "22%" }}>
            <div className="cf-beam-streak-x" style={{ animationDuration: "9s", animationDelay: "0s" }} />
          </div>
          <div className="cf-beam-track-x" style={{ top: "54%" }}>
            <div className="cf-beam-streak-x" style={{ animationDuration: "13s", animationDelay: "-4s" }} />
          </div>
          <div className="cf-beam-track-x hidden sm:block" style={{ top: "82%" }}>
            <div className="cf-beam-streak-x" style={{ animationDuration: "11s", animationDelay: "-7s" }} />
          </div>
          <div className="cf-beam-track-y hidden md:block" style={{ left: "18%" }}>
            <div className="cf-beam-streak-y" style={{ animationDuration: "12s", animationDelay: "-2s" }} />
          </div>
          <div className="cf-beam-track-y hidden md:block" style={{ left: "82%" }}>
            <div className="cf-beam-streak-y" style={{ animationDuration: "15s", animationDelay: "-8s" }} />
          </div>
        </>
      )}
    </div>
  );
}

export function AppLayout({ children }) {
  const { user, logout, darkMode, toggleDarkMode } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isLanding = location.pathname === "/";
  const isPublicBackdrop = location.pathname === "/" || location.pathname === "/auth";

  useEffect(() => {
    setMobileMenuOpen(false);
  }, [location.pathname]);

  const handleLogout = async () => {
    setMobileMenuOpen(false);
    await logout();
    navigate("/");
  };

  const navItems =
    user?.role === "student"
      ? [
          {
            to: "/student",
            label: "Classrooms",
            fullLabel: "Student Classrooms",
            icon: GraduationCap,
            iconClass: "text-blue-800 dark:text-blue-200",
          },
        ]
      : [
          {
            to: "/dashboard",
            label: "Dashboard",
            fullLabel: "Dashboard",
            icon: LayoutDashboard,
            iconClass: "text-blue-700 dark:text-blue-300",
          },
          {
            to: "/courses/new",
            label: "New",
            fullLabel: "New Course",
            icon: PlusCircle,
            iconClass: "text-blue-800 dark:text-blue-300",
          },
          {
            to: "/library",
            label: "Library",
            fullLabel: "Library",
            icon: Library,
            iconClass: "text-rose-800 dark:text-rose-300",
          },
          {
            to: "/question-bank",
            label: "Q-Bank",
            fullLabel: "Question Bank",
            icon: FileQuestion,
            iconClass: "text-blue-700 dark:text-blue-300",
          },
          {
            to: "/classroom",
            label: "Classroom",
            fullLabel: "Classroom",
            icon: GraduationCap,
            iconClass: "text-blue-900 dark:text-blue-200",
          },
        ];

  const navLinkClass = (path) => {
    const active = location.pathname === path || (path !== "/" && location.pathname.startsWith(`${path}/`));
    return `inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-sm font-medium transition ${
      active
        ? "bg-gradient-to-r from-blue-600/14 via-blue-900/14 to-rose-900/14 text-blue-950 border border-blue-900/15 shadow-xs dark:from-blue-500/25 dark:to-rose-800/25 dark:text-blue-50 dark:border-blue-400/25"
        : "text-slate-600 hover:bg-blue-900/5 hover:text-slate-900 dark:text-blue-100/75 dark:hover:bg-blue-900/30 dark:hover:text-white"
    }`;
  };

  return (
    <div className="relative min-h-screen flex flex-col text-slate-900 dark:text-blue-50">
      <AmbientBackdrop showBeams={isPublicBackdrop} />
      <header className="sticky top-0 z-30 border-b border-blue-900/10 bg-white/80 backdrop-blur-lg dark:border-blue-300/12 dark:bg-[#0d1936]/85">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-6 min-w-0">
            <Link
              to={user ? (user.role === "student" ? "/student" : "/dashboard") : "/"}
              className="group flex items-center gap-2.5 font-semibold text-base sm:text-lg min-w-0"
            >
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-blue-600 via-blue-900 to-rose-900 text-white shadow-sm ring-1 ring-white/20 transition group-hover:scale-105">
                <BookOpen className="h-4 w-4" />
              </span>
              <span className="flex flex-col min-w-0">
                <span className="font-display truncate font-bold tracking-tight bg-gradient-to-r from-blue-950 via-blue-800 to-rose-900 bg-clip-text text-transparent dark:from-white dark:via-blue-200 dark:to-rose-300">
                  CurriculumForge
                </span>
                {!user && (
                  <span className="hidden sm:block text-[10px] font-medium uppercase tracking-widest text-slate-400 dark:text-slate-400 -mt-0.5">
                    AI Curriculum Studio
                  </span>
                )}
              </span>
            </Link>

            {user ? (
              <nav aria-label="Main navigation" className="hidden md:flex items-center gap-1">
                {navItems.map((item) => {
                  const Icon = item.icon;
                  return (
                    <Link key={item.to} to={item.to} className={navLinkClass(item.to)}>
                      <Icon className={`h-4 w-4 ${item.iconClass}`} />
                      {item.fullLabel}
                    </Link>
                  );
                })}
              </nav>
            ) : (
              isLanding && (
                <nav aria-label="Public navigation" className="hidden md:flex items-center gap-1">
                  <a
                    href="#workflow"
                    className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-blue-900/5 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-blue-900/30 dark:hover:text-white"
                  >
                    Workflow
                  </a>
                  <a
                    href="#features"
                    className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-blue-900/5 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-blue-900/30 dark:hover:text-white"
                  >
                    Capabilities
                  </a>
                  <a
                    href="#roles"
                    className="rounded-lg px-3 py-1.5 text-sm font-medium text-slate-600 hover:bg-blue-900/5 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-blue-900/30 dark:hover:text-white"
                  >
                    Educators &amp; Students
                  </a>
                </nav>
              )
            )}
          </div>

          <div className="flex items-center gap-2 sm:gap-2.5 shrink-0">
            <button
              type="button"
              onClick={toggleDarkMode}
              aria-label={darkMode ? "Switch to light theme" : "Switch to dark theme"}
              className="rounded-xl border border-blue-900/12 bg-white/80 p-2 text-blue-900 shadow-xs transition hover:bg-blue-50 dark:border-blue-300/15 dark:bg-blue-950/60 dark:text-amber-300 dark:hover:bg-blue-900/60"
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {user ? (
              <div className="flex items-center gap-2 sm:gap-2.5">
                <div className="hidden sm:flex items-center gap-2 rounded-xl border border-slate-200/80 bg-white/70 py-1 pl-1.5 pr-2.5 dark:border-slate-700/70 dark:bg-slate-900/60">
                  <span className="flex h-6 w-6 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-rose-800 text-[11px] font-bold text-white">
                    {getInitials(user.name)}
                  </span>
                  <div className="flex items-center gap-1.5">
                    <span className="max-w-[120px] truncate text-xs font-semibold text-slate-700 dark:text-slate-200">
                      {user.name}
                    </span>
                    <span className="rounded-md bg-blue-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-blue-800 dark:bg-blue-950 dark:text-blue-300">
                      {user.role === "student" ? "Student" : "Educator"}
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="hidden md:inline-flex items-center gap-1.5 rounded-xl border border-slate-200/90 bg-white/80 px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 dark:border-slate-700 dark:bg-slate-900/60 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <LogOut className="h-3.5 w-3.5" />
                  <span>Sign out</span>
                </button>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen((v) => !v)}
                  aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
                  aria-expanded={mobileMenuOpen}
                  className="md:hidden inline-flex items-center justify-center rounded-xl border border-blue-900/15 bg-white/80 p-2 text-slate-700 hover:bg-slate-100 dark:border-blue-300/15 dark:bg-blue-950/60 dark:text-blue-100"
                >
                  {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  to="/auth"
                  className="rounded-xl bg-indigo-600 px-3.5 py-2 text-xs sm:text-sm font-semibold text-white"
                >
                  Sign in
                </Link>
              </div>
            )}
          </div>
        </div>

        {/* Mobile Dropdown Menu */}
        {user && mobileMenuOpen && (
          <div className="md:hidden border-t border-blue-900/10 bg-white/95 px-4 py-3 space-y-2 backdrop-blur-md dark:border-blue-300/10 dark:bg-[#0d1936]/95">
            <div className="flex items-center justify-between px-2 pb-2.5 border-b border-slate-200/70 dark:border-slate-800">
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 to-rose-800 text-xs font-bold text-white">
                  {getInitials(user.name)}
                </span>
                <div className="min-w-0">
                  <div className="text-sm font-semibold truncate">{user.name}</div>
                  <div className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                    {user.role === "student" ? "Student" : "Educator"}
                  </div>
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign out
              </button>
            </div>
            <nav aria-label="Mobile navigation" className="grid gap-1">
              {navItems.map((item) => {
                const Icon = item.icon;
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileMenuOpen(false)}
                    className={`${navLinkClass(item.to)} w-full justify-start py-2.5`}
                  >
                    <Icon className={`h-4 w-4 ${item.iconClass}`} />
                    {item.fullLabel}
                  </Link>
                );
              })}
            </nav>
          </div>
        )}
      </header>

      <main
        className={`flex-1 mx-auto w-full max-w-7xl px-3.5 py-5 sm:px-6 sm:py-7 lg:px-8 ${
          user ? "pb-24 md:pb-8" : "pb-10"
        }`}
      >
        {children}
      </main>

      <footer className="hidden md:block border-t border-blue-900/10 bg-white/50 backdrop-blur-sm dark:border-blue-300/10 dark:bg-[#0b1630]/70">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-6 py-5 text-xs text-slate-500 dark:text-slate-400 lg:px-8">
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 items-center justify-center rounded-md bg-gradient-to-br from-blue-600 to-rose-800 text-white">
              <Sparkles className="h-3.5 w-3.5" />
            </span>
            <span className="font-semibold text-slate-700 dark:text-slate-200">CurriculumForge</span>
            <span>· Outcome-Aligned AI Curriculum &amp; Classroom Studio</span>
          </div>
          <div className="flex items-center gap-4">
            <Link to={user ? "/dashboard" : "/auth"} className="hover:text-slate-900 dark:hover:text-white">
              Educator Studio
            </Link>
            <Link to={user?.role === "student" ? "/student" : "/auth"} className="hover:text-slate-900 dark:hover:text-white">
              Student Portal
            </Link>
            <span className="text-[11px] opacity-80">NEP 2020 &amp; OBE Ready · Educator &amp; Student Workspace</span>
          </div>
        </div>
      </footer>

      {/* Mobile Bottom Navigation Bar */}
      {user && (
        <nav
          aria-label="Mobile bottom navigation"
          className="md:hidden fixed bottom-0 inset-x-0 z-30 border-t border-blue-900/15 bg-white/92 backdrop-blur-lg px-1 py-1.5 shadow-[0_-6px_20px_rgba(15,23,42,0.06)] dark:border-blue-300/15 dark:bg-[#0d1936]/95"
        >
          <div className="flex items-center justify-around gap-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active =
                location.pathname === item.to ||
                (item.to !== "/" && location.pathname.startsWith(`${item.to}/`));
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`relative flex flex-1 flex-col items-center justify-center gap-0.5 rounded-xl py-1.5 text-[11px] font-medium transition ${
                    active
                      ? "bg-blue-50 text-blue-800 font-semibold dark:bg-blue-900/50 dark:text-blue-200"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-300"
                  }`}
                >
                  <Icon className={`h-4 w-4 ${active ? "" : item.iconClass}`} />
                  <span className="truncate max-w-[68px]">{item.label}</span>
                </Link>
              );
            })}
          </div>
        </nav>
      )}

      {user && user.role !== "student" && <EducatorMobileAssistant />}
    </div>
  );
}
