import { useState } from "react";
import api, { errorMessage } from "../services/api";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import useFetch from "../hooks/useFetch";
import { Button, ConfirmDialog, DemoNotice, PageHeader, fmtDate } from "../components/UI";

export default function Profile() {
  const { user, setUser, logout } = useAuth();
  const toast = useToast();
  const [name, setName] = useState(user.name);
  const [pw, setPw] = useState({ current_password: "", new_password: "" });
  const [busy, setBusy] = useState("");
  const [confirm, setConfirm] = useState(false);
  const health = useFetch(async () => (await api.get("/api/health")).data);

  const save = async (kind) => {
    setBusy(kind);
    try {
      const body = kind === "name" ? { name } : pw;
      const { data } = await api.patch("/api/auth/me", body);
      setUser(data); toast.success(kind === "name" ? "Name updated" : "Password changed");
      if (kind === "pw") setPw({ current_password: "", new_password: "" });
    } catch (e) { toast.error(errorMessage(e)); } finally { setBusy(""); }
  };

  return (
    <>
      <PageHeader title="Settings" subtitle={`${user.email} - member since ${fmtDate(user.created_at)}`} />
      <div className="grid max-w-3xl gap-4">
        <form className="card space-y-3 p-5" onSubmit={(e) => { e.preventDefault(); save("name"); }}>
          <h2 className="text-xl">Profile</h2>
          <div><label className="label" htmlFor="pn">Name</label><input id="pn" className="input" value={name} onChange={(e) => setName(e.target.value)} required maxLength={120} /></div>
          <Button type="submit" loading={busy === "name"} disabled={!name.trim() || name === user.name}>Save name</Button>
        </form>
        <form className="card space-y-3 p-5" onSubmit={(e) => { e.preventDefault(); save("pw"); }}>
          <h2 className="text-xl">Change password</h2>
          <div><label className="label" htmlFor="cp">Current password</label><input id="cp" type="password" className="input" value={pw.current_password} onChange={(e) => setPw({ ...pw, current_password: e.target.value })} required autoComplete="current-password" /></div>
          <div><label className="label" htmlFor="np">New password</label><input id="np" type="password" className="input" minLength={6} maxLength={72} value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} required autoComplete="new-password" /></div>
          <Button type="submit" loading={busy === "pw"}>Change password</Button>
        </form>
        <div className="card space-y-3 p-5">
          <h2 className="text-xl">AI mode</h2>
          {health.data?.ai_mode === "groq" ? <p className="text-sm">Groq is configured. Quizzes, grading and the tutor are AI-generated from your material.</p>
            : <DemoNotice text="No GROQ_API_KEY is set on the server. Quizzes and the tutor use clearly labelled extractive demo output built directly from your notes. Add a key to the project root .env and restart to enable Groq." />}
        </div>
        <div className="card flex items-center justify-between p-5"><div><h2 className="text-xl">Session</h2><p className="text-sm text-ink-mute">Log out of this browser.</p></div>
          <Button variant="secondary" onClick={() => setConfirm(true)}>Log out</Button></div>
      </div>
      <ConfirmDialog open={confirm} title="Log out?" text="You will need to sign in again to see your data." confirmLabel="Log out" onConfirm={logout} onCancel={() => setConfirm(false)} />
    </>
  );
}
