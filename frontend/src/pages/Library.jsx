import { useState } from "react";
import { Link } from "react-router-dom";
import { FileText, Search, Trash2 } from "lucide-react";
import api, { errorMessage } from "../services/api";
import useFetch from "../hooks/useFetch";
import { useToast } from "../context/ToastContext";
import { Button, ConfirmDialog, EmptyState, ErrorBanner, PageHeader, Spinner, fmtDate, typeLabel } from "../components/UI";

const TABS = [["", "All"], ["syllabus", "Syllabus"], ["study_material", "Study material"], ["past_paper", "Past papers"]];
const size = (b) => (b > 1048576 ? `${(b / 1048576).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1024))} KB`);

export default function Library() {
  const toast = useToast();
  const [tab, setTab] = useState("");
  const [del, setDel] = useState(null);
  const [busy, setBusy] = useState(false);
  const [q, setQ] = useState("");
  const [hits, setHits] = useState(null);
  const { data, loading, error, reload } = useFetch(async () => (await api.get("/api/documents")).data);

  const remove = async () => {
    setBusy(true);
    try { await api.delete(`/api/documents/${del.id}`); toast.success(`${del.filename} deleted`); setDel(null); reload(); }
    catch (e) { toast.error(errorMessage(e)); } finally { setBusy(false); }
  };
  const search = async (e) => {
    e.preventDefault();
    try { setHits((await api.post("/api/documents/search", { query: q, k: 5 })).data.results); }
    catch (err) { toast.error(errorMessage(err)); }
  };

  if (loading) return <Spinner />;
  if (error) return <ErrorBanner message={error} onRetry={reload} />;
  const docs = data.filter((d) => !tab || d.doc_type === tab);
  return (
    <>
      <PageHeader title="Document library" subtitle="Your uploaded files and how they were indexed."
        actions={<Link to="/upload" className="rounded-lg bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent-dark">Upload</Link>} />
      {data.length === 0 ? <EmptyState icon={FileText} title="No documents yet" text="Upload a syllabus and study material to begin." action={<Link to="/upload" className="font-semibold text-accent">Go to upload</Link>} /> : (
        <>
          <div className="mb-4 flex flex-wrap gap-2">{TABS.map(([id, label]) => (
            <button key={id} onClick={() => setTab(id)} className={`rounded-full px-3 py-1 text-sm font-medium ${tab === id ? "bg-ink text-white" : "bg-white text-ink-soft hover:bg-white/70 border border-line"}`}>{label}</button>))}</div>
          <div className="card overflow-x-auto">
            <table className="w-full text-left text-sm"><thead className="border-b border-line text-ink-mute"><tr>
              {["File", "Category", "Pages", "Chunks", "Size", "Uploaded", ""].map((h) => <th key={h} className="px-4 py-3 font-medium">{h}</th>)}</tr></thead>
              <tbody className="divide-y divide-line">{docs.map((d) => (
                <tr key={d.id}><td className="px-4 py-3 font-medium">{d.filename}</td><td className="px-4 py-3">{typeLabel[d.doc_type]}</td>
                  <td className="px-4 py-3">{d.page_count}</td><td className="px-4 py-3">{d.chunk_count}</td><td className="px-4 py-3">{size(d.size_bytes)}</td>
                  <td className="px-4 py-3">{fmtDate(d.created_at)}</td>
                  <td className="px-4 py-3 text-right"><button onClick={() => setDel(d)} aria-label={`Delete ${d.filename}`} className="rounded p-1.5 text-ink-mute hover:bg-weak-tint hover:text-weak"><Trash2 className="h-4 w-4" /></button></td></tr>))}
                {docs.length === 0 && <tr><td colSpan={7} className="px-4 py-8 text-center text-ink-mute">No documents in this category.</td></tr>}</tbody></table>
          </div>

          <div className="card mt-6 p-4">
            <h2 className="text-xl">Test retrieval</h2>
            <p className="mb-3 text-sm text-ink-mute">See which passages from your study material match a query. This is exactly what the quiz and tutor are allowed to read.</p>
            <form onSubmit={search} className="flex gap-2"><input className="input" value={q} onChange={(e) => setQ(e.target.value)} placeholder="e.g. efficiency of a Carnot engine" minLength={2} required />
              <Button type="submit"><Search className="h-4 w-4" />Search</Button></form>
            {hits && (hits.length === 0 ? <p className="mt-3 text-sm text-ink-mute">No passages in your study material match this query.</p> : (
              <ul className="mt-3 space-y-2">{hits.map((h, i) => <li key={i} className="rounded-lg bg-paper p-3 text-sm"><p className="font-semibold text-accent">{h.citation} <span className="font-normal text-ink-mute">(similarity {h.similarity})</span></p><p className="mt-1">{h.text}</p></li>)}</ul>))}
          </div>
        </>)}
      <ConfirmDialog open={!!del} danger busy={busy} title="Delete this document?" confirmLabel="Delete"
        text={del?.doc_type === "syllabus" ? `${del?.filename} will be removed along with the topics extracted from it and their quiz history.` : `${del?.filename} and its indexed passages will be permanently removed.`}
        onConfirm={remove} onCancel={() => setDel(null)} />
    </>
  );
}
