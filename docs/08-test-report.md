# Test report

Run on 2026-12-28 with Python 3.13, Node 22 and PostgreSQL 16 with PostGIS 3.4 (backend tests) and 3.5
(Docker). Everything listed here passed.

| Area | Where | What it shows |
|---|---|---|
| Database | `backend/tests/test_database.py` | Migration up, down and up; spatial indexes; isolation between scenarios; check constraints; cascade delete |
| Mathematical model | `backend/tests/test_model.py` | Each constraint broken on purpose is reported, and only that one; cost components; checksum |
| Classical | `backend/tests/test_classical.py` | CP-SAT equals exhaustive search on small cases; limits, infeasible cases, cancellation |
| Quantum | `backend/tests/test_quantum.py` | QUBO ground state is the best feasible state (all states enumerated); Ising form equals Qiskit Optimization; QAOA beats random sampling on the encodings without slack |
| Hybrid | `backend/tests/test_hybrid.py` | Plans are feasible, never cheaper than the proven optimum, traceable; repairs are counted; infeasible cases are reported |
| GIS | `test_database.py`, `test_api.py` | PostGIS distances equal the haversine formula; points inside the district; coverage grows with the radius |
| API and access | `backend/tests/test_api.py` | Every route needs a token; roles; lockout; error format; import and export round trip |
| Jobs, results and exports | `backend/tests/test_journey.py` | Three solvers compared on one instance; snapshots; cancellation; recovery after a dead worker; two workers never take the same run; all report formats |
| Datasets | `backend/tests/test_scripts.py` | Committed CSV files are reproducible and importable |
| Frontend | `frontend/src/test/` | Shared components, request states, forms, roles, pages |
| Complete journey | `frontend/e2e/` | Real browser against the Docker stack: sign-up from the home page, new scenario to downloaded reports, infeasible case, viewer, administrator, phone width |

| Suite | Passed | Failed |
|---|---|---|
| Backend (Pytest) | 162 | 0 |
| Frontend (Vitest) | 22 | 0 |
| Browser (Playwright) | 7 | 0 |

The browser tests ran against the Docker stack, except after the home page was added: that last run used the
development servers.

ESLint, Ruff and `alembic check` report nothing. `npm audit` and `pip-audit` found no known vulnerabilities
in the direct Python and all npm dependencies.

## Response times

Docker stack on 4 cores, one API process, measured with `backend/scripts/api_latency.py`:

80 zones, 200 requests each, 10 in parallel
| Endpoint | Median ms | 95th percentile ms | Maximum ms |
|---|---|---|---|
| Scenario list | 40 | 57 | 72 |
| Dashboard | 78 | 113 | 195 |
| Demand zones | 53 | 68 | 79 |
| Coverage (PostGIS) | 54 | 74 | 104 |
| Resources | 91 | 110 | 133 |
| Comparison | 45 | 56 | 67 |

Solver times are in the [benchmark results](06-benchmark-results.md).

## Backup

`pg_dump` and `pg_restore` as described in the [deployment guide](09-deployment.md) were run on the Docker
database without errors.

## Not tested

* Quantum hardware. All circuits were simulated without noise.
* The background map with real tiles: the test environment blocks OpenStreetMap.
* Browsers other than Chromium.
* Load beyond 10 parallel requests, and districts above 80 zones.
* A deployment behind a TLS proxy. The configuration in the deployment guide is an example.
