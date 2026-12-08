import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { HashRouter } from "react-router-dom";
import "./styles/tokens.css";
import "./styles/global.css";
import { App } from "./App";
import { SelectionProvider } from "./store/selection";
import { AuthProvider } from "./store/auth";
import { ProjectsProvider } from "./store/projects";
import { ToastProvider } from "./components/ui";

createRoot(document.getElementById("root")!).render(
  <StrictMode><HashRouter><AuthProvider><ProjectsProvider><SelectionProvider><ToastProvider><App /></ToastProvider></SelectionProvider></ProjectsProvider></AuthProvider></HashRouter></StrictMode>,
);
