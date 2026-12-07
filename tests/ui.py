"""Browser smoke test: every page as visitor, client, staff and admin, plus the main UI flows. Needs the built frontend
served by the backend on :8091 against a fresh seeded DB, Chrome installed, and `pip install playwright`. Run: python tests/ui.py"""
import pathlib, sys
from playwright.sync_api import sync_playwright

B = "http://localhost:8091"
OUT = pathlib.Path(__file__).parent / "shots"  # screenshots, gitignored
OUT.mkdir(exist_ok=True)
problems = []

PAGES = {
    "anon": ["/", "/try", "/pricing", "/how-it-works", "/faq", "/privacy", "/terms", "/enquire", "/login", "/signup", "/forgot-password", "/nope-404"],
    "ravi@seenly.test": ["/app", "/app/calendar", "/app/posts/2", "/app/wins", "/app/onboarding", "/app/profile", "/app/messages", "/notifications", "/notifications/setup"],
    "staff@seenly.test": ["/admin", "/admin/posts", "/admin/students", "/admin/settings", "/admin/payments"],
    "admin@seenly.test": ["/admin", "/admin/enquiries", "/admin/enquiries/1", "/admin/students", "/admin/students/3", "/admin/messages", "/admin/messages/3",
                          "/admin/reviews", "/admin/plans", "/admin/payments", "/admin/posts", "/admin/posts/new", "/admin/posts/2", "/admin/referrals",
                          "/admin/users", "/admin/users/2", "/admin/audit", "/admin/settings", "/notifications"],
}
EXPECTED_STATUS = {("staff@seenly.test", "/admin/payments"): 403}


def watch(page, who):
    page.on("pageerror", lambda e: problems.append(f"[{who}] {page.url} JS error: {e}"))
    page.on("console", lambda m: m.type == "error" and "favicon" not in m.text and "403" not in m.text and "404" not in m.text
            and problems.append(f"[{who}] {page.url} console: {m.text[:200]}"))
    page.on("response", lambda r: "/api/" in r.url and r.status >= 500 and problems.append(f"[{who}] {r.url} -> {r.status}"))


def login(page, email):
    page.goto(B + "/login")
    page.fill("#email", email)
    page.fill("#password", "seenly123")
    page.click("button[type=submit]")
    page.wait_for_url(lambda u: "/app" in u or "/admin" in u, timeout=10000)


def visit_all(p):
    for who, paths in PAGES.items():
        b = p.chromium.launch(channel="chrome")
        page = b.new_page(viewport={"width": 1280, "height": 900})
        watch(page, who)
        if who != "anon":
            login(page, who)
        for path in paths:
            statuses = []
            page.on("response", lambda r, s=statuses: "/api" in r.url and "/api/session" not in r.url and s.append(r.status))
            page.goto(B + path)
            page.wait_for_load_state("networkidle")
            main = page.locator("main#main")
            text = main.inner_text() if main.count() else ""
            h1 = page.locator("h1").first.inner_text() if page.locator("h1").count() else ""
            name = (who.split("@")[0] + path.replace("/", "_"))[:80]
            page.screenshot(path=str(OUT / f"{name}.png"), full_page=True)
            want = EXPECTED_STATUS.get((who, path))
            if want and want not in statuses:
                problems.append(f"[{who}] {path}: expected {want}, got {statuses}")
            if len(text.strip()) < 20 and path != "/nope-404" and not want:
                problems.append(f"[{who}] {path}: page looks empty ({text[:60]!r})")
            print(f"{who:20} {path:28} h1={h1[:40]!r} len={len(text)}")
        b.close()


def flows(p):
    b = p.chromium.launch(channel="chrome")
    ctx = b.new_context(viewport={"width": 1280, "height": 900})
    page = ctx.new_page()
    watch(page, "flow")

    # visitor enquiry through the form
    page.goto(B + "/enquire")
    form = page.locator("form").filter(has=page.locator("[name=phone]")).first
    form.locator("[name=name]").fill("UI Lead")
    form.locator("[name=phone]").fill("9812345678")
    if form.locator("[name=email]").count(): form.locator("[name=email]").fill("uilead@x.test")
    if form.locator("select[name=segment]").count(): form.locator("select[name=segment]").select_option(index=1)
    form.locator("button[type=submit]").first.click()
    page.wait_for_load_state("networkidle")
    check("enquiry sent", "sent" in page.url or "thank" in page.content().lower(), page.url)

    # client: login, chat message, approve post 2
    login(page, "ravi@seenly.test")
    page.goto(B + "/app/messages")
    page.wait_for_load_state("networkidle")
    page.fill("textarea[name=body]", "Hello from Playwright")
    page.locator("form:has(textarea[name=body]) button").click()
    page.wait_for_timeout(1000)
    check("chat message shows", page.get_by_text("Hello from Playwright").count() > 0)
    page.goto(B + "/app/posts/2")
    page.wait_for_load_state("networkidle")
    btn = page.get_by_role("button", name="Approve")
    if btn.count():
        page.once("dialog", lambda d: d.accept())
        btn.first.click()
        page.wait_for_timeout(1200)
        check("approve shows flash", page.locator(".flash").count() > 0, page.locator(".flash").all_inner_texts())
    else:
        check("approve button present", False)
    # menu links navigate client-side
    page.get_by_role("link", name="My wins").first.click()
    page.wait_for_url("**/app/wins")
    check("sidebar nav", page.url.endswith("/app/wins"))
    # logout
    page.locator("#logout button").click()
    page.wait_for_url(B + "/")
    check("logout", page.url == B + "/")

    # admin: reply in chat, save a note, tuck a menu tab under More
    login(page, "admin@seenly.test")
    page.goto(B + "/admin/messages/3")
    page.wait_for_load_state("networkidle")
    check("admin sees client msg", page.get_by_text("Hello from Playwright").count() > 0)
    page.fill("textarea[name=body]", "Reply from admin UI")
    page.locator("form:has(textarea[name=body]) button").first.click()
    page.wait_for_timeout(1000)
    check("admin reply shows", page.get_by_text("Reply from admin UI").count() > 0)
    page.goto(B + "/admin/settings")
    page.wait_for_load_state("networkidle")
    page.screenshot(path=str(OUT / "flow_settings.png"), full_page=True)

    # phone width: client tab bar
    m = ctx.new_page()
    m.set_viewport_size({"width": 390, "height": 844})
    login(m, "priya@seenly.test")
    m.goto(B + "/app")
    m.wait_for_load_state("networkidle")
    m.screenshot(path=str(OUT / "mobile_app.png"), full_page=True)
    check("tabbar visible on phone", m.locator("nav.tabbar").is_visible())
    m.goto(B + "/")
    m.wait_for_load_state("networkidle")
    m.screenshot(path=str(OUT / "mobile_home.png"), full_page=False)
    b.close()


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name, detail if not ok else "")
    if not ok:
        problems.append(f"flow: {name} {detail}")


with sync_playwright() as p:
    visit_all(p)
    flows(p)

print("\nPROBLEMS:" if problems else "\nNo problems found.")
for x in dict.fromkeys(problems):
    print(" -", x)
