import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

const defaultApiTarget = "http://127.0.0.1:8000";
const policyApiTarget = process.env.REVIEWBOUND_POLICY_API_TARGET ?? "http://127.0.0.1:8011";

export default defineConfig({
  plugins: [react()],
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
