# Architecture

```
Browser (React SPA)
   │  /api/v1 (JSON, JWT bearer)
   ▼
nginx ── static files ──► FastAPI (app.main)
                              │ SQLAlchemy
                              ▼
                      PostgreSQL + PostGIS ◄── worker (app.jobs.worker)
                              ▲                    │ calls
                              │                    ▼
                         run records        optimisation package
                                            (CP-SAT, QUBO, QAOA/Aer, hybrid)
```

## Backend (`backend/`)

| Layer | Location | Responsibility |
|---|---|---|
| Routes | `app/api/v1/` | HTTP, access control, status codes. No SQL and no solver code. |
| Schemas | `app/schemas.py` | Pydantic request validation and response shapes |
| Services | `app/services/` | Business rules, dataset generation and validation, run orchestration, reports |
| Published places | `app/services/states.py`, `app/data/` | Loads real stations and villages of a state into `polling_sites` and `voter_places`, serves the state map, and turns a constituency into a dataset |
| Repositories | `app/repositories/` | Queries, including PostGIS functions |
| Models | `app/models/` | SQLAlchemy tables |
| Jobs | `app/jobs/worker.py` | Separate process that claims queued runs from the database |
| Migrations | `alembic/` | The only way the schema is created |

## Optimisation (`backend/optimisation/`)

Pure Python. It imports nothing from `app`, so it is tested without a database or web server.

| Module | Responsibility |
|---|---|
| `problem.py` | Immutable problem instance, integer cost coefficients, checksum |
| `validator.py` | Checks a solution against every original constraint, independent of all solvers |
| `classical.py` | OR-Tools CP-SAT |
| `reconstruct.py` | Derives resources from an assignment; bounded, reported repair |
| `subproblem.py` | Binary subproblem and spatial decomposition |
| `qubo.py`, `ising.py` | QUBO with justified penalties; Ising Hamiltonian |
| `qaoa.py`, `decoder.py` | QAOA circuit on Qiskit Aer; bitstrings to candidates |
| `quantum.py`, `hybrid.py` | Single-subproblem experiment; full pipeline |
| `benchmark.py`, `generator.py` | Reproducible instances and comparisons |

## Key decisions

1. **Database-backed job queue, not Celery/Redis.** Runs are claimed with
   `SELECT ... FOR UPDATE SKIP LOCKED`. The run record is the queue entry, so status and progress are
   persistent by construction and no extra infrastructure is added to the approved stack.
2. **Datasets are immutable versions.** Generating or importing creates a new version. A run
   references one version and stores a snapshot of its configuration, resources and the instance checksum.
3. **Isolation enforced by composite foreign keys**, not only by service code: a run cannot reference a
   dataset from another scenario, and an assignment cannot reference a zone from another dataset.
4. **One objective evaluator.** Every solver's answer is re-scored and re-validated by the same
   independent code before it is stored.
5. **A quantum-only run solves a stated subproblem** when the scenario exceeds the qubit limit. It is
   stored with scope `subproblem` and never compared with full-scenario results.
6. **Quantum execution is simulated** (Qiskit Aer). Records carry the backend name and `is_hardware = false`.
