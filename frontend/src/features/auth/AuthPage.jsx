import { useEffect, useRef, useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ApiError } from "../../api/client";
import { useAuth, warmUpBackend } from "./AuthContext";
import { useToast } from "../../components/ToastContext";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

const registerSchema = loginSchema.extend({
  name: z.string().min(2, "Name must be at least 2 characters"),
  password: z.string().min(8, "Password must be at least 8 characters"),
});

export function AuthPage() {
  const [mode, setMode] = useState("login");
  const [accountRole, setAccountRole] = useState("educator");
  const [serverError, setServerError] = useState(null);
  const [googleSubmitting, setGoogleSubmitting] = useState(false);
  const [slowNotice, setSlowNotice] = useState(false);
  const googleBtnRef = useRef(null);
  const googleInitializedRef = useRef(false);
  const googleClientId = import.meta.env.VITE_GOOGLE_CLIENT_ID || "";
  const { login, register: registerUser, loginWithGoogle } = useAuth();
  const { showToast } = useToast();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const nextPath = searchParams.get("next");

  const modeRef = useRef(mode);
  const roleRef = useRef(accountRole);
  const nextPathRef = useRef(nextPath);
  const authHandlersRef = useRef({ loginWithGoogle, navigate, showToast });
  modeRef.current = mode;
  roleRef.current = accountRole;
  nextPathRef.current = nextPath;
  authHandlersRef.current = { loginWithGoogle, navigate, showToast };

  useEffect(() => {
    warmUpBackend();
  }, []);

  useEffect(() => {
    if (!googleClientId || !googleBtnRef.current || googleInitializedRef.current) return;

    const initGoogle = () => {
      if (!window.google?.accounts?.id || !googleBtnRef.current || googleInitializedRef.current) return;
      googleInitializedRef.current = true;
      window.google.accounts.id.initialize({
        client_id: googleClientId,
        callback: async (response) => {
          setServerError(null);
          setGoogleSubmitting(true);
          try {
            const { loginWithGoogle: doGoogleLogin, navigate: go, showToast: toast } = authHandlersRef.current;
            const u = await doGoogleLogin(response.credential, modeRef.current, roleRef.current);
            toast("Signed in with Google!", "success");
            go(nextPathRef.current || (u?.role === "student" ? "/student" : "/dashboard"));
          } catch (err) {
            setServerError(err instanceof ApiError ? err.message : "Google sign-in failed");
          } finally {
            setGoogleSubmitting(false);
          }
        },
      });
      googleBtnRef.current.innerHTML = "";
      window.google.accounts.id.renderButton(googleBtnRef.current, {
        theme: "outline",
        size: "large",
        width: 360,
        text: "continue_with",
      });
    };

    if (window.google?.accounts?.id) {
      initGoogle();
      return;
    }

    const existingScript = document.querySelector('script[src="https://accounts.google.com/gsi/client"]');
    if (existingScript) {
      existingScript.addEventListener("load", initGoogle);
      return () => existingScript.removeEventListener("load", initGoogle);
    }

    const script = document.createElement("script");
    script.src = "https://accounts.google.com/gsi/client";
    script.async = true;
    script.defer = true;
    script.onload = initGoogle;
    document.body.appendChild(script);
  }, [googleClientId]);

  const loginForm = useForm({ resolver: zodResolver(loginSchema) });
  const registerForm = useForm({ resolver: zodResolver(registerSchema) });
  const isAuthBusy =
    googleSubmitting || loginForm.formState.isSubmitting || registerForm.formState.isSubmitting;

  useEffect(() => {
    if (!isAuthBusy) {
      setSlowNotice(false);
      return;
    }
    const timer = setTimeout(() => setSlowNotice(true), 2500);
    return () => clearTimeout(timer);
  }, [isAuthBusy]);

  const onLogin = async (values) => {
    setServerError(null);
    try {
      const u = await login(values.email, values.password);
      showToast("Welcome back!", "success");
      navigate(nextPath || (u?.role === "student" ? "/student" : "/dashboard"));
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Unable to sign in");
    }
  };

  const onRegister = async (values) => {
    setServerError(null);
    try {
      const u = await registerUser(values.name, values.email, values.password, accountRole);
      showToast("Account created successfully!", "success");
      navigate(nextPath || (u?.role === "student" ? "/student" : "/dashboard"));
    } catch (err) {
      setServerError(err instanceof ApiError ? err.message : "Unable to register");
    }
  };

  return (
    <div className="mx-auto max-w-md py-10">
      <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-sm sm:p-8 dark:border-slate-800 dark:bg-slate-900">
        <div className="mb-3 flex items-center justify-center gap-2 text-xs">
          <span className="font-medium text-slate-500">I am a:</span>
          {[
            { id: "educator", label: "Educator" },
            { id: "student", label: "Student" },
          ].map((r) => (
            <button
              key={r.id}
              type="button"
              onClick={() => {
                setAccountRole(r.id);
                setServerError(null);
              }}
              className={`rounded-full px-3 py-1 font-semibold border transition ${
                accountRole === r.id
                  ? "border-indigo-600 bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-blue-200"
                  : "border-slate-200 text-slate-600 dark:border-slate-700 dark:text-slate-300"
              }`}
            >
              {r.label}
            </button>
          ))}
        </div>
        <div className="flex rounded-xl bg-slate-100 p-1 dark:bg-slate-800">
          <button
            type="button"
            onClick={() => {
              setMode("login");
              setServerError(null);
            }}
            className={`flex-1 rounded-lg py-2 text-sm font-medium transition ${
              mode === "login"
                ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                : "text-slate-600 dark:text-slate-300"
            }`}
          >
            Sign in
          </button>
          <button
            type="button"
            onClick={() => {
              setMode("register");
              setServerError(null);
            }}
            className={`flex-1 rounded-lg py-2 text-sm font-medium transition ${
              mode === "register"
                ? "bg-white text-slate-900 shadow-sm dark:bg-slate-700 dark:text-white"
                : "text-slate-600 dark:text-slate-300"
            }`}
          >
            Create account
          </button>
        </div>

        {serverError && (
          <div
            role="alert"
            className="mt-4 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-sm text-rose-800 dark:border-rose-800 dark:bg-rose-950/60 dark:text-rose-200"
          >
            {serverError}
          </div>
        )}

        {mode === "login" ? (
          <form onSubmit={loginForm.handleSubmit(onLogin)} className="mt-6 space-y-4">
            <div>
              <label htmlFor="login-email" className="block text-sm font-medium">
                Email
              </label>
              <input
                id="login-email"
                type="email"
                autoComplete="email"
                {...loginForm.register("email")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
              />
              {loginForm.formState.errors.email && (
                <p className="mt-1 text-xs text-rose-600">{loginForm.formState.errors.email.message}</p>
              )}
            </div>
            <div>
              <label htmlFor="login-password" className="block text-sm font-medium">
                Password
              </label>
              <input
                id="login-password"
                type="password"
                autoComplete="current-password"
                {...loginForm.register("password")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
              />
              {loginForm.formState.errors.password && (
                <p className="mt-1 text-xs text-rose-600">{loginForm.formState.errors.password.message}</p>
              )}
            </div>
            <button
              type="submit"
              disabled={loginForm.formState.isSubmitting}
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {loginForm.formState.isSubmitting ? "Signing in..." : "Sign in"}
            </button>
          </form>
        ) : (
          <form onSubmit={registerForm.handleSubmit(onRegister)} className="mt-6 space-y-4">
            <div>
              <label htmlFor="reg-name" className="block text-sm font-medium">
                Full name
              </label>
              <input
                id="reg-name"
                type="text"
                autoComplete="name"
                {...registerForm.register("name")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
              />
              {registerForm.formState.errors.name && (
                <p className="mt-1 text-xs text-rose-600">{registerForm.formState.errors.name.message}</p>
              )}
            </div>
            <div>
              <label htmlFor="reg-email" className="block text-sm font-medium">
                Email
              </label>
              <input
                id="reg-email"
                type="email"
                autoComplete="email"
                {...registerForm.register("email")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
              />
              {registerForm.formState.errors.email && (
                <p className="mt-1 text-xs text-rose-600">{registerForm.formState.errors.email.message}</p>
              )}
            </div>
            <div>
              <label htmlFor="reg-password" className="block text-sm font-medium">
                Password (min 8 chars)
              </label>
              <input
                id="reg-password"
                type="password"
                autoComplete="new-password"
                {...registerForm.register("password")}
                className="mt-1 w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none dark:border-slate-700 dark:bg-slate-950"
              />
              {registerForm.formState.errors.password && (
                <p className="mt-1 text-xs text-rose-600">{registerForm.formState.errors.password.message}</p>
              )}
            </div>
            <button
              type="submit"
              disabled={registerForm.formState.isSubmitting}
              className="w-full rounded-lg bg-indigo-600 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-60"
            >
              {registerForm.formState.isSubmitting ? "Creating account..." : "Create account"}
            </button>
          </form>
        )}

        <div className="mt-6">
          <div className="relative flex items-center justify-center">
            <div className="w-full border-t border-slate-200 dark:border-slate-800" />
            <span className="bg-white px-3 text-xs text-slate-400 dark:bg-slate-900">or</span>
            <div className="w-full border-t border-slate-200 dark:border-slate-800" />
          </div>

          <div className="mt-4 flex flex-col items-center">
            {googleClientId ? (
              <div className="relative w-full flex flex-col items-center">
                <div
                  ref={googleBtnRef}
                  className={`w-full flex justify-center ${googleSubmitting ? "pointer-events-none opacity-60" : ""}`}
                />
                {googleSubmitting && (
                  <p className="mt-2 text-xs font-medium text-indigo-600 dark:text-indigo-300">
                    Signing in with Google...
                  </p>
                )}
              </div>
            ) : (
              <button
                type="button"
                onClick={() =>
                  setServerError(
                    "Set VITE_GOOGLE_CLIENT_ID in frontend/.env and GOOGLE_CLIENT_ID in .env to enable Google Sign-In."
                  )
                }
                className="inline-flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white py-2.5 text-sm font-medium text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-950 dark:text-slate-200 dark:hover:bg-slate-800"
              >
                <svg className="h-4 w-4" viewBox="0 0 24 24" aria-hidden="true">
                  <path
                    fill="#4285F4"
                    d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17z"
                  />
                  <path
                    fill="#34A853"
                    d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24z"
                  />
                  <path
                    fill="#FBBC05"
                    d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14z"
                  />
                  <path
                    fill="#EA4335"
                    d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96z"
                  />
                </svg>
                Continue with Google
              </button>
            )}
          </div>
          {slowNotice && (
            <p className="mt-3 text-center text-xs text-slate-500 dark:text-slate-400">
              Waking up the backend server — first request after idle may take a few seconds...
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
