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
  Sun,
  X,
} from "lucide-react";
import { useAuth } from "../features/auth/AuthContext";
import { EducatorMobileAssistant } from "./EducatorMobileAssistant";

export function ProtectedRoute({ children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center">
        <div className="h-8 w-8 animate-spin rounded-full border-4 border-indigo-600 border-t-transparent" />
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/auth" state={{ from: location }} replace />;
  }
  return <>{children}</>;
}

export function AppLayout({ children }) {
  const { user, logout, darkMode, toggleDarkMode } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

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
      ? [{ to: "/student", label: "Classrooms", fullLabel: "Student Classrooms", icon: GraduationCap, iconClass: "text-blue-900 dark:text-blue-200" }]
      : [
          { to: "/dashboard", label: "Dashboard", fullLabel: "Dashboard", icon: LayoutDashboard, iconClass: "text-blue-700 dark:text-blue-300" },
          { to: "/courses/new", label: "New", fullLabel: "New Course", icon: PlusCircle, iconClass: "text-blue-800 dark:text-blue-300" },
          { to: "/library", label: "Library", fullLabel: "Library", icon: Library, iconClass: "text-rose-800 dark:text-rose-300" },
          { to: "/question-bank", label: "Q-Bank", fullLabel: "Question Bank", icon: FileQuestion, iconClass: "text-blue-700 dark:text-blue-300" },
          { to: "/classroom", label: "Classroom", fullLabel: "Classroom", icon: GraduationCap, iconClass: "text-blue-900 dark:text-blue-200" },
        ];

  const navLinkClass = (path) =>
    `inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition ${
      location.pathname === path
        ? "bg-gradient-to-r from-blue-600/15 via-blue-900/15 to-rose-900/15 text-blue-950 border border-rose-900/20 dark:from-blue-500/25 dark:to-rose-800/25 dark:text-blue-100 dark:border-blue-400/25"
        : "text-slate-700 hover:bg-blue-900/5 dark:text-blue-100/80 dark:hover:bg-blue-900/30"
    }`;

  return (
    <div className="min-h-screen flex flex-col text-slate-900 dark:text-blue-50">
      <header className="sticky top-0 z-30 border-b border-blue-900/15 bg-white/70 backdrop-blur-md dark:border-blue-300/15 dark:bg-[#13244c]/75">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-6">
            <Link
              to={user ? (user.role === "student" ? "/student" : "/dashboard") : "/"}
              className="flex items-center gap-2 font-semibold text-base sm:text-lg min-w-0"
            >
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-blue-600 via-blue-900 to-rose-900 text-white shadow-sm">
                <BookOpen className="h-4 w-4" />
              </span>
              <span className="truncate bg-gradient-to-r from-blue-950 via-blue-800 to-rose-900 bg-clip-text text-transparent dark:from-blue-100 dark:via-blue-300 dark:to-rose-300">
                CurriculumForge
              </span>
            </Link>

            {user && (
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
            )}
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={toggleDarkMode}
              aria-label={darkMode ? "Switch to light theme" : "Switch to dark theme"}
              className="rounded-lg border border-blue-900/15 bg-white/60 p-2 text-blue-900 shadow-xs transition hover:bg-blue-50/80 dark:border-blue-300/15 dark:bg-blue-950/50 dark:text-amber-300 dark:hover:bg-blue-900/60"
            >
              {darkMode ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>

            {user ? (
              <div className="flex items-center gap-2 sm:gap-3">
                <span className="hidden sm:inline text-sm text-slate-600 dark:text-slate-300">
                  {user.name}
                </span>
                <button
                  type="button"
                  onClick={handleLogout}
                  className="hidden md:inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
                >
                  <LogOut className="h-4 w-4" />
                  <span>Sign out</span>
                </button>
                <button
                  type="button"
                  onClick={() => setMobileMenuOpen((v) => !v)}
                  aria-label={mobileMenuOpen ? "Close navigation menu" : "Open navigation menu"}
                  aria-expanded={mobileMenuOpen}
                  className="md:hidden inline-flex items-center justify-center rounded-lg border border-blue-900/15 bg-white/70 p-2 text-slate-700 hover:bg-slate-100 dark:border-blue-300/15 dark:bg-blue-950/50 dark:text-blue-100"
                >
                  {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
                </button>
              </div>
            ) : (
              <Link
                to="/auth"
                className="rounded-lg bg-indigo-600 px-3.5 py-2 text-sm font-medium text-white hover:bg-indigo-700"
              >
                Sign in
              </Link>
            )}
          </div>
        </div>

        {/* Mobile Dropdown Menu */}
        {user && mobileMenuOpen && (
          <div className="md:hidden border-t border-blue-900/10 bg-white/95 px-4 py-3 space-y-2 backdrop-blur-md dark:border-blue-300/10 dark:bg-[#13244c]/95">
            <div className="flex items-center justify-between px-2 pb-2 border-b border-slate-200/70 dark:border-slate-800">
              <div className="min-w-0">
                <div className="text-sm font-semibold truncate">{user.name}</div>
                <div className="text-[11px] uppercase tracking-wider text-slate-500 dark:text-slate-400">
                  {user.role === "student" ? "Student" : "Educator"}
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 dark:border-slate-700 dark:text-slate-200 dark:hover:bg-slate-800"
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
        className={`flex-1 mx-auto w-full max-w-7xl px-3.5 py-5 sm:px-6 sm:py-6 lg:px-8 ${
          user ? "pb-24 md:pb-6" : ""
        }`}
      >
        {children}
      </main>

      {/* Mobile Bottom Navigation Bar */}
      {user && (
        <nav
          aria-label="Mobile bottom navigation"
          className="md:hidden fixed bottom-0 inset-x-0 z-30 border-t border-blue-900/15 bg-white/90 backdrop-blur-md px-1 py-1.5 dark:border-blue-300/15 dark:bg-[#13244c]/95"
        >
          <div className="flex items-center justify-around gap-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = location.pathname === item.to;
              return (
                <Link
                  key={item.to}
                  to={item.to}
                  className={`flex flex-1 flex-col items-center justify-center gap-0.5 rounded-lg py-1.5 text-[11px] font-medium transition ${
                    active
                      ? "bg-indigo-50 text-indigo-700 dark:bg-blue-900/50 dark:text-blue-200"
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
