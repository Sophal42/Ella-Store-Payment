# Load test report (D7)

Target: `docs/TESTING.md` acceptance criterion NFR-02 — 50 simultaneous
customers without server errors.

## Setup

- Local machine, Windows, single Python process (the Flask development server,
  which is what `run.py` starts).
- `RATELIMIT_ENABLED=0`, because the per-IP limits are designed to reject bursts
  and would otherwise dominate the result. The limits themselves are covered by
  `tests/test_ratelimit.py`.
- Data: real `instance/topup.db` (10 games, catalog seeded, coupons enabled).
- Tool: Locust 2.48, `locustfile.py`, 50 users, spawn rate 5/s, 60 s.

```powershell
$env:RATELIMIT_ENABLED="0"; $env:PORT="5055"
.\.venv\Scripts\python run.py
.\.venv\Scripts\python -m locust -f locustfile.py --host http://127.0.0.1:5055 `
    --headless -u 50 -r 5 -t 60s --only-summary
```

## Result

| Metric | Value |
|---|---|
| Requests | 358 |
| Failures | **0 (0.00 %)** |
| Median | 9 ms |
| 95th percentile | 31 ms |
| 99th percentile | 77 ms |
| Throughput | ~6 req/s |

Per endpoint:

| Endpoint | Requests | Median | 95 % |
|---|---|---|---|
| `GET /` | 83 | 8 ms | 23 ms |
| `GET /game/pubg` | 44 | 5 ms | 13 ms |
| `GET /api/games` | 38 | 5 ms | 11 ms |
| `POST /api/player/check` | 41 | 4 ms | 13 ms |
| `POST /api/orders` | 16 | 22 ms | 23 ms |
| `GET /admin/login` | 40 | 9 ms | 63 ms |
| `GET /admin/orders` | 96 | 13 ms | 40 ms |

## Finding: one 49.9-second request

A single `GET /admin/orders` took 49.9 s, while every other request to the same
route stayed under 90 ms. It is an outlier, not a trend — 95 % of admin order
list requests finished in 40 ms — but it matters, so it is recorded rather than
smoothed away.

Most likely cause: **the development server**, not the application. It runs
requests in one process, and this route does the heaviest read work (count +
page + status counts + catalog); a 50-user burst can leave one request queued
behind the others. The per-process SQLite connection and the 30-second expiry
sweep both write to the same file, which adds waiting under concurrency.

Before quoting NFR-02 as met, rerun this against the gunicorn deployment from
`docs/DEPLOY.md`, where the server is `--workers 1 --threads 4` and the static
files are served by nginx. The application code cannot fix a queueing artefact
of the dev server.

## What this does and does not show

**Shows:** no application errors under 50 concurrent users; every endpoint
stayed responsive at the median and 95th percentile; SQLite handled the write
mix (orders) without lock failures.

**Does not show:** production throughput. The dev server and the rate limiter
configuration are not what will run on the VPS, and 60 seconds is short. Treat
the numbers as a smoke-level capacity signal, not a benchmark.

## Reproducing

The `locustfile.py` at the repository root covers browsing, player checks and
checkout; `requirements-load.txt` installs it. Expect 429s on
`/api/orders` and `/api/player/check` if you leave `RATELIMIT_ENABLED` on — that
is the limiter doing its job, and it is why the run above disables it.
