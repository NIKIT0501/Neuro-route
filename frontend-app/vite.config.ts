import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Served by FastAPI at /app/, so every asset URL is relative to that prefix.
export default defineConfig({
  base: "/app/",
  plugins: [react()],
  build: { outDir: "dist", sourcemap: false, chunkSizeWarningLimit: 900 },
  server: { port: 5173 },
});
