# Seenly (Python + React)

The Seenly app (landing site + client portal + small CRM), built with **FastAPI** and **React** (Vite)
on a MySQL database.

## Run locally

```
mysql -uroot -e "CREATE DATABASE seenly_py; CREATE DATABASE seenly_test_py;"

cd backend
python3 -m venv .venv && .venv/bin/pip install -e '.[test]'
SEENLY_DEV=1 DB_URL=mysql://localhost:3306/seenly_py .venv/bin/uvicorn seenly.main:app --port 8091 --reload
.venv/bin/pytest -q                       # business-rule tests against seenly_test_py

cd frontend
npm install
npm run dev                               # http://localhost:5173, proxies /api to :8091
```

`SEENLY_DEV=1` loads the dev seed data and a dev encryption key. Dev logins (password `seenly123`):
`admin@seenly.test`, `staff@seenly.test`, `ravi@seenly.test`, `priya@seenly.test`.
Without Mailjet keys, emails (including invite links) are printed to the log.

## Run locally on Windows (PowerShell, XAMPP)

Start MariaDB first. Uploads are stored in the database, so raise the packet limit above XAMPP's 1 MB:

```
Start-Process C:\xampp\mysql\bin\mysqld.exe -ArgumentList '--defaults-file=C:\xampp\mysql\bin\my.ini','--max_allowed_packet=64M','--standalone' -WindowStyle Hidden
C:\xampp\mysql\bin\mysql.exe -uroot -e "CREATE DATABASE IF NOT EXISTS seenly_py; CREATE DATABASE IF NOT EXISTS seenly_test_py"
```

One-time install, from the project folder:

```
python -m venv backend\.venv
backend\.venv\Scripts\python.exe -m pip install -e ".\backend[test]"
npm.cmd --prefix frontend ci
```

Backend in one terminal, frontend in another, then open http://localhost:5173:

```
cd backend; $env:SEENLY_DEV='1'; $env:DB_URL='mysql://127.0.0.1:3306/seenly_py'; .\.venv\Scripts\python.exe -m uvicorn seenly.main:app --port 8091 --reload
```

```
npm.cmd --prefix frontend run dev
```

Tests: `cd backend; .\.venv\Scripts\python.exe -m pytest -q`

## Production

`npm run build` in `frontend/`, then run uvicorn without `SEENLY_DEV`; FastAPI serves `frontend/dist` and the API on one
port (or use the Dockerfile). Environment variables:

| Var | What |
|---|---|
| `DB_URL`, `DB_USER`, `DB_PASSWORD` | MySQL, e.g. `mysql://host:3306/seenly` |
| `SEENLY_ENC_KEY` | **Required.** Encrypts stored posting keys and VAPID keys; keep it the same between deploys |
| `SEENLY_BASE_URL` | e.g. `https://seenly.in` |
| `SEENLY_ADMIN_EMAIL` | First start only: creates the admin and emails a set-password link |
| `MAILJET_API_KEY`, `MAILJET_SECRET_KEY`, `MAIL_FROM` | Mailjet |
| `POSTING_WORKSPACE_KEY` | Optional posting-provider Workspace key |
| `SEENLY_BOT_TOKEN` | Optional, enables `/bot` for `scripts/rewrite.py` |

## Where things are

- `backend/seenly/`: one module per area (`posts.py`, `payments.py`, `publishing.py`, `jobs.py`, ...).
  `web.py`: logged-in user, permissions, rate limits, activity log. `migrate.py`: versioned SQL migrations.
- `backend/seenly/routes/`: the HTTP routes; JSON under `/api`.
- `frontend/src/pages/`: one component per page; `components.jsx` holds the shared pieces.

## Browser test

`frontend/.npmrc` points this project at the public npm registry. With the backend serving the built frontend on :8091
(fresh `seenly_py`), `pip install playwright` and run `python tests/ui.py`: it opens every page as visitor, client,
staff and admin (JS errors, server errors, empty pages) and drives the main flows (enquiry, chat, approve, logout).
