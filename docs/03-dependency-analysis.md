# Dependency analysis

Versions were read from PyPI and npm on 2026-12-28 and are pinned in `backend/requirements.txt` and
`frontend/package-lock.json`.

| Area | Packages | Note |
|---|---|---|
| API | FastAPI, Uvicorn, Pydantic, pydantic-settings | |
| Database | SQLAlchemy 2, Alembic, psycopg 3, GeoAlchemy2 | PostGIS types and functions |
| Optimisation | OR-Tools, Qiskit 2, Qiskit Aer, Qiskit Optimization, NumPy | Qiskit Optimization is used as an independent cross-check of the QUBO to Ising conversion |
| Auth | PyJWT, argon2-cffi | Not named in the brief; needed for authentication |
| Reports | ReportLab (PDF), openpyxl (XLSX) | Not named in the brief; needed for exports |
| Frontend | React 19, Vite, Tailwind CSS 4, React Router 7, Axios, Recharts 3, Leaflet, React Leaflet 5, Lucide | JavaScript only |
| Fonts | `@fontsource/inter`, `@fontsource/ibm-plex-mono` | Self-hosted, so no font CDN is required |
| Tests | Pytest, HTTPX, Vitest, Testing Library, Playwright | |

Runtime: Python 3.13, Node 22, PostgreSQL 16, PostGIS 3.4 or later.
