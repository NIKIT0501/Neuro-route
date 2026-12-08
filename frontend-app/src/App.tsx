import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./store/auth";
import { Shell } from "./layout/Shell";
import { CardSkeleton } from "./components/ui";

const Landing = lazy(() => import("./pages/Landing"));
const Login = lazy(() => import("./pages/Login"));
const Projects = lazy(() => import("./pages/Projects"));
const Overview = lazy(() => import("./pages/Overview"));
const DataExplorer = lazy(() => import("./pages/DataExplorer"));
const Monitoring = lazy(() => import("./pages/Monitoring"));
const Causal = lazy(() => import("./pages/Causal"));
const RootCause = lazy(() => import("./pages/RootCause"));
const Simulation = lazy(() => import("./pages/Simulation"));
const Interventions = lazy(() => import("./pages/Interventions"));
const Reports = lazy(() => import("./pages/Reports"));
const SettingsPage = lazy(() => import("./pages/Settings"));

function Protected() { const { user } = useAuth(); return user ? <Shell /> : <Navigate to="/login" replace />; }
const Fallback = () => <div className="page"><CardSkeleton rows={5} /></div>;

export function App() {
  return (
    <Suspense fallback={<Fallback />}>
      <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/login" element={<Login />} />
        <Route element={<Protected />}>
          <Route path="/projects" element={<Projects />} />
          <Route path="/overview" element={<Overview />} />
          <Route path="/data" element={<DataExplorer />} />
          <Route path="/monitoring" element={<Monitoring />} />
          <Route path="/causal" element={<Causal />} />
          <Route path="/root-cause" element={<RootCause />} />
          <Route path="/simulation" element={<Simulation />} />
          <Route path="/interventions" element={<Interventions />} />
          <Route path="/reports" element={<Reports />} />
          <Route path="/settings" element={<SettingsPage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Suspense>
  );
}
