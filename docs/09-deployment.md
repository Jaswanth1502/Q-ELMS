# Deployment

The Compose file is enough for one server. This guide lists what to add before other people use it.

## 1. Prepare

* A Linux server with Docker and Compose v2, 4 CPU cores and 8 GB of memory. Each solver run uses up to
  all cores, and memory for circuits doubles with every qubit (16 MB for 20 qubits, 256 MB for 24).
* A DNS name and a TLS certificate. The `web` container speaks plain HTTP on port 8080.

## 2. Configure

Copy `.env.example` to `.env`, restrict it with `chmod 600 .env`, and set:

| Variable | Value |
|---|---|
| `POSTGRES_PASSWORD` | Long and random, using only letters, digits, `-` and `_`, because it becomes part of a URL |
| `JWT_SECRET` | `python -c "import secrets; print(secrets.token_urlsafe(48))"`. Changing it signs everybody out |
| `SEED_*_PASSWORD` | First passwords of the three accounts. If blank, random ones are printed once in the `setup` log |
| `CORS_ORIGINS` | The public address, for example `https://qelms.example.org` |
| `ALLOW_SIGNUP` | `true` lets visitors create read-only viewer accounts. Use `false` if only administrators may add people |
| `MAX_QUBITS` | Ceiling that no configuration can exceed. 20 is a safe default, 24 the maximum |
| `WEB_PORT` | `127.0.0.1:8080` keeps the port private to the server, behind the TLS proxy |

## 3. Start and put TLS in front

```sh
docker compose up --build -d
docker compose ps            # setup has exited with 0; the others are up
curl http://localhost:8080/api/v1/health
```

Point a TLS proxy at port 8080. With Caddy the whole configuration is:

```
qelms.example.org {
    reverse_proxy 127.0.0.1:8080
}
```

Do not publish the application without TLS: passwords and access tokens would travel unprotected.

## 4. Operate

| Task | Command |
|---|---|
| Logs | `docker compose logs -f api worker` |
| Back up | `docker compose exec -T db pg_dump -U qelms -Fc qelms > qelms.dump` |
| Restore into an empty database | `docker compose exec -T db pg_restore -U qelms -d qelms --clean --if-exists < qelms.dump` |
| Upgrade | Back up, `git pull`, `docker compose up --build -d`. `setup` applies new migrations before the API starts |
| Run more solvers at once | `docker compose up -d --scale worker=2`. Workers never take the same run |

A run whose worker dies is put back in the queue after 90 seconds and marked failed after the second time.

## Security notes

* Passwords are stored with Argon2. Five wrong passwords lock an account for five minutes. The lock
  message reveals that the account exists.
* Access tokens last 8 hours and are kept in the browser. Disabling an account takes effect at once. A
  password reset does not end sessions that are already open; change `JWT_SECRET` to end all of them.
* People who sign up get the viewer role: they can read all scenarios and export reports. An administrator adds
  planners and administrators under **Users and audit**. The server accepts at
  most 20 sign-ups per hour in total (`SIGNUPS_PER_HOUR` when run without Docker). Email addresses are neither
  asked for nor checked. Set `ALLOW_SIGNUP=false` before real data is entered.
* There is no per-address request limit. Add one in the TLS proxy for `/api/v1/auth/login`.
* The `api` and `worker` containers run as an unprivileged user. Only `web` has a published port.
* `/api/docs` is public and describes the API, without data. Block the path in the proxy if that is unwanted.
* Heavy use of the background map must respect the
  [OpenStreetMap tile policy](https://operations.osmfoundation.org/policies/tiles/); the address is in
  `frontend/src/components/map/MapFrame.jsx` and in the content security policy in `frontend/nginx.conf`.
  OpenStreetMap recognises the application by its `Referer` header, so keep the referrer policy in that file.
* The seed loads the Andhra Pradesh stations and villages from `backend/app/data/`. The licences are listed there; the
  station positions come from a collection that states no licence, so check this before any public release.
* The map cannot be moved away from India. The limits are `INDIA` in the same map file.
