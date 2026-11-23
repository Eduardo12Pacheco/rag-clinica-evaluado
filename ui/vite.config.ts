import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { fileURLToPath } from "node:url";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    outDir: fileURLToPath(new URL("../src/clinic_rag/web/static", import.meta.url)),
    emptyOutDir: true,
    // Keep fonts as files: the API CSP is `default-src 'self'`, no data: URLs.
    assetsInlineLimit: 0,
  },
  server: {
    port: 24020,
    strictPort: true,
    proxy: {
      "/api": "http://127.0.0.1:24000",
      "/mcp": "http://127.0.0.1:24000",
    },
  },
  test: {
    environment: "jsdom",
    environmentOptions: { jsdom: { url: "http://127.0.0.1:24000/" } },
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    include: ["src/**/*.test.{ts,tsx}"],
    coverage: {
      provider: "v8",
      include: ["src/**/*.{ts,tsx}"],
      exclude: ["src/test/**", "src/**/*.test.{ts,tsx}", "src/main.tsx"],
    },
  },
});
