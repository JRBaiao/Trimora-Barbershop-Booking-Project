/// <reference types="vitest/config" />
import { fileURLToPath, URL } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Long-lived vendor chunks: these change far less often than app code, so
// browsers keep them cached across deploys.
const VENDOR_GROUPS: Array<[chunk: string, packages: RegExp]> = [
  ["react", /[\\/]node_modules[\\/](react|react-dom|scheduler|react-router)[\\/]/],
  ["motion", /[\\/]node_modules[\\/](motion|framer-motion|motion-dom|motion-utils)[\\/]/],
  ["forms", /[\\/]node_modules[\\/](react-hook-form|zod|@hookform)[\\/]/],
  ["calendar", /[\\/]node_modules[\\/](react-day-picker|date-fns|@date-fns)[\\/]/],
  ["query", /[\\/]node_modules[\\/]@tanstack[\\/]/],
];

function vendorChunk(id: string): string | undefined {
  return VENDOR_GROUPS.find(([, pattern]) => pattern.test(id))?.[0];
}

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  // Where the Django backend runs during development. In Docker Compose this
  // is the `backend` service; locally it defaults to localhost:8000.
  const backend = env.VITE_PROXY_TARGET || "http://localhost:8000";
  // Keep the browser's Host header so Django's CSRF/host checks see one origin.
  const proxy = { target: backend, changeOrigin: false };

  return {
    plugins: [react(), tailwindcss()],
    resolve: {
      alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) },
    },
    server: {
      host: true,
      port: 5173,
      strictPort: true,
      proxy: { "/api": proxy, "/media": proxy, "/admin": proxy, "/static": proxy },
    },
    preview: { port: 4173 },
    build: {
      target: "es2022",
      sourcemap: false,
      rollupOptions: {
        output: {
          manualChunks: vendorChunk,
        },
      },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: false,
      // Run as if in the shop, so "today" means the same day everywhere.
      env: { TZ: "Europe/Brussels" },
    },
  };
});
