# Frontend — the web UI

A pure client over the frozen backend API: React + Vite + TypeScript, Mantine for UI/theming,
TanStack Query for server state, React Router, react-i18next (default RU), CodeMirror 6 for the
formula editor, and Recharts for the result charts. It adds no backend logic of its own — the
server is authoritative for validation, vocabulary, the catalogue, preview, and metrics.

The architecture and the per-area tour live in [docs/FRONTEND.md](../docs/FRONTEND.md); the API
contract is [docs/API.md](../docs/API.md).

## Develop

```bash
npm install
npm run dev      # dev server with HMR on :5173 (proxies /api to the backend)
npm run check    # the gate: Biome (lint + format + import order) + tsc -b + Vitest
npm run build    # production build
```

The dev server proxies `/api` to the backend, so the browser is always same-origin and the
backend never needs CORS. For the full stack (db + backend + nginx serving this build), use
`make up` from the repository root.
