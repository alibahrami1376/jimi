# 1. Workspace and versions

Date: 2026-12-24

- **One repository, two workspaces.** uv manages `packages/*` and pnpm manages `apps/*`. Both lockfiles are committed.
- **Python 3.14.** LangChain 1.7.1 and LangGraph 1.3.6 install and import on it. They are not dependencies yet.
- **TypeScript 6.0, not 7.** typescript-eslint 8 supports versions below 6.1.
- **pnpm through Corepack**, pinned in `packageManager`, so nothing is installed system-wide.
- **`minimumReleaseAgeStrict`.** pnpm refuses npm packages published in the last day instead of silently adding exceptions. This limits exposure to a compromised release.
