# Porting conventions (Java Seenly → FastAPI + React)

The Java app lives at `../` (`/Users/kaush-zstch1550/github/seenly`): `src/main/java/in/seenly/**`, templates in
`src/main/resources/templates/**`. **Never modify anything outside `seenlyPythonReact/`.**
Port faithfully: same SQL, same rules, same user-facing copy, same URLs, same CSS class names. Don't redesign.

## Backend (`backend/seenly/`)
- Python 3.11+, FastAPI, sync `def` handlers (they run in a thread pool). Raw SQL via `seenly/db.py`:
  `db.rows(sql, *p)` → list[dict], `db.row` → dict|None, `db.val` → first column, `db.col` → list of first column,
  `db.run` → lastrowid or rowcount, `with db.tx():` for @Transactional. Placeholders `%s` (pymysql);
  a literal `%` in SQL must be `%%` (e.g. `LIKE CONCAT('%%', %s, '%%')`). Tuples expand for `IN %s`.
- One module per Java class, same name lowercased: `Posts.java` → `seenly/posts.py`, `Publora.java` → `seenly/publora.py`.
  Public methods → module-level functions, **snake_case of the Java method name, same parameter order** (drop injected
  beans; a `Me` param becomes the user dict). Records/rows → dicts with the **same keys** as the Java row/record fields.
  Static constants keep their names. Config values come from `seenly/config.py`.
- `IllegalArgumentException(msg)` → `raise Problem(msg)` (from `seenly.web`). Shown as the form's error message.
- Logged-in user: dict with `id, email, name, role, active, verified, hidden_tabs, admin` (bool). `Me.get().displayName` → `me["name"]`.
- Activity log: `seenly/activity.py` (`log`, `describe`, `label`, `recent`, `for_student`) — already written.
  The Guard middleware logs every successful POST automatically using the **handler function name** as the action,
  so **name POST handlers exactly like the Java methods** (`approve`, `saveProfile`, `recordPayment`, …) — camelCase is fine/required there.
  Mark a POST failed (kept out of the log) with `web.failed(request)`; raising Problem does that too.
- Permissions: `seenly/web.py` has `me`, `me_or_none`, `student` dependencies, `can(u, module, edit)`, `level`, `levels`.
  Admin routes use `r = AdminRouter()` and `@r.get(path, "students")`, `@r.post(path, "students", edit=True)` — this is `@Perm`.
  Module `"*"` = any staff, `"admin"`/`"users"` = admin only.
- Routes: `seenly/routes/<file>.py` defines `r = APIRouter()` (mounted under `/api` + prefix, see `main.py ROUTERS`).
  Paths are **the Java paths** (`/admin/students/{id}` → `@r.get("/students/{id}", ...)` in admin under `/api/admin`).
  - GET page handler: return the Thymeleaf model as a dict (JSON-serialisable: datetimes/dates/Decimals are fine via FastAPI's encoder).
    Page data the template read from `param.x` stays in the query string; the frontend reads it.
  - POST handler: params as `Form(...)` like `@RequestParam` (`x: str = Form("")`, `ids: list[int] = Form([])`, files `UploadFile = File(None)`);
    return `go("/path", ok="Saved.")` = Java `"redirect:/path"` + flash attributes (`ok`, `error`, `connectUrl`, ...).
  - Endpoints that returned JSON/@ResponseBody in Java return the same JSON.
  - Non-JSON responses that must keep their Java URL (file downloads, `/r/CODE`, robots, sitemap, `/connect/{t}/go`):
    put them on a second router `raw = APIRouter()` in the same module (mounted with no prefix). Downloads may instead
    live under `/api/...` (cookie auth works for `<a href>`), your choice — keep links consistent with the frontend.
- Business logic stays in the service modules; routes stay thin, like the Java controllers.
- Times: IST naive datetimes everywhere (DB session is +05:30). Use `datetime.now()` / `date.today()` (server runs in IST
  in prod per Java's assumptions; mirror whatever the Java code does — if it uses `ZoneId.of("Asia/Kolkata")`, use `zoneinfo`).

## Frontend (`frontend/src/`)
- React 18 + react-router-dom 6, plain JSX, no UI libs. CSS is `src/site.css` (copied as-is): reuse the template's markup and classes.
- One page component per Thymeleaf template: `src/pages/<public|account|app|admin>/<Name>.jsx`, exporting
  `export const path = '/admin/students/:id'` (or `paths = [...]`), optional `export const layout = 'site'|'app'|'none'`
  (default: `app` for /app, /admin, /notifications; `site` otherwise), and `export default function X({ data })`.
  `data` is the GET `/api<same path+query>` response. Routes are discovered automatically (no central route file).
- Helpers in `src/api.jsx`: `usePage()` → `{data, reload, flash, setFlash, submit}`, `useSession()` → `{me, unread, can, menu, baseUrl, vapidKey, reload}`,
  `<Form action="/admin/students/5">` (background POST of its fields, buttons with `name`/`value`/`formAction`/`data-confirm` work,
  `confirm="..."` prop), `post(path, data)`, `usePoll(ms)` (chat refresh), `fmt(s, 'd MMM yyyy, h:mm a')` (Java patterns, IST-safe),
  `money(n)` (₹ thousands commas), `cap(s)`, `when(s)`.
- Fragments in `src/components.jsx`: `Head` (title/desc/index/jsonLd), `Flash`, `Status`, `Calendar`, `OnboardingFields`,
  `Visits`, `Ledger`, `Password` (password input with the eye), `LogoMark`, `SiteHeader`/`SiteFooter`/`AppHeader` (layouts add these).
- Use uncontrolled inputs with `defaultValue`/`defaultChecked` (like server-rendered HTML). Give a form `key={...}` tied to the record
  if it must reset after a reload. Inline `<script>` behaviours in templates become small `useEffect`/state in the component.
- Internal links: `<Link to>`; file downloads and anything server-side: plain `<a href>`.
- Reference implementation: `src/pages/account/Login.jsx` + `backend/seenly/routes/session.py`.

## Running locally
```
mysql -uroot -e "CREATE DATABASE IF NOT EXISTS seenly_py"
cd backend && SEENLY_DEV=1 DB_URL=mysql://localhost:3306/seenly_py .venv/bin/uvicorn seenly.main:app --port 8091 --reload
cd frontend && npm run dev     # http://localhost:5173 (proxies /api to :8091)
```
Dev logins (password `seenly123`): admin@seenly.test, staff@seenly.test, ravi@seenly.test, priya@seenly.test.
Test POSTs with curl need `-H X-Requested-With:sync`.
