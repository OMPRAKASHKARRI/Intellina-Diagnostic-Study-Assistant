import { Navigate, Outlet, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext";
import Layout from "./components/Layout";
import { Spinner } from "./components/UI";
import AuthPage from "./pages/AuthPage";
import Dashboard from "./pages/Dashboard";
import Upload from "./pages/Upload";
import Library from "./pages/Library";
import Topics from "./pages/Topics";
import Quiz from "./pages/Quiz";
import GapReport from "./pages/GapReport";
import Revision from "./pages/Revision";
import Tutor from "./pages/Tutor";
import Profile from "./pages/Profile";

function Protected() {
  const { user, loading } = useAuth();
  if (loading) return <Spinner label="Restoring your session" />;
  return user ? <Layout><Outlet /></Layout> : <Navigate to="/login" replace />;
}

function PublicOnly({ mode }) {
  const { user, loading } = useAuth();
  if (loading) return <Spinner />;
  return user ? <Navigate to="/" replace /> : <AuthPage mode={mode} />;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<PublicOnly mode="login" />} />
      <Route path="/register" element={<PublicOnly mode="register" />} />
      <Route element={<Protected />}>
        <Route index element={<Dashboard />} />
        <Route path="upload" element={<Upload />} />
        <Route path="library" element={<Library />} />
        <Route path="topics" element={<Topics />} />
        <Route path="quiz" element={<Quiz />} />
        <Route path="gap-report" element={<GapReport />} />
        <Route path="revision" element={<Revision />} />
        <Route path="tutor" element={<Tutor />} />
        <Route path="profile" element={<Profile />} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
