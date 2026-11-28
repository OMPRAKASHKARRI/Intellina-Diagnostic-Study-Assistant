import { useEffect, useState } from "react";
import { NavLink, useLocation } from "react-router-dom";
import { Activity, BookOpen, CalendarCheck, FileText, FlaskConical, LayoutDashboard, LogOut, Menu, MessagesSquare, Settings, Stethoscope, Upload, X } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import api from "../services/api";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/upload", label: "Upload", icon: Upload },
  { to: "/library", label: "Library", icon: FileText },
  { to: "/topics", label: "Syllabus & topics", icon: BookOpen },
  { to: "/quiz", label: "Diagnostic quiz", icon: FlaskConical },
  { to: "/gap-report", label: "Gap report", icon: Stethoscope },
  { to: "/revision", label: "Revision planner", icon: CalendarCheck },
  { to: "/tutor", label: "AI tutor", icon: MessagesSquare },
  { to: "/profile", label: "Settings", icon: Settings },
];

export default function Layout({ children }) {
  const { user, logout } = useAuth();
  const [open, setOpen] = useState(false);
  const [mode, setMode] = useState(null);
  const loc = useLocation();
  useEffect(() => setOpen(false), [loc.pathname]);
  useEffect(() => { api.get("/api/health").then((r) => setMode(r.data.ai_mode)).catch(() => setMode("offline")); }, []);
  const current = NAV.find((n) => (n.end ? loc.pathname === n.to : loc.pathname.startsWith(n.to)));

  const sidebar = (
    <nav className="flex h-full w-64 flex-col bg-ink text-white" aria-label="Main">
      <div className="flex items-center gap-2 px-5 py-5">
        <Activity className="h-6 w-6 text-white" strokeWidth={2.5} />
        <span className="font-serif text-2xl tracking-tight">Intellina</span>
      </div>
      <ul className="flex-1 space-y-0.5 px-3">
        {NAV.map(({ to, label, icon: Icon, end }) => (
          <li key={to}>
            <NavLink to={to} end={end} className={({ isActive }) =>
              `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${isActive ? "bg-white/12 text-white" : "text-white/70 hover:bg-white/8 hover:text-white"}`}>
              <Icon className="h-4 w-4" />{label}
            </NavLink>
          </li>
        ))}
      </ul>
      <div className="border-t border-white/10 p-4">
        <p className="truncate text-sm font-medium">{user.name}</p>
        <p className="truncate text-xs text-white/60">{user.email}</p>
        <button onClick={logout} className="mt-3 flex items-center gap-2 text-sm text-white/70 hover:text-white"><LogOut className="h-4 w-4" />Log out</button>
      </div>
    </nav>
  );

  return (
    <div className="flex h-full">
      <aside className="hidden lg:block">{sidebar}</aside>
      {open && (
        <div className="fixed inset-0 z-30 lg:hidden">
          <div className="absolute inset-0 bg-ink/50" onClick={() => setOpen(false)} />
          <div className="relative h-full w-64">{sidebar}</div>
        </div>
      )}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-3 border-b border-line bg-white px-4 py-3 sm:px-8">
          <button className="rounded-lg p-1.5 hover:bg-paper lg:hidden" onClick={() => setOpen((o) => !o)} aria-label="Toggle navigation">
            {open ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
          <span className="text-sm font-medium text-ink-mute">{current?.label}</span>
          <div className="ml-auto flex items-center gap-3">
            {mode && (
              <span title={mode === "groq" ? "Groq is generating answers" : "No Groq key: quizzes and tutor use clearly labelled extractive demo output"}
                className={`rounded-full px-2.5 py-1 text-xs font-semibold ${mode === "groq" ? "bg-strong-tint text-strong" : "bg-medium-tint text-medium"}`}>
                {mode === "groq" ? "Groq AI" : mode === "demo" ? "Demo mode" : "Backend offline"}
              </span>
            )}
            <span className="hidden text-sm sm:inline">{user.name}</span>
          </div>
        </header>
        <main className="flex-1 overflow-y-auto px-4 py-6 sm:px-8"><div className="mx-auto max-w-6xl">{children}</div></main>
      </div>
    </div>
  );
}
