import { useState } from "react";
import { Link } from "react-router-dom";
import { CalendarCheck, Clock, FlaskConical } from "lucide-react";
import api, { errorMessage } from "../services/api";
import useFetch from "../hooks/useFetch";
import { useToast } from "../context/ToastContext";
import { Button, EmptyState, ErrorBanner, PageHeader, Spinner, fmtDate } from "../components/UI";

export default function Revision() {
  const toast = useToast();
  const [form, setForm] = useState({ days: 7, hours_per_day: 2 });
  const [busy, setBusy] = useState(false);
  const [plan, setPlan] = useState(undefined);
  const { loading, error, reload } = useFetch(async () => {
    try { const { data } = await api.get("/api/revision/current"); setPlan(data); setForm({ days: data.days, hours_per_day: data.hours_per_day }); }
    catch (e) { if (e.response?.status === 404) setPlan(null); else throw e; }
    return true;
  });

  const generate = async (e) => {
    e.preventDefault(); setBusy(true);
    try { const { data } = await api.post("/api/revision/generate", form); setPlan(data); toast.success("Revision plan created"); }
    catch (err) { toast.error(errorMessage(err)); } finally { setBusy(false); }
  };
  const toggle = async (task) => {
    try { setPlan((await api.patch(`/api/revision/tasks/${task.id}`, { completed: !task.completed })).data); }
    catch (err) { toast.error(errorMessage(err)); }
  };

  if (loading) return <Spinner />;
  if (error) return <ErrorBanner message={error} onRetry={reload} />;
  return (
    <>
      <PageHeader title="Revision planner" subtitle="Time goes first to weak, high-weightage topics. The plan rebuilds itself whenever a new quiz changes your accuracy." />
      <form onSubmit={generate} className="card mb-6 flex flex-wrap items-end gap-4 p-4">
        <div><label className="label" htmlFor="days">Days until exam</label><input id="days" type="number" min={1} max={365} required className="input w-36" value={form.days} onChange={(e) => setForm({ ...form, days: Number(e.target.value) })} /></div>
        <div><label className="label" htmlFor="hrs">Study hours per day</label><input id="hrs" type="number" min={0.5} max={16} step={0.5} required className="input w-36" value={form.hours_per_day} onChange={(e) => setForm({ ...form, hours_per_day: Number(e.target.value) })} /></div>
        <Button type="submit" loading={busy}>{plan ? "Regenerate plan" : "Generate plan"}</Button>
      </form>

      {!plan ? <EmptyState icon={CalendarCheck} title="No revision plan yet" text="Enter your days and daily hours above. You need syllabus topics first; quiz results sharpen the plan." action={<Link to="/topics" className="font-semibold text-accent">Check topics</Link>} /> : (
        <>
          <div className="card mb-4 p-4">
            <div className="flex flex-wrap items-end justify-between gap-2"><div><span className="font-serif text-4xl">{plan.progress_pct}%</span><span className="ml-2 text-sm text-ink-mute">{plan.completed_minutes} of {plan.total_minutes} minutes completed</span></div>
              <p className="text-xs text-ink-mute">{plan.reason} - {fmtDate(plan.created_at)}</p></div>
            <div className="mt-3 h-2 rounded-full bg-paper"><div className="h-2 rounded-full bg-accent transition-all" style={{ width: `${plan.progress_pct}%` }} /></div></div>
          <div className="grid gap-4 md:grid-cols-2">{plan.schedule.map((d) => (
            <section key={d.day} className="card p-4" aria-label={`Day ${d.day}`}>
              <div className="mb-3 flex items-center justify-between"><h2 className="text-xl">Day {d.day}</h2><span className="flex items-center gap-1 text-xs text-ink-mute"><Clock className="h-3.5 w-3.5" />{d.minutes} min</span></div>
              <ul className="space-y-2">{d.tasks.map((t) => (
                <li key={t.id}><label className="flex cursor-pointer items-start gap-3 rounded-lg p-2 hover:bg-paper">
                  <input type="checkbox" className="mt-1 h-4 w-4 accent-accent" checked={t.completed} onChange={() => toggle(t)} />
                  <span className="flex-1"><span className={`block text-sm font-medium ${t.completed ? "text-ink-mute line-through" : ""}`}>{t.type === "quiz" && <FlaskConical className="mr-1 inline h-3.5 w-3.5 text-accent" />}{t.title}</span>
                    <span className="block text-xs text-ink-mute">{t.focus}</span></span>
                  <span className="text-sm font-semibold">{t.minutes}m</span></label></li>))}</ul>
            </section>))}</div>
        </>)}
    </>
  );
}
