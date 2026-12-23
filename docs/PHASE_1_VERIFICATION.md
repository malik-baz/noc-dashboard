# Phase 1 verification

Verified on 2026-09-14 in `C:\projects\noc-demo`, using Windows/PowerShell and Docker
Desktop Linux containers. The initial workspace was empty and was not a Git repository.
All project source/configuration files are newly created; no existing application was replaced.

## Result

**Phase 1 works end to end.** The final production images are running at
`http://localhost:3000` and `http://localhost:8000`. All four long-running containers are
healthy. The migration container completed with exit code 0. No later phase was implemented.

| Check | Result |
| --- | --- |
| Compose configuration | Valid |
| Fresh `docker compose up --build -d --wait --wait-timeout 180` | Passed |
| Rebuild/restart with final source | Passed |
| Frontend/API/PostgreSQL/Redis container health | All healthy |
| Alembic revision | `0001_foundation (head)` |
| Repeated `alembic upgrade head` | Passed without duplicate bootstrap data |
| `alembic check` | No new upgrade operations detected |
| PostgreSQL bootstrap model and UTC timestamp | Passed |
| Actual pgvector Euclidean distance query | Returned expected distance `1.0` |
| Backend pytest | **27 passed**: 24 unit/contract checks + 3 integration tests |
| Frontend Vitest | **9 passed**, on Windows and in Linux Docker |
| Ruff lint | Passed |
| Ruff format check | 23 Python files already formatted |
| ESLint | Passed with zero lint warnings |
| TypeScript | Passed, on Windows and in Linux Docker |
| Next.js production build | Passed, on Windows and in Linux Docker |
| Runtime user | API UID `10001`; frontend UID `1001` |
| Published ports | Application ports bound to loopback; no database/cache host ports |
| Browser | Overview/System Status verified; no browser warning/error logs observed |
| Responsive UI | Desktop and 390 × 844 mobile viewport verified |
| Mobile menu | Opens, navigates to System Status, and closes after navigation |

## Real dependency-failure exercise

Stopped only this project's Redis container with `docker compose stop redis`.

- Backend `/health/ready` returned **503** and `redis.status = unhealthy`.
- Backend `/health/live` continued returning **200**.
- Frontend `/api/health` returned **503**, retaining the valid dependency report.
- Browser showed **Platform needs attention**, **4 of 5 checks passing**, and
  **Cache unavailable**.
- Restarted Redis with `docker compose start redis`.
- Without reloading the browser, the console returned to **Platform ready** and
  **5 of 5 checks passing** on its next health poll.

Malformed responses, complete API outages, clearing stale healthy data, and manual retry
recovery are additionally covered by frontend tests.

## Main commands run

From the project root:

```sh
docker compose config --quiet
docker compose up --build -d --wait --wait-timeout 180
docker compose --profile test run --build --rm backend-tests
docker compose --profile test build backend-tests frontend-tests
docker compose --profile test run --rm --no-deps backend-tests sh -c 'pytest -q && ruff check . && ruff format --check .'
docker compose --profile test run --rm --no-deps frontend-tests sh -c 'npm test && npm run lint && npm run typecheck'
docker compose stop redis
docker compose start redis
docker compose ps -a
docker compose exec -T backend alembic current
docker compose exec -T backend alembic check
docker compose exec -T backend id -u
docker compose exec -T frontend id -u
```

In `frontend`: npm dependency installation (exact versions), `npm test`, `npm run lint`,
`npm run typecheck`, `npm run build`, and the installed Prettier CLI over source/config
files. Host HTTP checks used PowerShell `Invoke-WebRequest`; browser checks used the
connected browser's accessibility state, screenshots, navigation, and console logs.

## Corrections made during verification

- Moved Ruff's cache to `/tmp/ruff` so lint works as the non-root container user.
- Fixed backend line formatting and frontend export lint warnings.
- Corrected two frontend assertions to match text within the complete status line.
- Declared the frontend package as ESM and made the Vitest path alias ESM-compatible.
- Removed non-functional menu/collapse indicators and shortened sidebar labels that
  wrapped unnecessarily.
- The sandbox blocked package downloads and Node worker processes; the corresponding
  authorized commands were rerun outside it successfully.

## Host Docker startup repair

Docker Desktop was installed but not running. Startup failed in its own inference
manager, before any project container started, because Windows could not access stale
AF_UNIX socket files. Individual rename/delete/reparse repair attempts did not succeed.

After stopping the failed Docker processes, the verified runtime-only directory
`C:\Users\G A M E\AppData\Local\Docker\run` (containing two socket files) was preserved
as `run.stale-20260914` in the same parent, and a fresh `run` directory was created.
Docker then started successfully. Docker settings, images, and existing volumes were
not changed or deleted. The preserved runtime directory remains as a backup.

## Remaining issues and deliberate limits

- No Phase 1 runtime blocker remains.
- pytest reports two upstream Starlette/AnyIO test-client deprecation warnings. All
  assertions pass; warnings are not suppressed. Dependency installation also reports
  an ESLint 9 support notice; the configured Next.js lint suite passes and npm audit
  reported no vulnerabilities at installation time.
- Python direct dependencies are pinned; transitive dependencies and container image
  digests are not fully locked yet. This is documented in the README.
- Authentication, simulator data, device/alarm APIs, Recharts, SSE, topology, incident
  controls, AI tools, and RAG are deliberately absent. The current console is a local
  read-only foundation, not the final 14-step demo experience.

## Files created

- Root: `.env.example`, `.gitattributes`, `.gitignore`, `docker-compose.yml`, `README.md`.
- Backend configuration: `Dockerfile`, `.dockerignore`, `requirements.txt`,
  `requirements-dev.txt`, `pyproject.toml`, `alembic.ini`.
- Backend app: `main.py`, `core/config.py`, `api/health.py`, `api/system.py`,
  `database/base.py`, `database/models.py`, `database/session.py`, `schemas/health.py`,
  `services/health.py`, and package `__init__.py` files.
- Migrations: `env.py`, `script.py.mako`, `versions/0001_foundation.py`.
- Backend tests: `conftest.py`, `test_config.py`, `test_health_api.py`,
  `test_health_service.py`, `test_integration.py`, package initializer.
- Frontend configuration: `Dockerfile`, `.dockerignore`, `.prettierignore`,
  `package.json`, `package-lock.json`, `tsconfig.json`, `next.config.ts`,
  `postcss.config.mjs`, `eslint.config.mjs`, `vitest.config.ts`, `components.json`.
- Frontend routes: `layout.tsx`, `globals.css`, `page.tsx`, `system/page.tsx`,
  `loading.tsx`, `error.tsx`, `not-found.tsx`, `api/health/route.ts`,
  `api/health/live/route.ts`.
- Frontend components: `app-shell.tsx`, `platform-dashboard.tsx`,
  `ui/button.tsx`, `ui/card.tsx`, `ui/badge.tsx`, `ui/tooltip.tsx`.
- Frontend support: `lib/health.ts`, `lib/utils.ts`, `test/setup.ts`, `test/fixtures.ts`,
  `platform-dashboard.test.tsx`, `api/health/route.test.ts`, `public/icon.svg`.
- Planning: `docs/IMPLEMENTATION_PLAN.md`, this report, `simulator/README.md`.

Generated dependencies/build artifacts are ignored. No Git repository was initialized
and no commit or external deployment was made.

## Recommended next phase

Phase 2: implement sites, devices, interfaces, metric history, alarms/events, reproducible
seed data, and the `SyntheticSimulator`/`TelemetrySource` boundary. Verify 50–100 fictional
devices use only private management IPs, telemetry changes gradually, and alarm/recovery
transitions are consistent. Proceed only on the user's next instruction.
