import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";
import { defineConfig } from "vitest/config";

// https://vite.dev/config/
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      // Same origin in development as in production: the browser only ever
      // talks to the Vite server, which forwards /api to FastAPI.
      "/api": {
        target: "http://localhost:8000",
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
  test: {
    environment: "jsdom", // Simulated browser: document, window, etc.
    setupFiles: ["./src/test/setup.ts"], // Runs before every test file
  },
});
