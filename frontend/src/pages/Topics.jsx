import { useState } from "react";
import { Link } from "react-router-dom";
import { BarChart3, BookOpen, ChevronDown, FlaskConical, MessagesSquare, RefreshCw } from "lucide-react";
import api, { errorMessage } from "../services/api";
import useFetch from "../hooks/useFetch";
import { useToast } from "../context/ToastContext";
import { Button, EmptyState, ErrorBanner, PageHeader, Spinner } from "../components/UI";

function TopicCard({ t, maxW }) {
  const [open, setOpen] = useState(false);
  const [detail, setDetail] = useState(null);
  const toggle = async () => {
    setOpen(!open);
    if (!open && !detail) setDetail((await api.get(`/api/topics/${t.id}`)).data);
  };
  return (
    <div className="card p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0"><h2 className="text-xl">{t.name}</h2>
          <p className="text-xs text-ink-mute">{t.subject} - {t.subtopics.length} subtopics - extracted by {t.extraction_method === "fallback-parser" ? "built-in parser" : "AI"}</p></div>
        <div className="flex gap-2">
          <Link to={`/quiz?topic=${t.id}`} className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-paper"><FlaskConical className="h-4 w-4" />Quiz</Link>
          <Link to={`/tutor?topic=${t.id}`} className="inline-flex items-center gap-1.5 rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-paper"><MessagesSquare className="h-4 w-4" />Tutor</Link></div>
      </div>
      {t.subtopics.length > 0 && <ul className="mt-3 flex flex-wrap gap-1.5">{t.subtopics.map((s) => <li key={s.id} className="rounded-full bg-paper px-2.5 py-1 text-xs">{s.name}</li>)}</ul>}
      <div className="mt-4">
        <div className="mb-1 flex justify-between text-xs text-ink-mute"><span>Past-paper weightage</span>
          <span>{t.paper_occurrences ? `${t.weightage}% (${t.paper_occurrences} questions${t.uncertain_occurrences ? `, ${t.uncertain_occurrences} uncertain` : ""})` : "no past-paper data"}</span></div>
        <div className="h-2 rounded-full bg-paper"><div className="h-2 rounded-full bg-accent" style={{ width: `${maxW ? (t.weightage / maxW) * 100 : 0}%` }} /></div>
      </div>
      {t.paper_occurrences > 0 && <button onClick={toggle} className="mt-3 flex items-center gap-1 text-sm font-medium text-accent" aria-expanded={open}>
        <ChevronDown className={`h-4 w-4 transition-transform ${open ? "rotate-180" : ""}`} />Matched exam questions</button>}
      {open && detail && <ul className="mt-2 space-y-2">{detail.paper_questions.map((q) => (
        <li key={q.id} className="rounded-lg bg-paper p-3 text-sm">{q.text}
          {q.uncertain && <span className="ml-2 rounded bg-medium-tint px-1.5 py-0.5 text-xs font-semibold text-medium">uncertain match ({q.match_score})</span>}</li>))}</ul>}
    </div>
  );
}

export default function Topics() {
  const toast = useToast();
  const [busy, setBusy] = useState("");
  const { data, loading, error, reload } = useFetch(async () => (await api.get("/api/topics")).data);

  const run = async (kind) => {
    setBusy(kind);
    try {
      if (kind === "extract") { const { data: r } = await api.post("/api/topics/extract", {}); toast.success(`${r.topics_created} new topics added`); }
      else { const { data: r } = await api.post("/api/topics/analyze-papers"); toast.success(`Analysed ${r.total_questions} questions: ${r.mapped} mapped, ${r.unmapped} unmatched`); }
      reload();
    } catch (e) { toast.error(errorMessage(e)); } finally { setBusy(""); }
  };

  if (loading) return <Spinner />;
  if (error) return <ErrorBanner message={error} onRetry={reload} />;
  const maxW = Math.max(0, ...data.map((t) => t.weightage));
  return (
    <>
      <PageHeader title="Syllabus & topics" subtitle="Topics and subtopics extracted from your syllabus, with exam weightage measured from your past papers."
        actions={<>
          <Button variant="secondary" onClick={() => run("extract")} loading={busy === "extract"}><RefreshCw className="h-4 w-4" />Re-extract topics</Button>
          <Button variant="secondary" onClick={() => run("papers")} loading={busy === "papers"}><BarChart3 className="h-4 w-4" />Analyse past papers</Button></>} />
      {data.length === 0 ? <EmptyState icon={BookOpen} title="No topics yet" text="Upload a syllabus with headings such as 'Chapter 1: Thermodynamics' and bulleted subtopics."
        action={<Link to="/upload" className="font-semibold text-accent">Upload a syllabus</Link>} /> : (
        <div className="space-y-4">{data.map((t) => <TopicCard key={t.id} t={t} maxW={maxW} />)}</div>)}
    </>
  );
}
