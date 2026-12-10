/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The app is served from the root of its own CloudFront distribution, next to /data/, /results/
// and /api/. Relative asset paths (base "./") keep it working under any path prefix too.
// In development, `uv run canopy serve` plays CloudFront + API Gateway on port 8787.
const DEV_API = process.env.CANOPY_DEV_API ?? "http://127.0.0.1:8787";

export default defineConfig({
  base: "./",
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": DEV_API,
      "/data": DEV_API,
      "/results": DEV_API,
    },
  },
  preview: {
    proxy: {
      "/api": DEV_API,
      "/data": DEV_API,
      "/results": DEV_API,
    },
  },
  worker: { format: "es" },
  build: {
    target: "es2022",
    sourcemap: true,
    chunkSizeWarningLimit: 2400,
    rollupOptions: {
      output: {
        // Map libraries change rarely: keep them in their own long-cached chunk.
        manualChunks(id) {
          if (/node_modules\/(@deck\.gl|@luma\.gl|@loaders\.gl|@math\.gl|@probe\.gl|maplibre-gl)/.test(id)) return "map";
          if (/node_modules\/(react|react-dom|scheduler|zustand)\//.test(id)) return "react";
          return undefined;
        },
      },
    },
  },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
