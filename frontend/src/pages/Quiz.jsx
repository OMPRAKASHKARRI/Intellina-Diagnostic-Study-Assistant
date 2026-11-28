import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { CheckCircle2, ChevronLeft, ChevronRight, FlaskConical, XCircle } from "lucide-react";
import api, { errorMessage } from "../services/api";
import useFetch from "../hooks/useFetch";
import { useToast } from "../context/ToastContext";
import { Button, ConfirmDialog, DemoNotice, EmptyState, ErrorBanner, PageHeader, Spinner } from "../components/UI";

export default function Quiz() {
  const toast = useToast();
  const [params] = useSearchParams();
  const [topicId, setTopicId] = useState(params.get("topic") || "");
  const [counts, setCounts] = useState({ num_mcq: 4, num_short: 1 });
  const [quiz, setQuiz] = useState(null);
  const [answers, setAnswers] = useState({});
  const [idx, setIdx] = useState(0);
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [confirm, setConfirm] = useState(false);
  const [err, setErr] = useState("");
  const topics = useFetch(async () => (await api.get("/api/topics")).data);

  const reset = () => { setQuiz(null); setResult(null); setAnswers({}); setIdx(0); setErr(""); };

  const generate = async () => {
    setBusy(true); setErr("");
    try { const { data } = await api.post("/api/quizzes/generate", { topic_id: Number(topicId), ...counts }); setQuiz(data); setAnswers({}); setIdx(0); setResult(null); }
    catch (e) { setErr(errorMessage(e)); } finally { setBusy(false); }
  };
  const submit = async () => {
    setBusy(true); setConfirm(false);
    try {
      const { data } = await api.post("/api/quizzes/submit", { quiz_id: quiz.quiz_id, answers });
      setResult(data); toast.success(`Scored ${data.correct}/${data.total}`);
      if (data.revision_plan_regenerated) toast.info("Your revision plan was updated with the new results.");
    } catch (e) { toast.error(errorMessage(e)); } finally { setBusy(false); }
  };

  if (topics.loading) return <Spinner />;
  if (topics.error) return <ErrorBanner message={topics.error} onRetry={topics.reload} />;
  if (topics.data.length === 0) return <><PageHeader title="Diagnostic quiz" /><EmptyState icon={FlaskConical} title="No topics to quiz on" text="Upload a syllabus first so quizzes can be aimed at specific topics." action={<Link to="/upload" className="font-semibold text-accent">Upload a syllabus</Link>} /></>;

  if (result) {
    const pct = result.score_pct;
    return (
      <>
        <PageHeader title="Quiz results" subtitle={result.topic} actions={<><Button variant="secondary" onClick={reset}>New quiz</Button><Link to="/gap-report" className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-dark">View gap report</Link></>} />
        <div className="card mb-4 flex items-center gap-6 p-5"><div className="font-serif text-5xl">{pct}%</div>
          <div><p className="font-semibold">{result.correct} of {result.total} correct</p><p className="text-sm text-ink-mute">Saved to your history and included in your gap report.</p></div></div>
        {result.generated_by === "demo-extractive" && <div className="mb-4"><DemoNotice text="These questions were extracted from your notes without AI (demo mode)." /></div>}
        <div className="space-y-3">{result.results.map((r, i) => (
          <div key={r.question_id} className={`card border-l-4 p-4 ${r.is_correct ? "border-l-strong-bar" : "border-l-weak-bar"}`}>
            <div className="flex gap-2">{r.is_correct ? <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-strong" /> : <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-weak" />}
              <p className="font-medium">{i + 1}. {r.question}</p></div>
            {r.options && <ul className="mt-2 space-y-1 pl-7 text-sm">{Object.entries(r.options).map(([k, v]) => (
              <li key={k} className={k === r.correct_answer ? "font-semibold text-strong" : k === r.your_answer ? "font-semibold text-weak" : ""}>
                {k}. {v}{k === r.correct_answer && " (correct)"}{k === r.your_answer && k !== r.correct_answer && " (your answer)"}</li>))}</ul>}
            {!r.options && <div className="mt-2 space-y-1 pl-7 text-sm"><p><span className="text-ink-mute">Your answer:</span> {r.your_answer || "No answer"}</p><p><span className="text-ink-mute">Expected:</span> <span className="font-semibold">{r.correct_answer}</span></p></div>}
            <p className="mt-3 pl-7 text-sm">{r.feedback && <span className="mr-1">{r.feedback}</span>}{r.explanation}</p>
            <p className="mt-1 pl-7 text-xs font-semibold text-accent">Source: {r.citation}</p>
          </div>))}</div>
      </>
    );
  }

  if (quiz) {
    const q = quiz.questions[idx];
    const answered = Object.values(answers).filter((a) => a && a.trim()).length;
    return (
      <>
        <PageHeader title={`Quiz: ${quiz.topic}`} subtitle={`Question ${idx + 1} of ${quiz.questions.length} - ${answered} answered`} actions={<Button variant="ghost" onClick={reset}>Cancel</Button>} />
        {quiz.notice && <div className="mb-4"><DemoNotice text={quiz.notice} /></div>}
        <div className="mb-4 flex gap-1.5" aria-hidden="true">{quiz.questions.map((x, i) => <div key={x.id} className={`h-1.5 flex-1 rounded-full ${i === idx ? "bg-accent" : answers[x.id] ? "bg-accent/40" : "bg-line"}`} />)}</div>
        <div className="card p-5">
          {q.subtopic && <p className="mb-1 text-xs text-ink-mute">{q.subtopic}</p>}
          <p className="text-lg font-medium">{q.question}</p>
          {q.type === "mcq" ? (
            <div className="mt-4 space-y-2" role="radiogroup">{Object.entries(q.options).map(([k, v]) => (
              <button key={k} role="radio" aria-checked={answers[q.id] === k} onClick={() => setAnswers({ ...answers, [q.id]: k })}
                className={`flex w-full items-start gap-3 rounded-lg border px-4 py-3 text-left text-sm transition-colors ${answers[q.id] === k ? "border-accent bg-accent-tint" : "border-line hover:bg-paper"}`}>
                <span className="font-semibold">{k}</span><span>{v}</span></button>))}</div>
          ) : <textarea className="input mt-4 min-h-28" placeholder="Type your answer" value={answers[q.id] || ""} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />}
        </div>
        <div className="mt-4 flex justify-between">
          <Button variant="secondary" disabled={idx === 0} onClick={() => setIdx(idx - 1)}><ChevronLeft className="h-4 w-4" />Previous</Button>
          {idx < quiz.questions.length - 1 ? <Button onClick={() => setIdx(idx + 1)}>Next<ChevronRight className="h-4 w-4" /></Button>
            : <Button onClick={() => (answered < quiz.questions.length ? setConfirm(true) : submit())} loading={busy}>Submit answers</Button>}
        </div>
        <ConfirmDialog open={confirm} title="Submit with unanswered questions?" text={`You answered ${answered} of ${quiz.questions.length}. Unanswered questions count as incorrect.`} confirmLabel="Submit anyway" onConfirm={submit} onCancel={() => setConfirm(false)} busy={busy} />
      </>
    );
  }

  return (
    <>
      <PageHeader title="Diagnostic quiz" subtitle="Questions are written only from your uploaded study material, with the source page cited in your results." />
      <div className="card max-w-xl space-y-4 p-5">
        <ErrorBanner message={err} />
        <div><label className="label" htmlFor="topic">Topic</label>
          <select id="topic" className="input" value={topicId} onChange={(e) => setTopicId(e.target.value)}>
            <option value="">Choose a topic</option>{topics.data.map((t) => <option key={t.id} value={t.id}>{t.name}</option>)}</select></div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label" htmlFor="mcq">Multiple choice</label><input id="mcq" type="number" min={0} max={10} className="input" value={counts.num_mcq} onChange={(e) => setCounts({ ...counts, num_mcq: Number(e.target.value) })} /></div>
          <div><label className="label" htmlFor="short">Short answer</label><input id="short" type="number" min={0} max={5} className="input" value={counts.num_short} onChange={(e) => setCounts({ ...counts, num_short: Number(e.target.value) })} /></div></div>
        <Button onClick={generate} disabled={!topicId || counts.num_mcq + counts.num_short < 1} loading={busy}>Generate quiz</Button>
      </div>
    </>
  );
}
