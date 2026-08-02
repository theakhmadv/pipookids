import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./vitest.setup.ts"],
    // Faqat o'z testlarimiz. Bunisiz vitest node_modules ichidagi minglab
    // .test.js fayllarni ham topib oladi.
    include: ["{lib,components,app}/**/*.test.{ts,tsx}"],
  },
  resolve: {
    // tsconfig dagi "@/*" bilan bir xil — testlar ilova bilan bir xil
    // yo'llardan import qilsin.
    alias: { "@": import.meta.dirname },
  },
});
