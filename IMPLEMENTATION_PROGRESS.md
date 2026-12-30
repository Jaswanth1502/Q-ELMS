# Implementation progress

**Status on 2026-12-28:** stages 0 to 12 are complete.

**Next task:** compare the pages with the nine-page mockup and the Nagare screenshot once they are supplied,
and adjust `frontend/src/styles/tokens.css` and the shared components where they differ.

**Outstanding issues**

1. The mockup and the Nagare screenshot were not supplied, so the design follows the written rules only.
2. The street map needs internet access to OpenStreetMap. It was checked with the real service on 28 December 2026.
3. The quantum part is simulated and shows no advantage over CP-SAT. See `docs/06-benchmark-results.md`.
4. QAOA with slack qubits performs about as well as random guessing. See `docs/05-mathematical-model.md`.
5. The repository started empty. `main` was created from the finished work with the user's approval on 28 December 2026.

This file was written at the end from the commit history and the recorded test runs, not during each stage.

## Stage 0: Repository inspection

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Inspected the repository (empty), wrote the assessment, architecture, dependency analysis, plan and risks |
| **Files created** | .gitignore; `docs/`: 01-repository-assessment.md, 02-architecture.md, 03-dependency-analysis.md, 04-implementation-plan.md |
| **Files modified** | None |
| **Commands executed** | `gh api repos/...`, `git log` |
| **Tests executed** | None; no code existed |
| **Test results** | Not applicable |
| **Outstanding issues** | The nine-page mockup and the Nagare screenshot were not supplied |
| **Next milestone** | Stage 1 |

## Stage 1: Foundation

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | FastAPI and React projects, central settings and error handling, health endpoint, environment template, Docker Compose, linting |
| **Files created** | .env.example, docker-compose.yml; `backend/`: .dockerignore, Dockerfile, pyproject.toml, requirements-dev.txt, requirements.txt; `backend/app/core/`: config.py, db.py, errors.py, security.py; `backend/app/`: main.py; `frontend/`: .dockerignore, Dockerfile, eslint.config.js, index.html, nginx.conf, package-lock.json, package.json, vite.config.js; `frontend/public/`: favicon.svg; `frontend/src/`: main.jsx; `frontend/src/test/`: setup.js |
| **Files modified** | None |
| **Commands executed** | `pip install`, `npm install`, `npm run build`, `docker compose build` |
| **Tests executed** | Lint, frontend build, image builds |
| **Test results** | Passed |
| **Outstanding issues** | None |
| **Next milestone** | Stage 2 |

## Stage 2: Database

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Schema with PostGIS types and spatial indexes, composite keys that isolate scenarios, migration, seed data, reproducible generator, dataset validation, CSV import |
| **Files created** | `backend/`: alembic.ini; `backend/alembic/`: env.py, script.py.mako; `backend/alembic/versions/`: 0001_initial_schema.py; `backend/app/models/`: base.py, enums.py, identity.py, optimisation.py, planning.py, resources.py; `backend/app/repositories/`: geography.py; `backend/app/`: seed.py; `backend/app/services/`: audit.py, datasets.py, resources.py; `backend/optimisation/`: generator.py; `backend/tests/`: conftest.py, test_database.py |
| **Files modified** | None |
| **Commands executed** | `alembic upgrade head`, `alembic downgrade base`, `python -m app.seed`, `pytest` |
| **Tests executed** | `tests/test_database.py`; migration up, down and up; `alembic check` |
| **Test results** | 17 passed; no difference between models and migration |
| **Outstanding issues** | None |
| **Next milestone** | Stage 3 |

## Stage 3: Mathematical model

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Sets, objective in rupees, constraints C1 to C10, integer cost coefficients, independent validator, instance checksum |
| **Files created** | `backend/optimisation/`: problem.py, validator.py; `backend/tests/`: factories.py, test_model.py; `docs/`: 05-mathematical-model.md |
| **Files modified** | None |
| **Commands executed** | `pytest`, `ruff check` |
| **Tests executed** | `tests/test_model.py`: every constraint broken on purpose |
| **Test results** | Passed; counted with stage 4 |
| **Outstanding issues** | Assumptions are listed in `docs/05-mathematical-model.md` |
| **Next milestone** | Stage 4 |

## Stage 4: Classical optimisation

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | CP-SAT model, time limit, gap, bound, progress history, cancellation, explanations for infeasible cases |
| **Files created** | `backend/optimisation/`: classical.py; `backend/tests/`: test_classical.py |
| **Files modified** | None |
| **Commands executed** | `pytest` |
| **Tests executed** | `tests/test_classical.py`: agreement with exhaustive search |
| **Test results** | 60 passed for stages 3 and 4 |
| **Outstanding issues** | None |
| **Next milestone** | Stage 5 |

## Stage 5: Quantum optimisation

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Subproblem extraction, QUBO with proven penalty weight, Ising form checked against Qiskit Optimization, QAOA on Aer, decoding, comparison with random sampling |
| **Files created** | `backend/optimisation/`: decoder.py, ising.py, qaoa.py, quantum.py, qubo.py, subproblem.py; `backend/tests/`: test_quantum.py |
| **Files modified** | None |
| **Commands executed** | `pytest` |
| **Tests executed** | `tests/test_quantum.py`: all states of small cases enumerated |
| **Test results** | Passed; counted with stage 6 |
| **Outstanding issues** | With slack qubits QAOA is about as good as random guessing. See the model document |
| **Next milestone** | Stage 6 |

## Stage 6: Hybrid optimisation

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Spatial decomposition, QAOA per area, reconstruction, counted repair, refinement, validation of the full problem, benchmark with a random-sampling control |
| **Files created** | `backend/optimisation/`: benchmark.py, hybrid.py, reconstruct.py; `backend/tests/`: test_hybrid.py; `docs/`: 06-benchmark-results.md; `docs/results/`: benchmark.jsonl |
| **Files modified** | None |
| **Commands executed** | `pytest`, `python -m optimisation.benchmark` |
| **Tests executed** | `tests/test_hybrid.py`, `python -m optimisation.benchmark` |
| **Test results** | 60 passed for stages 5 and 6 |
| **Outstanding issues** | Cost above the optimum grows with district size |
| **Next milestone** | Stage 7 |

## Stage 7: Backend APIs

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | 54 operations with roles, lockout, audit log, background worker with heartbeat, cancellation and recovery, comparison, five export formats |
| **Files created** | `backend/app/api/`: deps.py; `backend/app/api/v1/`: auth.py, datasets.py, elections.py, geography.py, optimisation.py, reports.py, resources.py, scenarios.py; `backend/app/jobs/`: worker.py; `backend/app/repositories/`: scenarios.py; `backend/app/`: schemas.py; `backend/app/services/`: execution.py, reports.py, results.py, runs.py; `backend/tests/`: test_api.py, test_journey.py |
| **Files modified** | `backend/app/`: main.py; `backend/app/models/`: planning.py; `backend/tests/`: conftest.py; `docs/`: 06-benchmark-results.md |
| **Commands executed** | `pytest`, `uvicorn app.main:app`, `python -m app.jobs.worker` |
| **Tests executed** | `tests/test_api.py`, `tests/test_journey.py` |
| **Test results** | Passed |
| **Outstanding issues** | A password reset does not end open sessions; documented in the deployment guide |
| **Next milestone** | Stage 8 |

## Stage 8: Frontend foundation

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Design tokens in one CSS file, layout, navigation, shared components, charts, map, sign-in state, scenario state, API client |
| **Files created** | `frontend/src/`: App.jsx; `frontend/src/components/charts/`: Charts.jsx; `frontend/src/components/layout/`: AccessDrawer.jsx, AppLayout.jsx, PageHeader.jsx, Sidebar.jsx, navigation.js; `frontend/src/components/map/`: MapPanel.jsx; `frontend/src/components/ui/`: Button.jsx, Card.jsx, DataTable.jsx, Dialog.jsx, Feedback.jsx, Field.jsx, RunProgress.jsx, RunsTable.jsx, StatusBadge.jsx, Tabs.jsx; `frontend/src/hooks/`: useAction.js, useApi.js, useForm.js, useRuns.js; `frontend/src/services/`: api.js, http.js; `frontend/src/state/`: AuthProvider.jsx, NotificationProvider.jsx, ScenarioProvider.jsx, auth.js, notifications.js, scenario.js; `frontend/src/styles/`: tokens.css; `frontend/src/test/`: components.test.jsx, render.jsx; `frontend/src/utils/`: format.js, validation.js |
| **Files modified** | `frontend/src/`: main.jsx; `frontend/src/test/`: setup.js |
| **Commands executed** | `npm run lint`, `npm test`, `npm run build` |
| **Tests executed** | `src/test/components.test.jsx`, ESLint, build |
| **Test results** | Passed; counted with stage 9 |
| **Outstanding issues** | None |
| **Next milestone** | Stage 9 |

## Stage 9: Pages

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Sign-in and all nine pages on live data, with loading, empty, error and success states. Generated sites are now sized for local demand, because the first seeded district had no feasible plan |
| **Files created** | `frontend/src/pages/`: Dashboard.jsx, Datasets.jsx, Geography.jsx, Login.jsx, Optimisation.jsx, Quantum.jsx, Reports.jsx, Resources.jsx, Results.jsx, Scenarios.jsx; `frontend/src/test/`: pages.test.jsx |
| **Files modified** | `backend/app/models/`: optimisation.py; `backend/app/`: schemas.py; `backend/app/services/`: datasets.py; `backend/optimisation/`: generator.py; `backend/tests/`: test_classical.py |
| **Commands executed** | `npm test`, Playwright screenshots |
| **Tests executed** | `src/test/pages.test.jsx`; every page viewed at 1440 px, four at 390 px |
| **Test results** | 20 passed for stages 8 and 9 |
| **Outstanding issues** | Not compared with the mockup, which was not supplied. Real map tiles not seen, because the build environment blocks OpenStreetMap |
| **Next milestone** | Stage 10 |

## Stage 10: Integration

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Complete journey from new scenario to downloaded report in a real browser, infeasible case, viewer and administrator roles, phone width |
| **Files created** | `frontend/`: playwright.config.js; `frontend/e2e/`: helpers.js, journey.spec.js, access.spec.js |
| **Files modified** | `frontend/`: package.json, eslint.config.js |
| **Commands executed** | `docker compose up --build -d`, `npm run e2e` |
| **Tests executed** | Six Playwright tests in `frontend/e2e/` |
| **Test results** | 6 passed against a fresh Docker installation |
| **Outstanding issues** | None |
| **Next milestone** | Stage 11 |

## Stage 11: System testing

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Full test pass, new benchmark, response times, dependency audit, backup and restore, security review (added a content security policy) |
| **Files created** | `backend/scripts/`: api_latency.py; `docs/`: 08-test-report.md |
| **Files modified** | `frontend/`: nginx.conf; `docs/`: 06-benchmark-results.md; `docs/results/`: benchmark.jsonl |
| **Commands executed** | `pytest`, `npm test`, `npm run e2e`, `python scripts/api_latency.py`, `pg_dump`, `pg_restore` |
| **Tests executed** | 162 backend, 20 frontend and 6 browser tests; `npm audit`, `pip-audit` |
| **Test results** | All passed; no known vulnerabilities |
| **Outstanding issues** | One deprecation warning from a test dependency. No load test beyond 10 parallel requests |
| **Next milestone** | Stage 12 |

## Stage 12: Final delivery

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | README, API reference, deployment guide, demonstration, test report, datasets as CSV, screenshots |
| **Files created** | README.md, IMPLEMENTATION_PROGRESS.md; `docs/`: 07-api.md, 09-deployment.md, 10-demonstration.md; `docs/api/`: openapi.json; `docs/screenshots/`: nine images; `datasets/`: six CSV files; `backend/scripts/`: export_datasets.py, export_api_docs.py; `backend/tests/`: test_scripts.py |
| **Files modified** | `docs/`: 04-implementation-plan.md, 05-mathematical-model.md |
| **Commands executed** | `python -m scripts.export_datasets`, `python -m scripts.export_api_docs` |
| **Tests executed** | `tests/test_scripts.py`: committed datasets are reproducible and importable |
| **Test results** | Passed |
| **Outstanding issues** | See the list at the top |
| **Next milestone** | User review |

## Addition: Home page and sign-up

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Public single-screen home page with an original illustration; header links open the details, new sign-in page, sign-up with a read-only role, hourly limit and a switch to turn it off |
| **Files created** | `frontend/src/pages/`: Home.jsx, SignUp.jsx; `frontend/src/components/layout/`: AccountPage.jsx; `frontend/src/hooks/`: useSubmit.js; `frontend/public/home/`: polling-day.svg |
| **Files modified** | Backend: auth routes, schemas, settings, errors. Frontend: App, Login, AuthProvider, API client, header, sidebar. Tests, Compose file, documentation |
| **Commands executed** | `pytest`, `npm run lint`, `npm test`, `npm run build`, `npm run e2e` |
| **Tests executed** | 162 backend, 22 frontend and 7 browser tests |
| **Test results** | All passed; the browser tests ran on the rebuilt Docker stack |
| **Outstanding issues** | No email check and no password reset by the user; an administrator resets passwords |
| **Next milestone** | User review |

## Addition: Three roles on the sign-in and sign-up pages

| | |
|---|---|
| **Current status** | Complete |
| **Completed tasks** | Administrator, planner and viewer choices on both pages; the server checks the chosen role at sign-in; higher roles asked for at sign-up wait for an administrator, who approves or declines them |
| **Files created** | `backend/alembic/versions/0002_requested_role.py`, `frontend/src/components/ui/RoleField.jsx`, `frontend/src/utils/roles.js` |
| **Files modified** | Auth routes, schemas, user model, sign-in and sign-up pages, header, accounts drawer, home page, tests, documentation |
| **Commands executed** | `alembic upgrade head`, `alembic check`, `pytest`, `npm run lint`, `npm test`, `npm run e2e` |
| **Tests executed** | 163 backend, 22 frontend and 7 browser tests |
| **Test results** | All passed; the browser tests ran on the rebuilt Docker stack |
| **Outstanding issues** | None known |
| **Next milestone** | User review |

### Change: sign-up creates viewers only

The role choice was removed from the sign-up page and its API, at the user's request. Administrators add planners
and administrators under **Users and audit**. Requests made before this change are kept and can still be approved
or declined there. The sign-in page keeps the three roles.

### Change: full-colour street map

The street map is no longer greyed and is drawn at whole zoom steps, so it is sharp. The map has buttons for
returning to the district and for its layers, and it stays over India. Checked on the Docker stack
with the real OpenStreetMap service, on desktop and phone widths.

### Addition: Andhra Pradesh map

The *Andhra Pradesh* tab under **Geographical Analysis** shows 31,173 published polling stations at 19,864 places,
13,088 voter zones and 76 stand-ins. A click on a dot opens its details. Planners can turn a constituency into a
scenario. Positions are those of 2017 and exist for 146 of 175 constituencies; voter numbers for each zone are
estimates. Sources and limits: `backend/app/data/README.md`.

### Change: Andhra Pradesh comes first

The Dashboard map and the Geographical Analysis page now open on the Andhra Pradesh stations and voter zones, and a
scenario in a real district is selected before the synthetic samples. The plan of the chosen scenario is on the
second tab of both. Checked by updating an installation of the first release, which receives the new data on start.

### Change: primary account

An administrator can sign in as administrator, planner or viewer, and has only the rights of the chosen role until
signing out; the server enforces this. `python -m app.primary_account NAME` makes an existing or new account the
administrator without touching other data. Email addresses are accepted as usernames.
