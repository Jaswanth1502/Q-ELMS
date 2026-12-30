# Q-ELMS: Quantum Election Logistics Management System

UC-075. Q-ELMS plans where a district opens polling stations, which station serves each voter zone, and
how many staff, EVM sets and security personnel each station gets. The same problem can be solved three ways:

| Solver | Method | Covers |
|---|---|---|
| Classical | OR-Tools CP-SAT | The whole district, with a proven bound |
| Quantum | QUBO, Ising and QAOA on the Qiskit Aer simulator | One area that fits the qubit limit, or the whole district when it fits |
| Hybrid | Decomposition, QAOA per area, reconstruction, counted repair | The whole district |

Every plan is checked against all original constraints by code that is independent of the solvers.

> Voter numbers are synthetic or estimated. Polling station positions in Andhra Pradesh are published ones. Quantum circuits run on a **simulator**, not on quantum hardware.
> The benchmarks show **no quantum advantage**: CP-SAT gave the cheapest or an equally cheap plan in every case.

## Start with Docker

Needs Docker with Compose v2, about 4 GB of memory and 3 GB of disk.

```sh
cp .env.example .env      # then fill in every blank value
docker compose up --build -d
docker compose logs setup # shows the generated passwords if you left them blank
```

Open <http://localhost:8080>. The home page describes the application and leads to sign-in and sign-up.
Sign in as `planner`, `admin` or `viewer`, or create a viewer account.
Only an administrator can add planners and administrators, and can sign in with any of the three roles.
To make your own account the administrator, new or already signed up, with all data kept:

```sh
docker compose exec api python -m app.primary_account you@example.org                    # keeps its password
docker compose exec api python -m app.primary_account you@example.org --choose-password  # when it is forgotten
```

The database is migrated and
filled with three synthetic scenarios and one built from published polling stations in Andhra Pradesh on the first start. `docker compose down` stops the application;
adding `-v` also deletes its data.

## Start for development

Needs Python 3.13, Node 22 and PostgreSQL 16 with PostGIS. Set `DATABASE_URL` in `.env`.

```sh
# backend
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload        # http://localhost:8000/api/docs
python -m app.jobs.worker            # second terminal; runs stay queued without it

# frontend
cd frontend
npm ci
npm run dev                          # http://localhost:5173
```

## Test

```sh
cd backend && pytest                 # needs an empty database named qelms_test (TEST_DATABASE_URL)
cd frontend && npm run lint && npm test
cd frontend && npm run e2e           # needs the running application and the SEED_*_PASSWORD variables
```

The backend tests reset the test database. They refuse to run on a database without `test` in its name.

## Documentation

| Document | Content |
|---|---|
| [IMPLEMENTATION_PROGRESS.md](IMPLEMENTATION_PROGRESS.md) | Status of every stage and outstanding issues |
| [Repository assessment](docs/01-repository-assessment.md) | Starting point |
| [Architecture](docs/02-architecture.md) | Components, layers and key decisions |
| [Dependencies](docs/03-dependency-analysis.md) | What is used and why |
| [Plan and risks](docs/04-implementation-plan.md) | Risks and how they are handled |
| [Mathematical model](docs/05-mathematical-model.md) | Objective, constraints, QUBO, assumptions |
| [Benchmark results](docs/06-benchmark-results.md) | Measured comparison of the solvers |
| [API reference](docs/07-api.md) | Endpoints, with the [OpenAPI file](docs/api/openapi.json) |
| [Test report](docs/08-test-report.md) | What was tested, how and with what result |
| [Deployment](docs/09-deployment.md) | Running it on a server |
| [Demonstration](docs/10-demonstration.md) | A guided walk through the nine pages |
| [`datasets/`](datasets) | The synthetic datasets as importable CSV files |

## Layout

```
backend/app            API, services, database models, worker
backend/optimisation   Solvers and model; pure Python, no database or web code
backend/alembic        Migrations
frontend/src           React application (JavaScript only)
frontend/e2e           Browser tests of the complete journey
datasets, docs         Synthetic data and documentation
```

## Limitations

* Distances are straight lines, not road distances, and all voters of a zone use the same station.
* Norms for staff, EVM sets and security are planning assumptions, not official rules.
* The simulator is noiseless. Results say nothing about speed or quality on a real quantum device.
* The hybrid plan gets further from the optimum as the district grows. See the benchmark results.
* The Andhra Pradesh map has 31,173 of the state's 50,330 polling stations, at the positions of 2017. Sources and
  limits are in [`backend/app/data/README.md`](backend/app/data/README.md).
* The map of India in the home page picture is an illustration, not a screen of the application. Its outline comes from
  [react-map](https://github.com/shubhexists/react-maps) (MIT, Shubham Singh).
* The background map needs access to OpenStreetMap. Without it, boundary, zones and stations still show.
* The interface follows the written design rules; it has not been compared with the original mockup.
