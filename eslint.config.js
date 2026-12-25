import js from "@eslint/js";
import reactHooks from "eslint-plugin-react-hooks";
import { defineConfig, globalIgnores } from "eslint/config";
import tseslint from "typescript-eslint";

import { moduleBoundary } from "./scripts/eslint-module-boundary.js";

export default defineConfig([
  globalIgnores(["**/dist", "templates", ".venv"]),
  js.configs.recommended,
  {
    files: ["scripts/*.mjs"],
    languageOptions: { globals: { process: "readonly", console: "readonly", setTimeout: "readonly", clearTimeout: "readonly" } },
  },
  {
    files: ["**/*.{ts,tsx}"],
    extends: [tseslint.configs.strictTypeChecked, reactHooks.configs.flat.recommended],
    languageOptions: {
      parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname },
    },
  },
  {
    files: ["modules/*/web/**/*.{ts,tsx}"],
    plugins: { jimi: { rules: { "module-boundary": moduleBoundary } } },
    rules: { "jimi/module-boundary": "error" },
  },
]);
