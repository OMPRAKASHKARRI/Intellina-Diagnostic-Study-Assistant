import { Link } from "react-router-dom";
import { Bar, BarChart, CartesianGrid, Cell, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { BookOpen, CalendarCheck, FileText, FlaskConical, Target, Upload } from "lucide-react";
import api from "../services/api";
import useFetch from "../hooks/useFetch";
import { EmptyState, ErrorBanner, PageHeader, Spinner, Stat, StatusBadge, STATUS, fmtDate } from "../components/UI";

export default function Dashboard() {
  const { data: d, loading, error, reload } = useFetch(async () => (await api.get("/api/analytics/dashboard")).data);
  if (loading) return <Spinner label="Loading your dashboard" />;
  if (error) return <ErrorBanner message={error} onRetry={reload} />;
  const noData = d.documents === 0;
  return (
    <>
      <PageHeader title="Dashboard" subtitle="Everything here is computed from your uploads and quiz attempts." />
      {noData && <div className="mb-6"><EmptyState icon={Upload} title="Start with your syllabus" text="Upload a syllabus, your study material and optionally past papers. Intellina maps topics and builds your first quiz from your own notes."
        action={<Link to="/upload" className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-dark">Upload documents</Link>} /></div>}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <Stat label="Documents" value={d.documents} icon={FileText} />
        <Stat label="Syllabus topics" value={d.topics} icon={BookOpen} />
        <Stat label="Quizzes taken" value={d.quizzes_attempted} hint={`${d.questions_answered} questions answered`} icon={FlaskConical} />
        <Stat label="Overall accuracy" value={d.overall_accuracy == null ? "No data" : `${d.overall_accuracy}%`} icon={Target} />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        {["weak", "medium", "strong"].map((k) => (
          <div key={k} className={`card border-l-4 p-4 ${STATUS[k].rail}`}>
            <div className="flex items-center justify-between"><StatusBadge status={k} /><span className="font-serif text-3xl">{d.status_counts[k]}</span></div>
            <p className="mt-2 truncate text-sm text-ink-mute">{(d[`${k}_topics`].map((t) => t.topic).join(", ")) || `No ${k} topics yet`}</p>
          </div>
        ))}
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <div className="card p-4">
          <h2 className="mb-3 text-xl">Score trend</h2>
          {d.score_trend.length === 0 ? <p className="py-12 text-center text-sm text-ink-mute">Take a quiz to start your trend line.</p> : (
            <ResponsiveContainer width="100%" height={240}>
              <LineChart data={d.score_trend}><CartesianGrid stroke="#DCE3E1" vertical={false} />
                <XAxis dataKey="attempt" tick={{ fontSize: 12 }} label={{ value: "Attempt", position: "insideBottom", offset: -2, fontSize: 12 }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} unit="%" />
                <Tooltip formatter={(v) => `${v}%`} labelFormatter={(l, p) => `Attempt ${l}${p[0] ? ` - ${p[0].payload.topic}` : ""}`} />
                <Line type="monotone" dataKey="score_pct" stroke="#2F4FD0" strokeWidth={2.5} dot={{ r: 4 }} name="Score" /></LineChart>
            </ResponsiveContainer>)}
        </div>
        <div className="card p-4">
          <h2 className="mb-3 text-xl">Accuracy by topic</h2>
          {d.topic_accuracy.length === 0 ? <p className="py-12 text-center text-sm text-ink-mute">No topic has been quizzed yet.</p> : (
            <ResponsiveContainer width="100%" height={240}>
              <BarChart data={d.topic_accuracy}><CartesianGrid stroke="#DCE3E1" vertical={false} />
                <XAxis dataKey="topic" tick={{ fontSize: 11 }} interval={0} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 12 }} unit="%" />
                <Tooltip formatter={(v) => `${v}%`} />
                <Bar dataKey="accuracy_pct" name="Accuracy" radius={[4, 4, 0, 0]}>
                  {d.topic_accuracy.map((t) => <Cell key={t.topic} fill={STATUS[t.status].hex} />)}</Bar></BarChart>
            </ResponsiveContainer>)}
        </div>
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <div className="card p-4">
          <h2 className="mb-3 text-xl">Recent quiz attempts</h2>
          {d.recent_attempts.length === 0 ? <p className="py-6 text-sm text-ink-mute">No attempts yet. <Link className="font-semibold text-accent" to="/quiz">Take a diagnostic quiz</Link>.</p> : (
            <ul className="divide-y divide-line">{d.recent_attempts.map((a) => (
              <li key={a.id} className="flex items-center justify-between py-2.5 text-sm">
                <div><p className="font-medium">{a.topic}</p><p className="text-xs text-ink-mute">{fmtDate(a.submitted_at)}</p></div>
                <span className="font-semibold">{a.correct}/{a.total} <span className="text-ink-mute">({a.score_pct}%)</span></span></li>))}</ul>)}
        </div>
        <div className="card p-4">
          <div className="mb-3 flex items-center justify-between"><h2 className="text-xl">Revision progress</h2><CalendarCheck className="h-4 w-4 text-ink-mute" /></div>
          {!d.revision ? <p className="py-6 text-sm text-ink-mute">No active plan. <Link className="font-semibold text-accent" to="/revision">Create a revision plan</Link>.</p> : (
            <>
              <div className="flex items-end justify-between"><span className="font-serif text-4xl">{d.revision.progress_pct}%</span>
                <span className="text-sm text-ink-mute">{d.revision.completed_minutes} of {d.revision.total_minutes} min done</span></div>
              <div className="mt-3 h-2 rounded-full bg-paper"><div className="h-2 rounded-full bg-accent transition-all" style={{ width: `${d.revision.progress_pct}%` }} /></div>
              <p className="mt-3 text-xs text-ink-mute">{d.revision.days}-day plan at {d.revision.hours_per_day} h/day</p></>)}
        </div>
      </div>
    </>
  );
}
