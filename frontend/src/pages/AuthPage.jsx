import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Activity } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { errorMessage } from "../services/api";
import { Button, ErrorBanner } from "../components/UI";

export default function AuthPage({ mode }) {
  const isLogin = mode === "login";
  const { login, register } = useAuth();
  const nav = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (k) => (e) => setForm({ ...form, [k]: e.target.value });

  const submit = async (e) => {
    e.preventDefault();
    setError(""); setBusy(true);
    try {
      if (isLogin) await login(form.email, form.password);
      else await register(form.name, form.email, form.password);
      nav("/", { replace: true });
    } catch (err) { setError(errorMessage(err)); } finally { setBusy(false); }
  };

  return (
    <div className="grid min-h-full lg:grid-cols-2">
      <div className="relative hidden flex-col justify-between overflow-hidden bg-ink p-12 text-white lg:flex">
        <div className="flex items-center gap-2"><Activity className="h-7 w-7" strokeWidth={2.5} /><span className="font-serif text-3xl">Intellina</span></div>
        <div>
          <svg viewBox="0 0 400 80" className="mb-8 w-full max-w-md text-white/80" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
            <path d="M0 44h90l14-30 22 62 20-48 14 16h240" />
          </svg>
          <h2 className="max-w-md font-serif text-4xl font-medium leading-tight">A diagnosis for your studying, not just a score.</h2>
          <p className="mt-4 max-w-md text-white/70">Upload your own notes. Intellina finds the topics you are weak on, shows why, and builds a revision plan around them.</p>
        </div>
        <p className="text-sm text-white/50">Answers are grounded in your uploaded material, with file and page citations.</p>
      </div>
      <div className="flex items-center justify-center p-6">
        <form onSubmit={submit} className="w-full max-w-sm space-y-4">
          <div>
            <h1 className="text-3xl font-medium">{isLogin ? "Welcome back" : "Create your account"}</h1>
            <p className="mt-1 text-sm text-ink-mute">{isLogin ? "Log in to see your gap report." : "Start by uploading a syllabus."}</p>
          </div>
          <ErrorBanner message={error} />
          {!isLogin && <div><label className="label" htmlFor="name">Name</label><input id="name" required className="input" value={form.name} onChange={set("name")} autoComplete="name" /></div>}
          <div><label className="label" htmlFor="email">Email</label><input id="email" type="email" required className="input" value={form.email} onChange={set("email")} autoComplete="email" /></div>
          <div><label className="label" htmlFor="password">Password</label><input id="password" type="password" required minLength={isLogin ? 1 : 6} className="input" value={form.password} onChange={set("password")} autoComplete={isLogin ? "current-password" : "new-password"} />
            {!isLogin && <p className="mt-1 text-xs text-ink-mute">At least 6 characters.</p>}</div>
          <Button type="submit" className="w-full" loading={busy}>{isLogin ? "Log in" : "Create account"}</Button>
          {isLogin && <button type="button" className="w-full rounded-lg border border-dashed border-line py-2 text-sm text-ink-mute hover:bg-white"
            onClick={() => setForm({ ...form, email: "student@demo.com", password: "demo123" })}>Fill in demo account (student@demo.com)</button>}
          <p className="text-center text-sm text-ink-mute">{isLogin ? "New here? " : "Already registered? "}
            <Link className="font-semibold text-accent hover:underline" to={isLogin ? "/register" : "/login"}>{isLogin ? "Create an account" : "Log in"}</Link></p>
        </form>
      </div>
    </div>
  );
}
