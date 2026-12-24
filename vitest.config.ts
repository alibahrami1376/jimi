import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

export default defineConfig({
  plugins: [react()],
  resolve: { dedupe: ["react", "react-dom", "i18next", "react-i18next"] },
  test: {
    environment: "jsdom",
    include: ["{apps,packages}/*/src/**/*.test.{ts,tsx}", "modules/*/web/src/**/*.test.{ts,tsx}"],
  },
});
