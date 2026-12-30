import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// One API serves every screen. The Policy Lab override remains for split deployments.
const defaultApiTarget = process.env.REVIEWBOUND_API_TARGET ?? "http://127.0.0.1:8000";
const policyApiTarget = process.env.REVIEWBOUND_POLICY_API_TARGET ?? defaultApiTarget;

export default defineConfig({
  plugins: [react()],
  build: {
    rolldownOptions: {
      // React changes far less often than the pages, so a browser can keep its file between releases.
      output: { codeSplitting: { groups: [{ name: "react", test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/ }] } },
    },
  },
  server: {
    host: "127.0.0.1",
    port: 4173,
    proxy: {
      "/api/evaluations": {
        target: policyApiTarget,
        changeOrigin: false,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      "/api/policies": {
        target: policyApiTarget,
        changeOrigin: false,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
      "/api": {
        target: defaultApiTarget,
        changeOrigin: false,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
