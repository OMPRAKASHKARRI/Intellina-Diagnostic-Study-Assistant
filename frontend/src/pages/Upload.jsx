import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, FileUp, Info } from "lucide-react";
import api, { errorMessage } from "../services/api";
import { useToast } from "../context/ToastContext";
import { Button, ErrorBanner } from "../components/UI";

const TYPES = [
  { id: "syllabus", title: "Syllabus", text: "Chapters and topics. Topics are extracted automatically." },
  { id: "study_material", title: "Study material", text: "Notes and textbooks. Used for quizzes and the tutor." },
  { id: "past_paper", title: "Past paper", text: "Exam papers. Used to measure topic weightage." },
];

export default function Upload() {
  const toast = useToast();
  const input = useRef(null);
  const [type, setType] = useState("study_material");
  const [files, setFiles] = useState([]);
  const [drag, setDrag] = useState(false);
  const [progress, setProgress] = useState(null);
  const [busy, setBusy] = useState(false);
  const [results, setResults] = useState([]);

  const addFiles = (list) => setFiles([...list].filter((f) => /\.(pdf|txt)$/i.test(f.name) || (toast.error(`${f.name}: only PDF and TXT files are supported`), false)));

  const submit = async () => {
    setBusy(true); setResults([]);
    const out = [];
    for (const f of files) {
      const fd = new FormData(); fd.append("file", f); fd.append("doc_type", type);
      try {
        setProgress({ name: f.name, pct: 0 });
        const { data } = await api.post("/api/documents/upload", fd, { onUploadProgress: (e) => setProgress({ name: f.name, pct: Math.round((e.loaded / (e.total || f.size)) * 100) }) });
        out.push({ ok: true, name: f.name, data });
        toast.success(`${f.name} uploaded`);
      } catch (e) { out.push({ ok: false, name: f.name, error: errorMessage(e) }); toast.error(`${f.name}: ${errorMessage(e)}`); }
    }
    setResults(out); setFiles([]); setProgress(null); setBusy(false);
  };

  return (
    <>
      <h1 className="mb-1 text-3xl font-medium">Upload documents</h1>
      <p className="mb-6 text-sm text-ink-mute">PDF or TXT, up to 20 MB each. Files are private to your account.</p>
      <div className="grid gap-3 sm:grid-cols-3" role="radiogroup" aria-label="Document category">
        {TYPES.map((t) => (
          <button key={t.id} role="radio" aria-checked={type === t.id} onClick={() => setType(t.id)}
            className={`card p-4 text-left transition-colors ${type === t.id ? "border-accent bg-accent-tint" : "hover:bg-white/60"}`}>
            <p className="font-semibold">{t.title}</p><p className="mt-1 text-sm text-ink-mute">{t.text}</p></button>))}
      </div>

      <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
        onDrop={(e) => { e.preventDefault(); setDrag(false); addFiles(e.dataTransfer.files); }}
        onClick={() => input.current?.click()} role="button" tabIndex={0} onKeyDown={(e) => e.key === "Enter" && input.current?.click()}
        className={`mt-5 flex cursor-pointer flex-col items-center rounded-xl border-2 border-dashed px-6 py-12 text-center transition-colors ${drag ? "border-accent bg-accent-tint" : "border-line bg-white hover:border-accent/50"}`}>
        <FileUp className="h-8 w-8 text-accent" />
        <p className="mt-3 font-medium">Drop files here or click to browse</p>
        <p className="text-sm text-ink-mute">Uploading as: {TYPES.find((t) => t.id === type).title}</p>
        <input ref={input} type="file" multiple accept=".pdf,.txt" className="hidden" onChange={(e) => { addFiles(e.target.files); e.target.value = ""; }} />
      </div>

      {files.length > 0 && (
        <div className="card mt-4 p-4">
          <ul className="space-y-1 text-sm">{files.map((f, i) => <li key={i} className="flex justify-between"><span>{f.name}</span>
            <button className="text-ink-mute hover:text-weak" onClick={() => setFiles(files.filter((_, j) => j !== i))}>Remove</button></li>)}</ul>
          {progress && <div className="mt-3"><p className="mb-1 text-xs text-ink-mute">Processing {progress.name} ({progress.pct}%)</p>
            <div className="h-1.5 rounded-full bg-paper"><div className="h-1.5 rounded-full bg-accent transition-all" style={{ width: `${progress.pct}%` }} /></div></div>}
          <Button className="mt-4" onClick={submit} loading={busy}>Upload {files.length} file{files.length > 1 ? "s" : ""}</Button>
        </div>)}

      <div className="mt-6 space-y-3">
        {results.map((r, i) => r.ok ? (
          <div key={i} className="card flex gap-3 border-strong/30 p-4"><CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-strong" />
            <div className="text-sm"><p className="font-semibold">{r.data.document.filename}</p>
              <p className="text-ink-mute">{r.data.document.page_count} pages, {r.data.document.chunk_count} searchable chunks</p>
              {r.data.topics_created != null && <p className="mt-1"><Info className="mr-1 inline h-3.5 w-3.5" />Found {r.data.topics_created} new topics using {r.data.extraction_method === "fallback-parser" ? "the built-in parser (demo/fallback)" : "AI"}. <Link to="/topics" className="font-semibold text-accent">Review topics</Link></p>}
              {r.data.paper_analysis && <p className="mt-1">Analysed {r.data.paper_analysis.total_questions} questions: {r.data.paper_analysis.mapped} mapped ({r.data.paper_analysis.uncertain} uncertain), {r.data.paper_analysis.unmapped} unmatched.</p>}
            </div></div>) : <ErrorBanner key={i} message={`${r.name}: ${r.error}`} />)}
      </div>
    </>
  );
}
