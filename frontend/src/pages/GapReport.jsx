import { Link } from "react-router-dom";
import { Stethoscope } from "lucide-react";
import api from "../services/api";
import useFetch from "../hooks/useFetch";
import { EmptyState, ErrorBanner, PageHeader, Spinner, STATUS, StatusBadge } from "../components/UI";

const SRC = { past_papers: "from past papers", default_equal: "default equal share", floor: "not seen in papers (floor)" };

export default function GapReport() {
  const { data, loading, error, reload } = useFetch(async () => (await api.get("/api/analytics/gap-report")).data);
  if (loading) return <Spinner label="Running diagnosis" />;
  if (error) return <ErrorBanner message={error} onRetry={reload} />;
  if (data.topics.length === 0) return <><PageHeader title="Gap report" /><EmptyState icon={Stethoscope} title="Nothing to diagnose yet" text="Add a syllabus and take a diagnostic quiz to see where your knowledge gaps are." action={<Link to="/upload" className="font-semibold text-accent">Upload a syllabus</Link>} /></>;
  const s = data.summary;
  return (
    <>
      <PageHeader title="Gap report" subtitle="Weak below 50% accuracy, medium 50-79%, strong 80% and above. Unattempted topics with high past-paper weightage count as weak." />
      <div className="mb-6 flex h-3 overflow-hidden rounded-full bg-line" role="img" aria-label="Topic status distribution">
        {["weak", "medium", "unattempted", "strong"].map((k) => s[k] > 0 && <div key={k} className={STATUS[k].bar} style={{ width: `${(s[k] / data.topics.length) * 100}%` }} title={`${STATUS[k].label}: ${s[k]}`} />)}</div>
      <div className="mb-6 flex flex-wrap gap-x-5 gap-y-1 text-sm">{["weak", "medium", "strong", "unattempted"].map((k) => <span key={k} className="flex items-center gap-1.5"><span className={`h-2.5 w-2.5 rounded-full ${STATUS[k].bar}`} />{STATUS[k].label} <b>{s[k]}</b></span>)}</div>

      <ol className="space-y-3">{data.topics.map((t) => (
        <li key={t.topic_id} className={`card grid gap-4 border-l-[6px] p-5 sm:grid-cols-[8rem_1fr_auto] ${STATUS[t.status].rail}`}>
          <div><div className={`font-serif text-5xl leading-none ${STATUS[t.status].text}`}>{t.accuracy_pct == null ? "-" : `${Math.round(t.accuracy_pct)}%`}</div>
            <p className="mt-1 text-xs text-ink-mute">{t.attempted ? "accuracy" : "not attempted"}</p></div>
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2"><h2 className="text-xl">{t.topic}</h2><StatusBadge status={t.status} /></div>
            <p className="mt-2 text-sm">{t.explanation}</p>
            <dl className="mt-3 flex flex-wrap gap-x-6 gap-y-1 text-xs text-ink-mute">
              <div><dt className="inline">Attempted </dt><dd className="inline font-semibold text-ink">{t.attempted}</dd></div>
              <div><dt className="inline">Correct </dt><dd className="inline font-semibold text-strong">{t.correct}</dd></div>
              <div><dt className="inline">Incorrect </dt><dd className="inline font-semibold text-weak">{t.incorrect}</dd></div>
              <div><dt className="inline">Exam weightage </dt><dd className="inline font-semibold text-ink">{t.exam_weightage}% <span className="font-normal">({SRC[t.weightage_source]})</span></dd></div>
              <div><dt className="inline">Priority </dt><dd className="inline font-semibold text-ink">{t.priority}</dd></div></dl>
          </div>
          <div className="flex items-start gap-2 sm:flex-col"><Link to={`/quiz?topic=${t.topic_id}`} className="rounded-lg border border-line px-3 py-1.5 text-sm font-medium hover:bg-paper">Practise</Link>
            <Link to={`/tutor?topic=${t.topic_id}`} className="rounded-lg px-3 py-1.5 text-sm font-medium text-accent hover:bg-accent-tint">Ask tutor</Link></div>
        </li>))}</ol>
      <p className="mt-4 text-xs text-ink-mute">Priority = (1 - accuracy) x exam weightage. Unattempted topics that are not high-weightage use a neutral accuracy of 50%.</p>
    </>
  );
}
