import { defineConfig } from "vitest/config";
import react from "@vitejs/plugin-react";
import { fileURLToPath } from "node:url";

const shared = fileURLToPath(new URL("./packages/shared/src", import.meta.url));
const reactDir = fileURLToPath(new URL("./node_modules/react", import.meta.url));
const reactDomDir = fileURLToPath(new URL("./node_modules/react-dom", import.meta.url));

export default defineConfig({
  plugins: [react()],
  resolve: {
    // Match the workspace alias the app uses, so tests import the same source
    // the bundler does rather than a stale build. React is pinned to a single
    // copy as well: the workspace packages each carry their own, and rendering
    // elements from one copy with another fails with "Objects are not valid as
    // a React child".
    alias: {
      "@knock/shared": shared,
      react: reactDir,
      "react-dom": reactDomDir,
    },
    dedupe: ["react", "react-dom"],
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./vitest.setup.ts"],
    include: ["packages/*/src/**/*.{test,spec}.{ts,tsx}"],
    restoreMocks: true,
    clearMocks: true,
  },
});
